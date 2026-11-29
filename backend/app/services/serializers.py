"""Builds contract-shaped dicts (doc 03 §1). snake_case, ISO-Z timestamps."""
from sqlalchemy import select
from app.core import clock
from app.core.clock import iso
from app.core.enums import STATUS_LABELS
from app.core.security import mask_phone
from app.db.models import (Alert, Appointment, BarrierReport, Case, CaseEvent, ConfirmatoryTest, ConsultMessage, Consultation, Intervention,
                           Notification, Organization, Program, Referral, Screening, User)
from app.services import case_service, sla_service


class Names:
    def __init__(self, db): self.db, self.u, self.o = db, {}, {}
    def user(self, uid):
        if not uid: return None
        if uid not in self.u:
            x = self.db.get(User, uid); self.u[uid] = x.full_name if x else None
        return self.u[uid]
    def org(self, oid):
        if not oid: return None
        if oid not in self.o:
            x = self.db.get(Organization, oid); self.o[oid] = x.name if x else None
        return self.o[oid]


def status_label(s): return STATUS_LABELS.get(s, s)


def patient_summary(p) -> dict:
    return {"id": p.id, "mrn": p.mrn, "full_name": p.full_name, "age_years": p.age_years, "sex": p.sex, "phone_masked": mask_phone(p.phone),
            "village_or_area": p.village_or_area, "district": p.district, "preferred_language": p.preferred_language, "preferred_channel": p.preferred_channel}


def patient_detail(p) -> dict:
    return {**patient_summary(p), "lat": p.lat, "lng": p.lng, "has_smartphone": p.has_smartphone, "has_caregiver": p.has_caregiver,
            "caregiver_name": p.caregiver_name, "occupation_type": p.occupation_type, "literacy_level": p.literacy_level, "alt_channels": p.alt_channels or [],
            "consent_notifications": p.consent_notifications, "consent_share_across_providers": p.consent_share_across_providers,
            "consent_analytics": p.consent_analytics}


def case_summary(db, c: Case, viewer: User | None = None) -> dict:
    now = clock.now()
    over = sla_service.overdue_hours(c, now)
    patient_view = viewer is not None and viewer.role == "PATIENT"
    nxt = (case_service.NEXT_ACTION_PATIENT if patient_view else case_service.NEXT_ACTION).get(c.status, "Closed" if c.status.startswith("CLOSED_") else "")
    out = {"id": c.id, "case_number": c.case_number, "patient": patient_summary(c.patient), "program_code": c.program.code, "program_name": c.program.name,
           "status": c.status, "status_label": status_label(c.status), "actionability": c.actionability, "is_urgent": c.is_urgent, "is_escalated": c.is_escalated,
           "owner": {"id": c.owner.id, "full_name": c.owner.full_name, "role": c.owner.role} if c.owner else None,
           "current_org_name": c.current_org.name if c.current_org else "", "current_step_due_at": iso(c.current_step_due_at),
           "is_overdue": over > 0, "overdue_hours": over, "risk_band": None if patient_view else c.risk_band, "opened_at": iso(c.opened_at),
           "days_open": max(0, ((c.closed_at or now) - c.opened_at).days), "next_action": nxt}
    if patient_view:
        a = db.scalar(select(Appointment).where(Appointment.case_id == c.id, Appointment.status == "BOOKED", Appointment.slot_start > now).order_by(Appointment.slot_start))
        out["upcoming_appointment"] = appointment_out(db, a, Names(db)) if a else None
    return out


