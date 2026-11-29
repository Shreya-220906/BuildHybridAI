import logging
from datetime import timedelta
from sqlalchemy import select
from app.ai import channel_selector, explainer
from app.core import clock
from app.core.errors import AppError
from app.db.models import Notification, Patient
from app.services import alert_service, audit_service, case_service, sla_service

log = logging.getLogger("s2c.gateway")


class NotificationGateway:
    def send(self, n: Notification) -> bool: raise NotImplementedError


class SimulatedGateway(NotificationGateway):
    """Writes to log only. A real gateway (e.g. Twilio / MSG91 / WhatsApp BSP) would implement send()."""
    def send(self, n):
        log.info("SIMULATED %s to patient=%s lang=%s: %s", n.channel, n.patient_id, n.language, n.rendered_text)
        return True


gateway: NotificationGateway = SimulatedGateway()


def build_ctx(db, case, extra: dict | None = None) -> dict:
    org = case.origin_org if hasattr(case, "origin_org") else None
    from app.db.models import Organization
    org = db.get(Organization, case.origin_org_id)
    cfg = case.program.pathway_config
    first = case.patient.full_name.split()[0]
    deadline = clock.now() + timedelta(hours=sla_service.sla_hours(cfg, case.actionability if case.actionability != "NORMAL" else "ROUTINE_FOLLOWUP", "consult"))
    ctx = {"name": first, "program_code": case.program.code, "level": case.actionability, "deadline": deadline,
           "contact": (org.phone if org else "") or "", "org": org.name if org else ""}
    ctx.update(extra or {})
    return ctx


def send(db, case, purpose: str, channel=None, language=None, custom_text=None, template_key="result_notice",
         ctx_extra=None, scheduled_at=None, actor=None, emit_event=True) -> Notification:
    p: Patient = case.patient
    lang = language or p.preferred_language
    ch = channel or channel_selector.choose_notification_channel(p.preferred_channel, p.alt_channels or [], p.has_smartphone,
                                                                 p.consent_notifications, p.literacy_level, purpose)
    text = custom_text or explainer.render(template_key, lang, build_ctx(db, case, ctx_extra))
    attempt = (db.query(Notification).filter(Notification.case_id == case.id, Notification.purpose == purpose).count()) + 1
    n = Notification(case_id=case.id, patient_id=p.id, channel=ch, language=lang, template_key=template_key, rendered_text=text,
                     status="QUEUED", scheduled_at=scheduled_at or clock.now(), purpose=purpose, attempt_no=attempt)
    db.add(n)
    db.flush()
    if ch == "COORDINATOR_CALL" and not p.consent_notifications:
        alert_service.raise_alert(db, "HIGH_DROPOFF_RISK", "WARNING", f"Call patient: no SMS consent ({case.case_number})",
                                  "Patient has not consented to notifications. A coordinator must call.", case, case.current_org_id, "COORDINATOR",
                                  case.owner_user_id if case.owner and case.owner.role == "COORDINATOR" else None)
        return n
    if n.scheduled_at <= clock.now():
        _dispatch(db, case, n, actor, emit_event)
    return n


def _dispatch(db, case, n, actor=None, emit_event=True):
    ok = gateway.send(n)
    n.status, n.sent_at, n.failure_reason = ("SENT", clock.now(), None) if ok else ("FAILED", None, "gateway error")
    if emit_event:
        case_service.add_event(db, case, "NOTIFICATION_SENT", actor, _payload(n), visible=True)


def _payload(n):
    return {"notification_id": n.id, "channel": n.channel, "language": n.language, "purpose": n.purpose, "detail": f"via {n.channel} in {n.language}"}


def send_result_notice(db, case) -> Notification:
    purpose = "URGENT" if case.is_urgent else "RESULT_NOTICE"
    n = send(db, case, purpose, emit_event=False)
    if n.status == "SENT" and case.status == "RESULT_RECORDED":
        case_service.transition(db, case, "PATIENT_NOTIFIED", None, "NOTIFICATION_SENT", _payload(n), visible_to_patient=True)
    elif n.status == "SENT":
        case_service.add_event(db, case, "NOTIFICATION_SENT", None, _payload(n), visible=True)
    return n


def manual_send(db, case, user, payload: dict):
    purpose = payload.get("purpose") or "REMINDER"
    tk = "result_notice" if purpose in ("RESULT_NOTICE", "URGENT") else "reminder_ack"
    first = purpose in ("RESULT_NOTICE", "URGENT") and case.status == "RESULT_RECORDED"
    n = send(db, case, purpose, payload.get("channel"), payload.get("language"), payload.get("custom_text"), tk, actor=user, emit_event=not first)
    if first and n.status == "SENT":
        case_service.transition(db, case, "PATIENT_NOTIFIED", user, "NOTIFICATION_SENT", _payload(n), True)
    audit_service.log(db, user, "CREATE", "notification", n.id)
    db.commit()
    return n


def mark_delivered(db, n: Notification):
    n.status, n.delivered_at = "DELIVERED", clock.now()
    case = db.get(case_service.Case, n.case_id)
    case_service.add_event(db, case, "NOTIFICATION_DELIVERED", None, {"notification_id": n.id})


def simulate_delivery(db) -> int:
    cut = clock.now() - timedelta(minutes=2)
    rows = list(db.scalars(select(Notification).where(Notification.status == "SENT", Notification.sent_at <= cut)))
    for n in rows: mark_delivered(db, n)
    return len(rows)


def dispatch_due(db) -> int:
    rows = list(db.scalars(select(Notification).where(Notification.status == "QUEUED", Notification.scheduled_at <= clock.now(),
                                                      Notification.channel != "COORDINATOR_CALL")))
    for n in rows: _dispatch(db, db.get(case_service.Case, n.case_id), n)
    return len(rows)


def schedule_reminder(db, case, purpose, run_at, template_key="appointment_reminder", ctx_extra=None):
    return send(db, case, purpose, template_key=template_key, ctx_extra=ctx_extra, scheduled_at=run_at)


def render_phone_outbox(db, patient_id: str):
    return list(db.scalars(select(Notification).where(Notification.patient_id == patient_id, Notification.status.in_(["SENT", "DELIVERED", "READ", "ACKNOWLEDGED"]))
                           .order_by(Notification.sent_at.desc())))
