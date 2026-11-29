from app.ai import explainer
from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.db.models import Notification
from app.services import audit_service, case_service, notification_service


def comprehension_check_question(case, language):
    return explainer.explain_case(_ctx(case), language)["comprehension"]


def _ctx(case):
    return {"name": case.patient.full_name.split()[0], "program_code": case.program.code, "level": case.actionability}


def acknowledge(db, notification_id: str, patient_user, understood: bool, comprehension_answer: str | None):
    from app.services import barrier_service, consult_service
    n = db.get(Notification, notification_id)
    if not n: raise NotFound("NOTIFICATION_NOT_FOUND", "Notification not found")
    if patient_user.patient_id != n.patient_id: raise Forbidden()
    case = case_service.get_case(db, n.case_id)
    if comprehension_answer is not None and comprehension_answer != "VISIT_DOCTOR" and case.actionability != "NORMAL":
        understood = False
    n.acknowledged_at, n.status = clock.now(), "ACKNOWLEDGED"
    case_service.add_event(db, case, "UNDERSTANDING_CHECKED", patient_user,
                           {"understood": understood, "answer": comprehension_answer}, visible=True)
    if not understood:
        barrier_service.report_barrier(db, case, patient_user, "NOT_UNDERSTOOD", None, 2, None, commit=False)
    elif case.status == "PATIENT_NOTIFIED":
        case_service.transition(db, case, "PATIENT_ACKNOWLEDGED", patient_user, "PATIENT_ACKNOWLEDGED", {"notification_id": n.id}, True)
        cfg = case.program.pathway_config
        if case.actionability in cfg.get("auto_consult_levels", []):
            consult_service.auto_request(db, case)
    case_service.refresh_risk(db, case, "acknowledged")
    audit_service.log(db, patient_user, "UPDATE", "notification", n.id, {"op": "ack"})
    db.commit()
    return case