def event_out(ev: CaseEvent, names: Names, patient_view=False) -> dict:
    t = case_service.EVENT_TITLES.get(ev.event_type, (ev.event_type, None))
    title = (t[1] if patient_view else t[0]) or t[0]
    p = ev.payload or {}
    detail = p.get("detail") or (p.get("body") if ev.event_type == "NOTE_ADDED" else None) or p.get("reason")
    if ev.event_type == "OWNER_ASSIGNED" and p.get("owner_name"): detail = f"{p['owner_name']}" + ("" if patient_view else f" ({p.get('rule', '')})")
    if patient_view: p = {}
    return {"id": ev.id, "event_type": ev.event_type, "from_status": ev.from_status, "to_status": ev.to_status, "actor_name": names.user(ev.actor_user_id),
            "actor_type": ev.actor_type, "occurred_at": iso(ev.occurred_at), "title": title, "detail": detail, "payload": p, "visible_to_patient": ev.visible_to_patient}


def screening_out(db, s: Screening, names: Names) -> dict:
    return {"id": s.id, "program_code": db.get(Program, s.program_id).code, "performed_at": iso(s.performed_at), "org_name": names.org(s.org_id),
            "raw_values": s.raw_values, "actionability": s.actionability, "reasons": (s.interpretation or {}).get("reasons", [])}


def notification_out(n: Notification) -> dict:
    return {"id": n.id, "channel": n.channel, "language": n.language, "purpose": n.purpose, "rendered_text": n.rendered_text, "audio_url": n.audio_url,
            "status": n.status, "sent_at": iso(n.sent_at), "acknowledged_at": iso(n.acknowledged_at), "attempt_no": n.attempt_no}


def consultation_out(db, c: Consultation, names: Names) -> dict:
    msgs = db.scalars(select(ConsultMessage).where(ConsultMessage.consultation_id == c.id).order_by(ConsultMessage.sent_at))
    return {"id": c.id, "case_id": c.case_id, "consult_type": c.consult_type, "mode": c.mode, "status": c.status, "from_clinician": names.user(c.from_clinician_id),
            "to_clinician": names.user(c.to_clinician_id), "scheduled_at": iso(c.scheduled_at), "completed_at": iso(c.completed_at), "summary": c.summary,
            "advice": c.advice, "outcome": c.outcome, "meeting_link": c.meeting_link,
            "messages": [{"id": m.id, "sender_name": ("Patient" if m.sender_is_patient else names.user(m.sender_user_id)) if not m.sender_is_patient or not m.sender_user_id else names.user(m.sender_user_id),
                          "sender_is_patient": m.sender_is_patient, "body": m.body, "sent_at": iso(m.sent_at)} for m in msgs]}


def test_out(t: ConfirmatoryTest, names: Names) -> dict:
    return {"id": t.id, "test_name": t.test_name, "status": t.status, "ordered_at": iso(t.ordered_at), "due_by": iso(t.due_by), "performed_at": iso(t.performed_at),
            "org_name": names.org(t.org_id), "result_values": t.result_values, "result_interpretation": t.result_interpretation}


def referral_out(r: Referral, names: Names, patient_view=False) -> dict:
    return {"id": r.id, "case_id": r.case_id, "status": r.status, "from_org_name": names.org(r.from_org_id), "to_org_name": names.org(r.to_org_id),
            "to_clinician": names.user(r.to_clinician_id), "specialty_required": r.specialty_required, "urgency": r.urgency, "reason": r.reason,
            "clinical_summary": "" if patient_view else r.clinical_summary, "created_at": iso(r.created_at), "accept_by": iso(r.accept_by),
            "responded_at": iso(r.responded_at), "rejection_reason": None if patient_view else r.rejection_reason, "matched_by_ai": r.matched_by_ai,
            "match_explanation": None if patient_view else r.match_explanation, **_referral_condition(r)}


def _referral_condition(r: Referral) -> dict:
    from sqlalchemy.orm import object_session
    db = object_session(r); c = db.get(Case, r.case_id) if db else None
    return {"condition": c.program.name if c else None, "condition_code": c.program.code if c else None}


def appointment_out(db, a: Appointment, names: Names) -> dict:
    return {"id": a.id, "status": a.status, "appointment_type": a.appointment_type, "org_name": names.org(a.org_id), "clinician_name": names.user(a.clinician_id),
            "slot_start": iso(a.slot_start), "slot_end": iso(a.slot_end), "mode": a.mode, "travel_distance_km": a.travel_distance_km, "est_cost_inr": a.est_cost_inr}


