from datetime import timedelta
from sqlalchemy import select
from app.ai import provider_matcher
from app.core import clock
from app.core.config import get_settings
from app.core.errors import AppError, Forbidden, NotFound
from app.core.geo import distance_km
from app.db.models import BarrierReport, Case, Organization, ProviderSlot, ProviderStat, Referral, User
from app.services import alert_service, audit_service, case_service, notification_service, ownership_service, sla_service

COST_INR = {1: 50, 2: 350, 3: 900}


def norm_specialty(s: str) -> str:
    return (s or "").split("_OR_")[0]


def program_specialty(case) -> str:
    return norm_specialty(case.program.pathway_config["referral"]["specialty"])


def get_provider_options(db, case, specialty=None, max_km=None, exclude_org_ids=None) -> list[dict]:
    spec = norm_specialty(specialty) or program_specialty(case)
    now, p = clock.now(), case.patient
    plat, plng = p.lat, p.lng
    if plat is None:
        o = db.get(Organization, case.origin_org_id); plat, plng = o.lat, o.lng
    barrier = db.scalar(select(BarrierReport.category).where(BarrierReport.case_id == case.id, BarrierReport.resolved.is_(False)).order_by(BarrierReport.reported_at.desc()))
    urgency = "URGENT" if case.actionability == "URGENT" else "ROUTINE"
    sla_h = sla_service.sla_hours(case.program.pathway_config, case.actionability if case.actionability != "NORMAL" else "ROUTINE_FOLLOWUP", "appointment")
    cands = []
    for org in db.scalars(select(Organization).where(Organization.is_active)):
        if spec not in (org.services or []) or org.id in (exclude_org_ids or []): continue
        nxt = db.scalar(select(ProviderSlot.slot_start).where(ProviderSlot.org_id == org.id, ProviderSlot.service == spec, ProviderSlot.is_booked.is_(False),
                                                            ProviderSlot.slot_start > now, ProviderSlot.slot_start < now + timedelta(days=21)).order_by(ProviderSlot.slot_start))
        if nxt is None: continue
        d = distance_km(plat, plng, org.lat, org.lng)
        if max_km and d > max_km: continue
        st = db.get(ProviderStat, (org.id, spec))
        avg_wait, acc = (st.avg_wait_days, st.referral_acceptance_rate) if st else (3.0, 0.9)
        nxt_h = (nxt - now).total_seconds() / 3600
        cands.append({"org_id": org.id, "org_name": org.name, "org_type": org.org_type, "distance_km": d, "est_wait_days": round((avg_wait + nxt_h / 24) / 2, 1),
                      "cost_tier": org.cost_tier, "est_cost_inr": COST_INR[org.cost_tier], "languages": org.languages_supported or [],
                      "next_slot": nxt, "next_slot_hours": nxt_h, "acceptance_rate": acc})
    w = provider_matcher.weights_for(urgency, barrier, p.monthly_income_band == "LOW")
    ranked = provider_matcher.rank({"language": p.preferred_language}, cands, w, sla_h)
    ctx = condition_context(db, case, spec)
    for o in ranked:
        o["next_slot"] = clock.iso(o["next_slot"]); o.pop("next_slot_hours", None); o.update(ctx)
    return ranked


def condition_context(db, case, specialty: str) -> dict:
    """What the patient has and which speciality is needed: shown next to every hospital recommendation."""
    from app.db.models import Screening
    s = db.get(Screening, case.screening_id)
    reasons = (s.interpretation or {}).get("reasons", []) if s else []
    return {"specialty": specialty, "condition_code": case.program.code, "condition": case.program.name, "condition_detail": "; ".join(reasons), "actionability": case.actionability}


def get_referral(db, rid) -> Referral:
    r = db.get(Referral, rid)
    if not r: raise NotFound("REFERRAL_NOT_FOUND", "Referral not found")
    return r


def _excluded_orgs(db, case_id) -> list:
    return [o for (o,) in db.execute(select(Referral.to_org_id).where(Referral.case_id == case_id, Referral.status.in_(["REJECTED", "EXPIRED"])))]


