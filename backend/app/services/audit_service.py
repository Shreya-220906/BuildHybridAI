from app.core import clock
from app.db.models import AIDecision, AuditLog


def log(db, user, action: str, entity_type: str, entity_id: str, meta: dict | None = None):
    db.add(AuditLog(user_id=getattr(user, "id", None), action=action, entity_type=entity_type, entity_id=str(entity_id),
                    occurred_at=clock.now(), meta=meta or {}))


def record_ai(db, case_id, module: str, input_snapshot: dict, output: dict, explanation: dict, model_version: str,
              human_action: str = "PENDING") -> AIDecision:
    d = AIDecision(case_id=case_id, module=module, input_snapshot=input_snapshot, output=output, explanation=explanation,
                   model_version=model_version, human_action=human_action)
    db.add(d)
    db.flush()
    return d


def set_human_action(db, decision_id: str | None, user, action: str):
    if not decision_id: return
    d = db.get(AIDecision, decision_id)
    if d:
        d.human_action, d.human_user_id, d.human_action_at = action, getattr(user, "id", None), clock.now()
