from sqlalchemy import func, select
from app.core import clock
from app.core.errors import AppError
from app.db.models import Case, User

OPEN = Case.status.notlike("CLOSED_%")


def get_workload(db, org_id: str) -> dict:
    rows = db.execute(select(Case.owner_user_id, func.count()).where(OPEN, Case.current_org_id == org_id,
                                                                  Case.owner_user_id.is_not(None)).group_by(Case.owner_user_id)).all()
    return {u: n for u, n in rows}


def _least_loaded(db, org_id: str, role: str):
    users = list(db.scalars(select(User).where(User.org_id == org_id, User.role == role, User.is_active)))
    if not users: return None
    load = get_workload(db, org_id)
    users.sort(key=lambda u: (load.get(u.id, 0), u.email))
    return users[0]


def auto_assign(db, case):
    from app.services import alert_service, case_service
    clinical = case.actionability in ("PRIORITY", "URGENT")
    role = "CLINICIAN" if clinical else "COORDINATOR"
    owner = _least_loaded(db, case.origin_org_id, role)
    case.owner_role_required = role
    if owner is None:
        case.owner_user_id = None
        alert_service.raise_unassigned(db, case)
        return None
    case.owner_user_id, case.owner_assigned_at, case.owner = owner.id, clock.now(), owner
    case_service.add_event(db, case, "OWNER_ASSIGNED", None, {"owner_id": owner.id, "owner_name": owner.full_name, "rule": f"auto: {role} with fewest open cases"}, visible=True)
    return owner


def reassign(db, case, new_owner_id: str, by_user, reason: str | None = None):
    from app.services import case_service
    new = db.get(User, new_owner_id)
    if not new or new.role not in ("CLINICIAN", "COORDINATOR"):
        raise AppError("VALIDATION_ERROR", "New owner must be an active CLINICIAN or COORDINATOR", 400)
    old = case.owner_user_id
    case.owner_user_id, case.owner_assigned_at, case.owner = new.id, clock.now(), new
    case_service.add_event(db, case, "OWNER_CHANGED", by_user, {"from": old, "to": new.id, "to_name": new.full_name, "reason": reason}, visible=True)
    from app.db.models import Alert
    for a in db.scalars(select(Alert).where(Alert.case_id == case.id, Alert.alert_type == "UNASSIGNED_CASE", Alert.status != "RESOLVED")):
        a.status, a.resolved_at = "RESOLVED", clock.now()
    db.commit()
    return case


def ensure_owner_on_transition(db, case, referral, clinician):
    """On referral accept: ownership moves to target-org clinician; origin owner becomes follow_up_watcher."""
    from app.services import case_service
    prev = case.owner_user_id
    case.follow_up_watcher_id = prev
    case.owner_user_id, case.owner_assigned_at, case.owner = clinician.id, clock.now(), clinician
    case.current_org_id = referral.to_org_id
    case_service.add_event(db, case, "OWNER_CHANGED", clinician, {"from": prev, "to": clinician.id, "to_name": clinician.full_name,
                                                              "follow_up_watcher": prev, "reason": "referral accepted"}, visible=True)
