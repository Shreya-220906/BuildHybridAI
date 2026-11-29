from sqlalchemy import select
from app.core import clock
from app.core.errors import AppError, Forbidden
from app.db.models import Appointment, CaseEvent, ConfirmatoryTest, Intervention
from app.services import alert_service, audit_service, case_service, notification_service

CLOSURE_TYPES = ["CLOSED_COMPLETED", "CLOSED_NOT_ACTIONABLE", "CLOSED_PATIENT_DECLINED", "CLOSED_UNREACHABLE", "CLOSED_TRANSFERRED", "CLOSED_OTHER"]
AUTO_EVIDENCE = {"PATIENT_ATTENDED_SPECIALIST", "TREATMENT_STARTED", "SURVEILLANCE_SCHEDULED", "NORMAL_CONFIRMATORY_RESULT", "UNREACHABLE_AFTER_ATTEMPTS"}
EVIDENCE_RULES = {  # closure_type -> (required evidence description)
    "CLOSED_COMPLETED": "any one of program closure_evidence_any_of (auto-verified) OR CLINICIAN_OVERRIDE with note",
    "CLOSED_NOT_ACTIONABLE": "NORMAL_CONFIRMATORY_RESULT (auto-verified)",
    "CLOSED_PATIENT_DECLINED": "PATIENT_DECLINED_DOCUMENTED + note + clinician",
    "CLOSED_UNREACHABLE": "UNREACHABLE_AFTER_ATTEMPTS (>=3 executed attempts across >=2 channels, auto-verified) + human",
    "CLOSED_TRANSFERRED": "TRANSFERRED_OUT + note",
    "CLOSED_OTHER": "CLINICIAN_OVERRIDE + note (reason)",
}


def collect_evidence(db, case) -> set:
    ev = set()
    appts = list(db.scalars(select(Appointment).where(Appointment.case_id == case.id, Appointment.status == "ATTENDED")))
    if any(a.appointment_type in ("SPECIALIST_CONSULT", "TREATMENT") or a.referral_id for a in appts): ev.add("PATIENT_ATTENDED_SPECIALIST")
    if any(a.appointment_type == "SURVEILLANCE" for a in appts): ev.add("SURVEILLANCE_SCHEDULED")
    for e in db.scalars(select(CaseEvent).where(CaseEvent.case_id == case.id, CaseEvent.event_type == "TREATMENT_STARTED")):
        ev.add("SURVEILLANCE_SCHEDULED" if (e.payload or {}).get("kind") == "SURVEILLANCE" else "TREATMENT_STARTED")
    if db.scalar(select(ConfirmatoryTest.id).where(ConfirmatoryTest.case_id == case.id, ConfirmatoryTest.status == "DONE", ConfirmatoryTest.result_interpretation == "NORMAL")):
        ev.add("NORMAL_CONFIRMATORY_RESULT")
    ivs = list(db.scalars(select(Intervention).where(Intervention.case_id == case.id, Intervention.status.in_(["EXECUTED", "SUCCEEDED", "FAILED"]))))
    if len(ivs) >= 3 and len({i.channel for i in ivs}) >= 2: ev.add("UNREACHABLE_AFTER_ATTEMPTS")
    return ev


def suggested_type(db, case) -> str:
    ev = collect_evidence(db, case)
    if "NORMAL_CONFIRMATORY_RESULT" in ev and not ({"PATIENT_ATTENDED_SPECIALIST", "TREATMENT_STARTED"} & ev): return "CLOSED_NOT_ACTIONABLE"
    return "CLOSED_COMPLETED"


