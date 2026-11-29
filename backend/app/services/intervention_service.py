from sqlalchemy import func, select
from app.ai import channel_selector as cs
from app.ai.barrier_classifier import BARRIER_TO_INTERVENTIONS
from app.ai.behaviour import INTERVENTION_SUCCESS
from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.db.models import AIDecision, BarrierReport, ChannelBanditStat, Intervention
from app.services import alert_service, audit_service, case_service, notification_service

HUMAN_TYPES = {"COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT", "TRANSPORT_HELP", "COST_SUPPORT_INFO"}
LABEL = {"EVENING_SLOT_OFFER": "Evening slot offers", "TELECONSULT_OFFER": "Teleconsult offers", "NEARER_PROVIDER_OFFER": "Nearer-provider offers",
         "RESCHEDULE_OFFER": "Reschedule offers", "COORDINATOR_CALL": "Coordinator calls", "COMMUNITY_WORKER_VISIT": "Community-worker visits",
         "VOICE_CALL": "Voice calls", "SMS_REMINDER": "SMS reminders", "TRANSPORT_HELP": "Transport help", "COST_SUPPORT_INFO": "Cost-support information",
         "LANGUAGE_SWITCH": "Language switch"}


def attempt_count(db, case) -> int:
    return db.scalar(select(func.count()).select_from(Intervention).where(Intervention.case_id == case.id, Intervention.status.in_(["EXECUTED", "SUCCEEDED", "FAILED"]))) or 0


def bandit_stats(db, segment: str) -> dict:
    return {r.channel: (r.alpha, r.beta) for r in db.scalars(select(ChannelBanditStat).where(ChannelBanditStat.segment_key == segment))}


def type_success(db, itype: str, category: str | None):
    q = select(func.count(), func.sum(func.cast(Intervention.outcome_success, type_=__import__("sqlalchemy").Integer))).where(Intervention.type == itype, Intervention.outcome_success.is_not(None))
    if category:
        q = q.join(BarrierReport, BarrierReport.id == Intervention.barrier_report_id).where(BarrierReport.category == category)
    n, s = db.execute(q).one()
    n, s = n or 0, s or 0
    if n >= 5: return s / n, n, False
    return INTERVENTION_SUCCESS.get(itype, .5), n, True


def _channel_for(itype: str, arms: list, stats: dict, seed: str, patient):
    if itype in ("COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT", "TRANSPORT_HELP", "COST_SUPPORT_INFO"):
        return "COMMUNITY_WORKER_VISIT" if itype == "COMMUNITY_WORKER_VISIT" else "COORDINATOR_CALL"
    if itype == "VOICE_CALL": return "VOICE_CALL"
    if itype == "SMS_REMINDER" and "SMS" in arms: return "SMS"
    pool = [a for a in arms if a not in cs.HUMAN_ARMS] or ["SMS"]
    return cs.sample_thompson(stats, pool, seed)[0]