def create_referral(db, case, user: User, payload: dict, commit=True) -> Referral:
    to_org = db.get(Organization, payload["to_org_id"])
    if not to_org or not to_org.is_active: raise NotFound("ORG_NOT_FOUND", "Target organisation not found")
    spec = norm_specialty(payload.get("specialty_required"))
    if spec not in (to_org.services or []):
        raise AppError("VALIDATION_ERROR", f"{to_org.name} does not offer {spec}", 400)
    if db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status == "PENDING")):
        raise AppError("DUPLICATE", "A referral for this case is already pending", 409)
    if case.status not in ("REFERRAL_PENDING",) and "REFERRAL_PENDING" not in case_service.ALLOWED_TRANSITIONS.get(case.status, set()):
        raise AppError("INVALID_TRANSITION", f"Cannot create referral while case is {case.status}", 409)
    options = get_provider_options(db, case, spec, exclude_org_ids=[])
    chosen = next((o for o in options if o["org_id"] == to_org.id), None)
    parent = db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status.in_(["REJECTED", "EXPIRED"])).order_by(Referral.created_at.desc()))
    accept_by = clock.now() + timedelta(hours=sla_service.sla_hours(case.program.pathway_config, case.actionability if case.actionability != "NORMAL" else "ROUTINE_FOLLOWUP", "referral_accept"))
    r = Referral(case_id=case.id, from_org_id=case.current_org_id, from_user_id=user.id, to_org_id=to_org.id, to_clinician_id=payload.get("to_clinician_id"),
                 specialty_required=spec, urgency=payload.get("urgency") or ("URGENT" if case.is_urgent else "ROUTINE"), status="PENDING",
                 reason=payload.get("reason", ""), clinical_summary=payload.get("clinical_summary", ""), accept_by=accept_by,
                 matched_by_ai=bool(payload.get("matched_by_ai")), match_explanation=chosen["explanation"] if chosen else None,
                 parent_referral_id=parent.id if parent else None)
    db.add(r); db.flush()
    top = options[0] if options else None
    action = "ACCEPTED" if top and top["org_id"] == to_org.id else "OVERRIDDEN"
    audit_service.record_ai(db, case.id, "MATCHER", {"specialty": spec, "candidates": [o["org_id"] for o in options]},
                            {"top": top["org_name"] if top else None, "top_score": top["explanation"]["score"] if top else None,
                             "chosen": to_org.name}, {"ranked": [{"org": o["org_name"], "score": o["explanation"]["score"]} for o in options[:5]]},
                            "matcher_v1_weighted", human_action=action)
    case_service.transition(db, case, "REFERRAL_PENDING", user, "REFERRAL_CREATED",
                            {"referral_id": r.id, "to_org": to_org.name, "matched_by_ai": r.matched_by_ai, "ai_top": top["org_name"] if top else None,
                             "human_action": action, "detail": f"Referred to {to_org.name} for {spec}"}, True)
    audit_service.log(db, user, "CREATE", "referral", r.id)
    if commit: db.commit()
    return r


def accept(db, referral: Referral, clinician: User, clinician_id=None, note=None):
    from app.services import appointment_service
    if clinician.role != "CLINICIAN" or clinician.org_id != referral.to_org_id: raise Forbidden("Only a clinician at the receiving organisation can accept")
    if referral.status != "PENDING": raise AppError("INVALID_TRANSITION", f"Referral is {referral.status}", 409)
    case = case_service.get_case(db, referral.case_id)
    doc = db.get(User, clinician_id) if clinician_id else clinician
    referral.status, referral.responded_at, referral.to_clinician_id = "ACCEPTED", clock.now(), doc.id
    ownership_service.ensure_owner_on_transition(db, case, referral, doc)
    case_service.transition(db, case, "REFERRAL_ACCEPTED", clinician, "REFERRAL_ACCEPTED",
                            {"referral_id": referral.id, "note": note, "detail": f"Accepted by {doc.full_name}"}, True)
    appointment_service.offer_slots(db, case, referral.to_org_id, referral.specialty_required)
    notification_service.send(db, case, "REMINDER", template_key="book_appointment", ctx_extra={"org": doc.org.name if doc.org else ""})
    for a in alert_service.db_open(db, case, "REFERRAL_REJECTED"): a.status, a.resolved_at = "RESOLVED", clock.now()
    audit_service.log(db, clinician, "UPDATE", "referral", referral.id, {"op": "accept"})
    db.commit()
    return case