def can_close(db, case, closure_type: str, claimed: list | None = None, user=None, note: str | None = None) -> dict:
    claimed = set(claimed or [])
    auto = collect_evidence(db, case)
    cfg = case.program.pathway_config
    note_ok = bool(note and len(note.strip()) >= 3)
    human_ok = user is None or user.role in ("CLINICIAN", "ADMIN")
    sat, missing = set(), []
    if closure_type == "CLOSED_COMPLETED":
        any_of = set(cfg["closure_evidence_any_of"])
        sat = auto & any_of
        if not sat and "CLINICIAN_OVERRIDE" in claimed and note and len(note.strip()) >= 10 and human_ok: sat = {"CLINICIAN_OVERRIDE"}
        if not sat: missing = sorted(any_of) + ["(or CLINICIAN_OVERRIDE with a note of at least 10 characters)"]
    elif closure_type == "CLOSED_NOT_ACTIONABLE":
        sat = auto & {"NORMAL_CONFIRMATORY_RESULT"}
        if not sat: missing = ["NORMAL_CONFIRMATORY_RESULT"]
    elif closure_type == "CLOSED_PATIENT_DECLINED":
        if "PATIENT_DECLINED_DOCUMENTED" in claimed: sat.add("PATIENT_DECLINED_DOCUMENTED")
        else: missing.append("PATIENT_DECLINED_DOCUMENTED")
        if not note_ok: missing.append("note")
        if not human_ok or (user and user.role != "CLINICIAN" and user.role != "ADMIN"): missing.append("clinician authorisation")
    elif closure_type == "CLOSED_UNREACHABLE":
        if "UNREACHABLE_AFTER_ATTEMPTS" in auto: sat.add("UNREACHABLE_AFTER_ATTEMPTS")
        else: missing.append("UNREACHABLE_AFTER_ATTEMPTS (>=3 executed attempts across >=2 channels)")
        if not human_ok: missing.append("clinician authorisation")
    elif closure_type == "CLOSED_TRANSFERRED":
        if "TRANSFERRED_OUT" in claimed: sat.add("TRANSFERRED_OUT")
        else: missing.append("TRANSFERRED_OUT")
        if not note_ok: missing.append("note")
    elif closure_type == "CLOSED_OTHER":
        if "CLINICIAN_OVERRIDE" in claimed and note and len(note.strip()) >= 10 and human_ok: sat.add("CLINICIAN_OVERRIDE")
        else: missing.append("CLINICIAN_OVERRIDE with reason note (>=10 chars)")
    else:
        raise AppError("VALIDATION_ERROR", "Unknown closure_type", 400)
    return {"can_close": not missing, "satisfied": sorted(sat), "missing": missing, "suggested_closure_type": suggested_type(db, case), "requirement": EVIDENCE_RULES[closure_type]}


def propose(db, case, user, closure_type, evidence, note):
    if case.status.startswith("CLOSED_"): raise AppError("INVALID_TRANSITION", "Case already closed", 409)
    chk = can_close(db, case, closure_type, evidence, user, note)
    case_service.add_event(db, case, "CLOSURE_PROPOSED", user, {"closure_type": closure_type, "evidence": evidence, "note": note, "check": chk,
                                                              "detail": f"Proposed {closure_type}"})
    audit_service.log(db, user, "UPDATE", "case", case.id, {"op": "propose_closure"})
    db.commit()
    return case


def close(db, case, user, closure_type, evidence, note):
    if user.role not in ("CLINICIAN", "ADMIN"): raise Forbidden("Only a clinician or admin can close a case")
    if case.status.startswith("CLOSED_"): raise AppError("INVALID_TRANSITION", "Case already closed", 409)
    chk = can_close(db, case, closure_type, evidence, user, note)
    if not chk["can_close"]:
        raise AppError("CLOSURE_BLOCKED", "Closure blocked: required evidence is missing", 409, {"missing_evidence": chk["missing"], "satisfied": chk["satisfied"], "requirement": chk["requirement"]})
    case.closure_type, case.closed_at, case.closed_by_user_id, case.closure_note = closure_type, clock.now(), user.id, note
    case_service.transition(db, case, closure_type, user, "CASE_CLOSED", {"closure_type": closure_type, "evidence": chk["satisfied"], "note": note, "detail": f"Closed – {closure_type}"}, True)
    alert_service.resolve_open_for_case(db, case)
    if closure_type in ("CLOSED_COMPLETED", "CLOSED_NOT_ACTIONABLE"):
        notification_service.send(db, case, "REMINDER", template_key="closure_done")
    audit_service.log(db, user, "CLOSE", "case", case.id, {"type": closure_type})
    db.commit()
    return case


def close_normal_auto(db, case):
    case.closure_type, case.closed_at, case.closure_note = "CLOSED_NOT_ACTIONABLE", clock.now(), "Normal screening result – auto-closed"
    case_service.transition(db, case, "CLOSED_NOT_ACTIONABLE", None, "CASE_CLOSED", {"closure_type": "CLOSED_NOT_ACTIONABLE", "evidence": [], "note": case.closure_note, "auto": True}, True)
