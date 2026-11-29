from sqlalchemy import or_, select
from app.core import clock
from app.core.errors import AppError, Forbidden
from app.db.models import Alert, Case, User
from app.services import sla_service

SEV_RANK = {"INFO": 0, "WARNING": 1, "CRITICAL": 2}
ROLE_RANK = {"CLINICIAN": 0, "COORDINATOR": 1, "ADMIN": 2}


def raise_alert(db, type_: str, severity: str, title: str, detail: str, case, org_id, target_role: str,
                target_user_id=None, dedupe: bool = True) -> Alert:
    if dedupe and case is not None:
        ex = db.scalar(select(Alert).where(Alert.case_id == case.id, Alert.alert_type == type_, Alert.status != "RESOLVED"))
        if ex:
            if SEV_RANK[severity] > SEV_RANK[ex.severity] or ROLE_RANK.get(target_role, 0) > ROLE_RANK.get(ex.target_role, 0):
                ex.severity = severity if SEV_RANK[severity] > SEV_RANK[ex.severity] else ex.severity
                ex.target_role, ex.target_user_id, ex.detail, ex.title = target_role, target_user_id, detail, title
            return ex
    a = Alert(case_id=getattr(case, "id", None), org_id=org_id, alert_type=type_, severity=severity, status="OPEN", title=title,
              detail=detail, raised_at=clock.now(), target_role=target_role, target_user_id=target_user_id)
    db.add(a)
    db.flush()
    if case is not None:
        from app.services import case_service
        case_service.add_event(db, case, "ALERT_RAISED", None, {"alert_id": a.id, "alert_type": type_, "severity": severity, "title": title})
    return a


def raise_urgent(db, case):
    return raise_alert(db, "URGENT_RESULT", "CRITICAL", f"URGENT result: {case.patient.full_name} ({case.program.name})",
                       "Rule-based urgent result. Contact the patient and arrange same-day clinical review.", case,
                       case.current_org_id, "CLINICIAN", case.owner_user_id)


def raise_overdue(db, case, step: str, overdue_h: float):
    cfg = case.program.pathway_config
    sla = sla_service.sla_hours(cfg, case.actionability, step)
    level = 2 if overdue_h >= 2 * sla else 1 if overdue_h >= sla else 0
    role = escalation_ladder(case, overdue_h, sla)
    sev = "CRITICAL" if level == 2 or case.is_urgent else "WARNING"
    return raise_alert(db, "OVERDUE_STEP", sev, f"Overdue: {step.replace('_', ' ')} ({case.case_number})",
                       f"{case.patient.full_name}: step '{step}' is {overdue_h:.0f}h overdue (SLA {sla:.0f}h).", case,
                       case.current_org_id, role, case.owner_user_id if role in ("CLINICIAN",) or (case.owner and case.owner.role == role) else None)


def raise_unassigned(db, case):
    return raise_alert(db, "UNASSIGNED_CASE", "WARNING", f"Unassigned case {case.case_number}",
                       "No eligible owner found at the origin organisation. Please assign.", case, case.origin_org_id, "COORDINATOR")


def raise_referral_rejected(db, case, referral, reason: str):
    return raise_alert(db, "REFERRAL_REJECTED", "WARNING", f"Referral rejected ({case.case_number})",
                       f"Referral to {referral.to_org_id} rejected: {reason}. Re-match options available.", case,
                       case.current_org_id, "CLINICIAN", case.owner_user_id, dedupe=False)


def raise_unreachable(db, case):
    return raise_alert(db, "PATIENT_UNREACHABLE", "CRITICAL", f"Patient unreachable ({case.case_number})",
                       "Multiple outreach attempts failed. Human decision needed.", case, case.current_org_id, "COORDINATOR")


def escalation_ladder(case, overdue_hours: float, sla: float) -> str:
    if overdue_hours >= 2 * sla: return "ADMIN"
    if overdue_hours >= sla: return "COORDINATOR"
    return case.owner.role if case.owner and case.owner.role in ("CLINICIAN", "COORDINATOR") else "COORDINATOR"


def acknowledge(db, alert: Alert, user):
    if alert.status == "OPEN":
        alert.status, alert.acknowledged_by_user_id, alert.acknowledged_at = "ACKNOWLEDGED", user.id, clock.now()
    db.commit()
    return alert


def resolve(db, alert: Alert, user, note: str | None = None):
    if alert.status == "RESOLVED": return alert   # already resolved: no second timeline event, no changed timestamp
    alert.status, alert.resolved_at = "RESOLVED", clock.now()
    if not alert.acknowledged_by_user_id: alert.acknowledged_by_user_id, alert.acknowledged_at = user.id, clock.now()
    if alert.case_id:
        from app.services import case_service
        case = db.get(Case, alert.case_id)
        case_service.add_event(db, case, "ALERT_RESOLVED", user, {"alert_id": alert.id, "note": note})
    db.commit()
    return alert


def resolve_open_for_case(db, case):
    for a in db.scalars(select(Alert).where(Alert.case_id == case.id, Alert.status != "RESOLVED")):
        a.status, a.resolved_at = "RESOLVED", clock.now()


def list_alerts(db, user: User, status=None, severity=None, alert_type=None, mine=False, page=1, page_size=20):
    q = select(Alert)
    if user.role != "ADMIN":
        q = q.where(or_(Alert.org_id == user.org_id, Alert.target_user_id == user.id))
    if status: q = q.where(Alert.status == status)
    if severity: q = q.where(Alert.severity == severity)
    if alert_type: q = q.where(Alert.alert_type == alert_type)
    if mine: q = q.where(or_(Alert.target_user_id == user.id, (Alert.target_user_id.is_(None)) & (Alert.target_role == user.role)))
    rows = list(db.scalars(q))
    rows.sort(key=lambda a: (-SEV_RANK[a.severity], a.status != "OPEN", -a.raised_at.timestamp()))
    total = len(rows)
    return rows[(page - 1) * page_size: page * page_size], total


def db_open(db, case, alert_type: str):
    return list(db.scalars(select(Alert).where(Alert.case_id == case.id, Alert.alert_type == alert_type, Alert.status != "RESOLVED")))
