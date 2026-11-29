from datetime import timedelta
from sqlalchemy import select
from app.core import clock
from app.db.models import Case

STEP_FOR_STATUS = {
    "RESULT_RECORDED": "notify", "PATIENT_NOTIFIED": "ack", "PATIENT_ACKNOWLEDGED": "consult",
    "CONSULTATION_PENDING": "consult", "CONSULTED": "confirm_test", "CONFIRMATORY_TEST_PENDING": "confirm_test",
    "CONFIRMATORY_TEST_DONE": "referral_accept", "REFERRAL_PENDING": "referral_accept", "REFERRAL_ACCEPTED": "appointment",
    "APPOINTMENT_BOOKED": "appointment", "APPOINTMENT_MISSED": "appointment", "RECOVERY_IN_PROGRESS": "appointment",
    "APPOINTMENT_ATTENDED": "closure", "TREATMENT_OR_SURVEILLANCE_STARTED": "closure",
}


def step_for_status(status: str) -> str | None:
    return STEP_FOR_STATUS.get(status)


def sla_hours(cfg: dict, level: str, step: str) -> float:
    table = cfg["sla_hours"].get(level) or cfg["sla_hours"]["ROUTINE_FOLLOWUP"]
    return float(table[step])


def compute_due(case, cfg: dict):
    step = step_for_status(case.status)
    if step is None: return None
    h = sla_hours(cfg, case.actionability, step)
    if step == "closure": return case.opened_at + timedelta(hours=h)
    return clock.now() + timedelta(hours=h)


def find_overdue(db, now) -> list:
    return list(db.scalars(select(Case).where(Case.status.notlike("CLOSED_%"), Case.current_step_due_at.is_not(None),
                                              Case.current_step_due_at < now)))


def overdue_hours(case, now=None) -> float:
    now = now or clock.now()
    if case.current_step_due_at and not case.status.startswith("CLOSED_") and now > case.current_step_due_at:
        return round((now - case.current_step_due_at).total_seconds() / 3600, 1)
    return 0.0
