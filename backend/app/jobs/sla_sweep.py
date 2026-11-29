from sqlalchemy import func, select
from app.core import clock
from app.db.models import Alert, Intervention
from app.services import alert_service, intervention_service, sla_service

PATIENT_SIDE = {"PATIENT_NOTIFIED", "REFERRAL_ACCEPTED", "APPOINTMENT_MISSED", "RECOVERY_IN_PROGRESS"}


def run(db, now=None) -> dict:
    now = now or clock.now()
    before = db.scalar(select(func.count()).select_from(Alert)) or 0
    touched = 0
    for c in sla_service.find_overdue(db, now):
        step = sla_service.step_for_status(c.status)
        if not step: continue
        oh = sla_service.overdue_hours(c, now)
        sla = sla_service.sla_hours(c.program.pathway_config, c.actionability if c.actionability != "NORMAL" else "ROUTINE_FOLLOWUP", step)
        alert_service.raise_overdue(db, c, step, oh)
        if oh >= sla and not c.is_escalated: c.is_escalated = True
        if c.status in PATIENT_SIDE and not db.scalar(select(Intervention.id).where(Intervention.case_id == c.id, Intervention.status == "PLANNED")):
            if c.status == "PATIENT_NOTIFIED" or not db.scalar(select(Intervention.id).where(Intervention.case_id == c.id)):
                intervention_service.plan_for_case(db, c)
        touched += 1
    db.commit()
    after = db.scalar(select(func.count()).select_from(Alert)) or 0
    return {"alerts_created": after - before, "cases_touched": touched}
