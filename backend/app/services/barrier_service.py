from sqlalchemy import select
from app.ai import barrier_classifier
from app.core import clock
from app.core.errors import AppError
from app.db.models import BarrierReport, Referral
from app.services import audit_service, case_service, notification_service


def prompt_for_barrier(db, case):
    return notification_service.send(db, case, "RECOVERY", template_key="barrier_question")


def infer_from_text(free_text: str, language: str = "en"):
    return barrier_classifier.classify(free_text, language)


def report_barrier(db, case, reporter, category, free_text, severity=2, appointment_id=None, commit=True):
    from app.services import intervention_service, referral_service
    if category not in __import__("app.core.enums", fromlist=["BarrierCategory"]).BarrierCategory.ALL:
        raise AppError("VALIDATION_ERROR", "Unknown barrier category", 400)
    conf = 1.0
    by = "PATIENT" if getattr(reporter, "role", None) == "PATIENT" else "COORDINATOR" if reporter else "SYSTEM_INFERRED"
    if category == "OTHER" and free_text:
        inf = infer_from_text(free_text, getattr(reporter, "language", "en") or "en")
        category, conf = inf.category, inf.confidence
        if reporter is None or by == "PATIENT": by = "PATIENT" if by == "PATIENT" else "SYSTEM_INFERRED"
    b = BarrierReport(case_id=case.id, appointment_id=appointment_id, reported_by=by, category=category, free_text=free_text,
                      severity=severity or 2, reported_at=clock.now(), inferred_confidence=conf)
    db.add(b); db.flush()
    case_service.add_event(db, case, "BARRIER_REPORTED", reporter, {"barrier_id": b.id, "category": category, "free_text": free_text, "detail": category.replace("_", " ").title()}, visible=True)
    case_service.refresh_risk(db, case, "barrier_reported")
    if category == "PROVIDER_UNAVAILABLE":
        r = db.scalar(select(Referral).where(Referral.case_id == case.id).order_by(Referral.created_at.desc()))
        if r: referral_service.auto_rematch(db, case, r)
    rec = intervention_service.plan_for_case(db, case, b)
    if reporter is not None: audit_service.log(db, reporter, "CREATE", "barrier", b.id)
    if commit: db.commit()
    return b, rec


def resolve(db, barrier: BarrierReport):
    barrier.resolved, barrier.resolved_at = True, clock.now()