def barrier_out(b: BarrierReport) -> dict:
    return {"id": b.id, "category": b.category, "free_text": b.free_text, "reported_by": b.reported_by, "severity": b.severity, "reported_at": iso(b.reported_at),
            "resolved": b.resolved, "inferred_confidence": b.inferred_confidence}


def intervention_out(i: Intervention) -> dict:
    return {"id": i.id, "type": i.type, "channel": i.channel, "status": i.status, "planned_at": iso(i.planned_at), "executed_at": iso(i.executed_at),
            "outcome_success": i.outcome_success, "recommended_by": i.recommended_by, "rationale": {"reasons": (i.rationale or {}).get("reasons", [])}}


def alert_out(a: Alert, case_number=None) -> dict:
    return {"id": a.id, "case_id": a.case_id, "case_number": case_number, "alert_type": a.alert_type, "severity": a.severity, "status": a.status,
            "title": a.title, "detail": a.detail, "raised_at": iso(a.raised_at), "target_role": a.target_role}


def slot_out(s, names: Names) -> dict:
    from app.services.appointment_service import is_evening
    return {"id": s.id, "org_id": s.org_id, "org_name": names.org(s.org_id), "clinician_name": names.user(s.clinician_id), "slot_start": iso(s.slot_start),
            "slot_end": iso(s.slot_end), "mode": s.mode, "is_evening": is_evening(s.slot_start)}


def case_detail(db, c: Case, viewer: User) -> dict:
    names, pv = Names(db), viewer.role == "PATIENT"
    base = case_summary(db, c, viewer)
    scr = db.get(Screening, c.screening_id)
    q = lambda M, *w: list(db.scalars(select(M).where(M.case_id == c.id, *w)))  # noqa
    events = q(CaseEvent)
    events.sort(key=lambda e: e.occurred_at)
    if pv: events = [e for e in events if e.visible_to_patient]
    closed_ev = next((e for e in reversed(events) if e.event_type == "CASE_CLOSED"), None) or (db.scalar(select(CaseEvent).where(CaseEvent.case_id == c.id, CaseEvent.event_type == "CASE_CLOSED")))
    closure = None
    if c.closure_type:
        closure = {"type": c.closure_type, "closed_by": names.user(c.closed_by_user_id) or "System (automatic)", "note": c.closure_note or "", "closed_at": iso(c.closed_at),
                   "evidence": (closed_ev.payload or {}).get("evidence", []) if closed_ev else []}
    risk = {"score": None, "band": None, "top_factors": []} if pv else {"score": c.risk_score, "band": c.risk_band, "top_factors": (c.risk_explanation or {}).get("top_factors", [])}
    alerts = [] if pv else [alert_out(a, c.case_number) for a in q(Alert)]
    out = {**base, "screening": screening_out(db, scr, names),
           "notifications": [notification_out(n) for n in sorted(q(Notification), key=lambda n: n.sent_at or n.scheduled_at or clock.now()) if n.status != "QUEUED" or not pv],
           "consultations": [consultation_out(db, x, names) for x in q(Consultation)], "tests": [test_out(t, names) for t in q(ConfirmatoryTest)],
           "referrals": [referral_out(r, names, pv) for r in q(Referral)], "appointments": [appointment_out(db, a, names) for a in q(Appointment)],
           "barriers": [barrier_out(b) for b in q(BarrierReport)], "interventions": [] if pv else [intervention_out(i) for i in q(Intervention)],
           "alerts": alerts, "timeline": [event_out(e, names, pv) for e in events], "allowed_actions": case_service.compute_allowed_actions(db, c, viewer),
           "risk": risk, "recommended_intervention": None if pv else c.recommended_intervention, "closure": closure}
    return out
