from datetime import timedelta
from sqlalchemy import select
from app.core import clock
from app.core.errors import Forbidden
from app.db.models import Case, CaseEvent, ConfirmatoryTest, Consultation, Patient, Referral, Appointment
from app.services import case_service, serializers


def build_journey(db, patient_id: str, viewer) -> dict:
    p = db.get(Patient, patient_id)
    pv = viewer.role == "PATIENT"
    cases = []
    for c in db.scalars(select(Case).where(Case.patient_id == patient_id)):
        try: case_service.assert_can_view_case(db, viewer, c); cases.append(c)
        except Forbidden: continue
    names = serializers.Names(db)
    evs = []
    for c in cases:
        evs += [e for e in db.scalars(select(CaseEvent).where(CaseEvent.case_id == c.id)) if (e.visible_to_patient or not pv)]
    evs.sort(key=lambda e: e.occurred_at)
    now, gaps = clock.now(), []
    for c in cases:
        if c.status.startswith("CLOSED_"): continue
        accepted = db.scalar(select(Referral).where(Referral.case_id == c.id, Referral.status == "ACCEPTED"))
        if accepted and accepted.responded_at and now - accepted.responded_at > timedelta(days=14) and not db.scalar(select(Appointment.id).where(Appointment.case_id == c.id, Appointment.status.in_(["BOOKED", "ATTENDED"]))):
            gaps.append({"kind": "MISSING_FOLLOWUP", "case_id": c.id, "description": "Referral accepted over 14 days ago but no appointment booked"})
        if c.status == "CONFIRMATORY_TEST_PENDING" and c.current_step_due_at and now > c.current_step_due_at:
            gaps.append({"kind": "MISSING_REPORT", "case_id": c.id, "description": "Confirmatory test result is overdue"})
        if c.status == "CONSULTATION_PENDING" and c.current_step_due_at and now > c.current_step_due_at:
            gaps.append({"kind": "MISSING_CONSULT", "case_id": c.id, "description": "Consultation was requested but has not happened in time"})
    return {"patient": serializers.patient_summary(p), "cases": [serializers.case_summary(db, c, viewer) for c in cases],
            "merged_timeline": [dict(serializers.event_out(e, names, pv), case_number=next((c.case_number for c in cases if c.id == e.case_id), None)) for e in evs], "gaps": gaps}