def reject(db, referral: Referral, clinician: User, reason_code: str, reason_text: str | None):
    if clinician.role != "CLINICIAN" or clinician.org_id != referral.to_org_id: raise Forbidden("Only a clinician at the receiving organisation can reject")
    if referral.status != "PENDING": raise AppError("INVALID_TRANSITION", f"Referral is {referral.status}", 409)
    if reason_code not in ("NO_CAPACITY", "WRONG_SPECIALTY", "INCOMPLETE_INFO", "OTHER"):
        raise AppError("VALIDATION_ERROR", "Invalid reason_code", 400)
    case = case_service.get_case(db, referral.case_id)
    referral.status, referral.responded_at = "REJECTED", clock.now()
    referral.rejection_reason = f"{reason_code}: {reason_text or ''}".strip()
    case_service.add_event(db, case, "REFERRAL_REJECTED", clinician, {"referral_id": referral.id, "reason": referral.rejection_reason, "detail": referral.rejection_reason}, visible=True)
    alert_service.raise_referral_rejected(db, case, referral, referral.rejection_reason)
    auto_rematch(db, case, referral)
    audit_service.log(db, clinician, "UPDATE", "referral", referral.id, {"op": "reject"})
    db.commit()
    return case


def auto_rematch(db, case, rejected: Referral, exclude_extra=None) -> list[dict]:
    excl = list({*_excluded_orgs(db, case.id), rejected.to_org_id, *(exclude_extra or [])})
    options = get_provider_options(db, case, rejected.specialty_required, None, excl)
    case_service.add_event(db, case, "REFERRAL_REMATCHED", None, {"excluded": excl, "options": [o["org_name"] for o in options[:3]],
                                                                  "detail": "Top alternatives: " + ", ".join(o["org_name"] for o in options[:3])})
    audit_service.record_ai(db, case.id, "MATCHER", {"rematch_after": rejected.id, "excluded": excl}, {"options": [o["org_name"] for o in options[:3]]},
                            {"ranked": [{"org": o["org_name"], "score": o["explanation"]["score"]} for o in options[:5]]}, "matcher_v1_weighted")
    if get_settings().AUTO_REMATCH and options:
        sysu = db.get(User, rejected.from_user_id) if rejected.from_user_id else None
        if sysu:
            create_referral(db, case, sysu, {"to_org_id": options[0]["org_id"], "specialty_required": rejected.specialty_required, "urgency": rejected.urgency,
                                             "reason": rejected.reason, "clinical_summary": rejected.clinical_summary, "matched_by_ai": True}, commit=False)
    return options


def rematch(db, referral: Referral, user: User, exclude_org_ids=None):
    case = case_service.get_case(db, referral.case_id)
    opts = auto_rematch(db, case, referral, exclude_org_ids)
    db.commit()
    return opts


def expire_stale(db) -> int:
    n = 0
    for r in db.scalars(select(Referral).where(Referral.status == "PENDING", Referral.accept_by < clock.now())):
        r.status, r.responded_at, r.rejection_reason = "EXPIRED", clock.now(), "Not answered within SLA"
        case = db.get(Case, r.case_id)
        case_service.add_event(db, case, "REFERRAL_REJECTED", None, {"referral_id": r.id, "reason": "expired", "detail": "Referral expired without response"}, visible=True)
        alert_service.raise_alert(db, "REFERRAL_REJECTED", "WARNING", f"Referral expired ({case.case_number})", "Receiving organisation did not respond within SLA.", case,
                                  case.current_org_id, "CLINICIAN", case.owner_user_id, dedupe=False)
        auto_rematch(db, case, r)
        n += 1
    return n


def inbox(db, clinician: User, status=None):
    q = select(Referral).where(Referral.to_org_id == clinician.org_id)
    if status: q = q.where(Referral.status == status)
    rows = [r for r in db.scalars(q.order_by(Referral.created_at.desc())) if r.to_clinician_id in (None, clinician.id) or r.status != "PENDING"]
    return rows
