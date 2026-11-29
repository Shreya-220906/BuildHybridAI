import hashlib, json
from sqlalchemy import select
from app.core import clock
from app.core.errors import AppError, NotFound
from app.db.models import IdempotencyKey, Patient, Program, Screening, User
from app.services import audit_service, case_service, closure_service, interpretation_service, serializers


def preview(db, program_code: str, raw_values: dict) -> dict:
    from app.services import program_service
    prog = program_service.get_config(db, program_code)
    errs = interpretation_service.validate_only(prog, raw_values)
    if errs: return {"actionability": None, "reasons": errs, "will_create_case": False, "valid": False, "rule_id": None}
    it = interpretation_service.interpret(prog, raw_values)
    return {"actionability": it.level, "reasons": it.reasons, "will_create_case": it.level != "NORMAL" or prog.pathway_config.get("create_case_for_normal", True),
            "valid": True, "rule_id": it.rule_id, "is_urgent": it.is_urgent}


def create_screening(db, user: User, payload: dict, idempotency_key: str | None):
    h = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    if idempotency_key:
        ex = db.get(IdempotencyKey, idempotency_key)
        if ex:
            if ex.request_hash != h: raise AppError("DUPLICATE", "Idempotency-Key was already used with a different request", 409)
            return ex.response_json
    patient = db.get(Patient, payload["patient_id"])
    if not patient: raise NotFound("PATIENT_NOT_FOUND", "Patient not found")
    prog = db.scalar(select(Program).where(Program.code == payload["program_code"]))
    if not prog or not prog.is_active: raise NotFound("PROGRAM_NOT_FOUND", "Program not found or inactive")
    it = interpretation_service.interpret(prog, payload["raw_values"])
    raw_clean = interpretation_service.sanitize_inputs(prog.pathway_config, payload["raw_values"])
    s = Screening(patient_id=patient.id, program_id=prog.id, org_id=user.org_id or patient.origin_org_id, performed_by_user_id=user.id,
                  performed_at=payload.get("performed_at") or clock.now(), raw_values=raw_clean,
                  interpretation={"level": it.level, "reasons": it.reasons, "rule_id": it.rule_id}, actionability=it.level,
                  idempotency_key=idempotency_key, notes=payload.get("notes"))
    db.add(s); db.flush()
    case = None
    if it.level != "NORMAL" or prog.pathway_config.get("create_case_for_normal", True):
        case = case_service.open_case(db, s, it)
        if it.level == "NORMAL": closure_service.close_normal_auto(db, case)
    audit_service.log(db, user, "CREATE", "screening", s.id, {"level": it.level})
    names = serializers.Names(db)
    if case:
        owner = case.owner.full_name if case.owner else "unassigned"
        msg = (f"Case {case.case_number} created, owner: {owner}, patient notified via {_last_channel(db, case)} in {patient.preferred_language}"
               if it.level != "NORMAL" else f"Normal result recorded; patient notified. Case {case.case_number} closed automatically.")
    else:
        msg = "Normal result recorded"
    resp = {"screening": serializers.screening_out(db, s, names), "case": serializers.case_summary(db, case, user) if case else None, "message": msg}
    if idempotency_key: db.add(IdempotencyKey(key=idempotency_key, request_hash=h, response_json=resp))
    db.commit()
    return resp


def _last_channel(db, case) -> str:
    from app.db.models import Notification
    n = db.scalar(select(Notification).where(Notification.case_id == case.id).order_by(Notification.created_at.desc()))
    return n.channel if n else "SMS"