def plan_for_case(db, case, barrier: BarrierReport | None = None) -> dict:
    p = case.patient
    seg = cs.segment_key(p.preferred_language, p.literacy_level, p.has_smartphone)
    stats = bandit_stats(db, seg)
    attempts = attempt_count(db, case)
    arms = cs.allowed_arms(p.has_smartphone, p.literacy_level, p.consent_notifications)
    seed = f"{case.id}:{attempts}:{barrier.category if barrier else 'none'}"
    high = case.risk_band == "HIGH"
    reasons, cat = [], barrier.category if barrier else None
    if cat:
        types = list(BARRIER_TO_INTERVENTIONS.get(cat, ["COORDINATOR_CALL"]))
        reasons.append(f"Reported barrier: {cat.replace('_', ' ').lower()}")
    else:
        forced = high or attempts >= 2
        arm = "COORDINATOR_CALL" if forced and "COORDINATOR_CALL" in arms else cs.sample_thompson(stats, arms, seed)[0]
        types = [cs.ARM_TO_TYPE[arm]]
        channel0 = arm
    if attempts >= 2 and types[0] != "COORDINATOR_CALL":
        reasons.append(f"{attempts} earlier attempts have not worked – human contact preferred")
        types = ["COORDINATOR_CALL"] + [t for t in types if t != "COORDINATOR_CALL"]
    primary = types[0]
    channel = channel0 if not cat and primary == cs.ARM_TO_TYPE.get(channel0) else _channel_for(primary, arms, stats, seed, p)
    rate, n, assumed = type_success(db, primary, cat)
    reasons.append(f"{LABEL.get(primary, primary)} " + (f"succeeded for {rate:.0%} of {n} similar cases" if not assumed else f"assumed success {rate:.0%} (only {n} similar outcomes recorded)"))
    pm, pn = cs.posterior_mean(stats, channel)
    if pn >= 5: reasons.append(f"{channel.replace('_', ' ').title()} reached {pm:.0%} of {seg.replace('|', ', ')} patients (n={pn})")
    if high and primary not in HUMAN_TYPES: reasons.append("High dropout risk – a coordinator call is also planned")
    alts = []
    for t in types[1:3]:
        r2, _, _ = type_success(db, t, cat)
        alts.append({"type": t, "channel": _channel_for(t, arms, stats, seed, p), "confidence": round(r2, 2)})
    rec = {"type": primary, "channel": channel, "confidence": round((rate + pm) / 2 if pn >= 5 else rate, 2), "reasons": reasons, "alternatives": alts}
    for old in db.scalars(select(Intervention).where(Intervention.case_id == case.id, Intervention.status == "PLANNED", Intervention.recommended_by == "AI")):
        old.status = "SKIPPED"
    iv = Intervention(case_id=case.id, barrier_report_id=barrier.id if barrier else None, type=primary, channel=channel, status="PLANNED", planned_at=clock.now(),
                      recommended_by="AI", rationale={"reasons": reasons})
    db.add(iv); db.flush()
    if high and primary not in HUMAN_TYPES and attempts < 2 and barrier:
        db.add(Intervention(case_id=case.id, barrier_report_id=barrier.id, type="COORDINATOR_CALL", channel="COORDINATOR_CALL", status="PLANNED", planned_at=clock.now(),
                            recommended_by="AI", rationale={"reasons": ["High dropout risk: human follow-up in addition to the offer"]}))
    d = audit_service.record_ai(db, case.id, "CHANNEL", {"segment": seg, "barrier": cat, "attempts": attempts, "risk_band": case.risk_band}, rec,
                                {"reasons": reasons}, "bandit_thompson_v1")
    case.recommended_intervention = rec
    case_service.add_event(db, case, "INTERVENTION_PLANNED", None, {"intervention_id": iv.id, "type": primary, "channel": channel, "ai_decision_id": d.id, "detail": reasons[-1] if reasons else ""})
    return rec


def create(db, case, user, payload: dict):
    accepted = bool(payload.get("accepted_recommendation"))
    itype, ch = payload["type"], payload["channel"]
    if itype not in __import__("app.core.enums", fromlist=["x"]).InterventionType.ALL: raise AppError("VALIDATION_ERROR", "Unknown intervention type", 400)
    existing = db.scalar(select(Intervention).where(Intervention.case_id == case.id, Intervention.status == "PLANNED", Intervention.type == itype, Intervention.channel == ch))
    last = db.scalar(select(AIDecision).where(AIDecision.case_id == case.id, AIDecision.module == "CHANNEL").order_by(AIDecision.created_at.desc()))
    if existing:
        existing.assigned_user_id = user.id
        if payload.get("barrier_report_id"): existing.barrier_report_id = payload["barrier_report_id"]
        audit_service.set_human_action(db, last.id if last else None, user, "ACCEPTED")
    else:
        db.add(Intervention(case_id=case.id, barrier_report_id=payload.get("barrier_report_id"), type=itype, channel=ch, status="PLANNED", planned_at=clock.now(),
                            recommended_by="AI" if accepted else "HUMAN", rationale={"reasons": [payload.get("note") or "Chosen by staff"]}, assigned_user_id=user.id))
        audit_service.set_human_action(db, last.id if last else None, user, "OVERRIDDEN")
    if accepted:   # the suggestion is now a human-accepted action: retire it so the card disappears and the planned action is what remains
        case.recommended_intervention = None
        case_service.add_event(db, case, "INTERVENTION_ACCEPTED", user, {"type": itype, "channel": ch, "detail": f"{LABEL.get(itype, itype)} accepted by {user.full_name}"})
    audit_service.log(db, user, "CREATE", "intervention", case.id)
    db.commit()
    return case


def get_iv(db, iid) -> Intervention:
    i = db.get(Intervention, iid)
    if not i: raise NotFound("INTERVENTION_NOT_FOUND", "Intervention not found")
    return i


