from datetime import timedelta
from sqlalchemy import select
from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.core.geo import distance_km
from app.db.models import ConfirmatoryTest, Organization
from app.services import audit_service, case_service, notification_service, sla_service


def _nearest_lab(db, patient):
    labs = list(db.scalars(select(Organization).where(Organization.org_type.in_(["LAB", "PRIMARY_CARE"]), Organization.is_active)))
    labs.sort(key=lambda o: (o.org_type != "LAB", distance_km(patient.lat, patient.lng, o.lat, o.lng)))
    return labs[0] if labs else None


def order(db, case, clinician, test_name=None, due_by=None, org_id=None, auto=False):
    cfg = case.program.pathway_config
    name = test_name or cfg["confirmatory_test_name"]
    due = due_by or clock.now() + timedelta(hours=sla_service.sla_hours(cfg, case.actionability, "confirm_test"))
    lab = db.get(Organization, org_id) if org_id else _nearest_lab(db, case.patient)
    t = ConfirmatoryTest(case_id=case.id, test_name=name, ordered_by_user_id=clinician.id, ordered_at=clock.now(), due_by=due,
                         org_id=lab.id if lab else None, status="ORDERED")
    db.add(t); db.flush()
    case_service.transition(db, case, "CONFIRMATORY_TEST_PENDING", clinician, "TEST_ORDERED",
                            {"test_id": t.id, "test_name": name, "lab": lab.name if lab else None, "detail": f"{name} at {lab.name if lab else 'TBD'}"}, True)
    run_at = due - timedelta(hours=24)
    if run_at > clock.now():
        notification_service.schedule_reminder(db, case, "REMINDER", run_at, "reminder_ack")
    audit_service.log(db, clinician, "CREATE", "test", t.id)
    if not auto: db.commit()
    return case


def get_test(db, tid):
    t = db.get(ConfirmatoryTest, tid)
    if not t: raise NotFound("TEST_NOT_FOUND", "Test not found")
    return t


def record_result(db, test, user, values: dict, interpretation: str, performed_at=None):
    if test.status == "DONE": raise AppError("INVALID_TRANSITION", "Result already recorded", 409)
    case = case_service.get_case(db, test.case_id)
    if user.role == "SCREENING_WORKER" and user.org_id != test.org_id: raise Forbidden("Only the performing lab can record this result")
    if interpretation not in ("NORMAL", "ABNORMAL", "INCONCLUSIVE"):
        raise AppError("VALIDATION_ERROR", "result_interpretation must be NORMAL, ABNORMAL or INCONCLUSIVE", 400)
    test.status, test.performed_at, test.result_values, test.result_interpretation = "DONE", performed_at or clock.now(), values, interpretation
    case_service.transition(db, case, "CONFIRMATORY_TEST_DONE", user, "TEST_RESULT_RECORDED",
                            {"test_id": test.id, "interpretation": interpretation, "detail": f"Result: {interpretation}"}, True)
    cfg = case.program.pathway_config
    if interpretation == "NORMAL":
        case_service.add_event(db, case, "CLOSURE_PROPOSED", None, {"closure_type": "CLOSED_NOT_ACTIONABLE", "evidence": ["NORMAL_CONFIRMATORY_RESULT"],
                                                                    "detail": "Confirmatory result normal – closure can be authorised"})
    else:
        need_ref = case.actionability in cfg["referral"]["required_for_levels"]
        case_service.add_event(db, case, "NOTE_ADDED", None, {"body": f"Confirmatory test {interpretation.lower()}. " + ("Referral recommended." if need_ref else "Primary-care management / follow-up recommended."), "system": True})
    audit_service.log(db, user, "UPDATE", "test", test.id)
    db.commit()
    return case