def execute(db, iv: Intervention, actor, note=None):
    if iv.status not in ("PLANNED",): raise AppError("INVALID_TRANSITION", f"Intervention is {iv.status}", 409)
    case = case_service.get_case(db, iv.case_id)
    iv.status, iv.executed_at = "EXECUTED", clock.now()
    iv.rationale = {**(iv.rationale or {}), "note": note}
    if iv.channel in ("SMS", "VOICE_CALL", "WHATSAPP", "APP"):
        notification_service.send(db, case, "RECOVERY", channel=iv.channel, template_key="recovery_offer", ctx_extra={"intervention_type": iv.type}, actor=actor)
    else:
        alert_service.raise_alert(db, "HIGH_DROPOFF_RISK", "WARNING", f"Action: {LABEL.get(iv.type, iv.type)} for {case.patient.full_name}",
                                  f"Human outreach task ({iv.type}). Record the outcome afterwards.", case, case.current_org_id, "COORDINATOR", iv.assigned_user_id, dedupe=False)
    case_service.add_event(db, case, "INTERVENTION_EXECUTED", actor, {"intervention_id": iv.id, "type": iv.type, "channel": iv.channel, "detail": LABEL.get(iv.type, iv.type)}, visible=True)
    db.commit()
    return iv


def _update_stats(db, case, channel: str, success: bool):
    p = case.patient
    seg = cs.segment_key(p.preferred_language, p.literacy_level, p.has_smartphone)
    row = db.scalar(select(ChannelBanditStat).where(ChannelBanditStat.segment_key == seg, ChannelBanditStat.channel == channel))
    if not row:
        row = ChannelBanditStat(segment_key=seg, channel=channel, alpha=1, beta=1); db.add(row)
    if success: row.alpha += 1
    else: row.beta += 1
    row.updated_at = clock.now()


def record_outcome(db, iv: Intervention, user, success: bool, note=None):
    case = case_service.get_case(db, iv.case_id)
    if iv.status not in ("EXECUTED", "PLANNED"): raise AppError("INVALID_TRANSITION", f"Intervention is {iv.status}", 409)
    iv.status, iv.outcome_success, iv.outcome_recorded_at = ("SUCCEEDED" if success else "FAILED"), success, clock.now()
    if not iv.executed_at: iv.executed_at = clock.now()
    _update_stats(db, case, iv.channel, success)
    if success and iv.barrier_report_id:
        b = db.get(BarrierReport, iv.barrier_report_id)
        if b: b.resolved, b.resolved_at = True, clock.now()
    if not success:
        ivs = list(db.scalars(select(Intervention).where(Intervention.case_id == case.id, Intervention.status.in_(["EXECUTED", "SUCCEEDED", "FAILED"]))))
        if len(ivs) >= 3 and len({i.channel for i in ivs}) >= 2: alert_service.raise_unreachable(db, case)
    last = db.scalar(select(AIDecision).where(AIDecision.case_id == case.id, AIDecision.module == "CHANNEL").order_by(AIDecision.created_at.desc()))
    if last and last.human_action == "PENDING": audit_service.set_human_action(db, last.id, user, "ACCEPTED" if iv.recommended_by == "AI" else "OVERRIDDEN")
    db.commit()
    return iv


def on_rebook(db, case, appt, slot):
    """Patient rebooked during recovery: credit offers that match the slot chosen (learning signal)."""
    from app.services import appointment_service
    for iv in db.scalars(select(Intervention).where(Intervention.case_id == case.id, Intervention.status.in_(["PLANNED", "EXECUTED"]))):
        ok = (iv.type == "EVENING_SLOT_OFFER" and appointment_service.is_evening(slot.slot_start)) or \
             (iv.type == "TELECONSULT_OFFER" and slot.mode == "TELE") or iv.type in ("RESCHEDULE_OFFER", "NEARER_PROVIDER_OFFER", "LANGUAGE_SWITCH", "SMS_REMINDER", "VOICE_CALL")
        if ok:
            iv.status, iv.outcome_success, iv.outcome_recorded_at = "SUCCEEDED", True, clock.now()
            iv.executed_at = iv.executed_at or clock.now()
            _update_stats(db, case, iv.channel, True)
            if iv.barrier_report_id:
                b = db.get(BarrierReport, iv.barrier_report_id)
                if b: b.resolved, b.resolved_at = True, clock.now()
