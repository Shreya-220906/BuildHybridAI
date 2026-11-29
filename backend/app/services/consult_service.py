from sqlalchemy import func, select
from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.db.models import Case, ConsultMessage, Consultation, Referral, User
from app.services import alert_service, audit_service, case_service, ownership_service

EARLY = ("PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED")


def _open_consult(db, case):
    return db.scalar(select(Consultation).where(Consultation.case_id == case.id, Consultation.consult_type == "PATIENT_CLINICIAN",
                                                Consultation.status.in_(["REQUESTED", "SCHEDULED"])))


def _pick_clinician(db, case):
    if case.owner and case.owner.role == "CLINICIAN": return case.owner
    users = list(db.scalars(select(User).where(User.org_id == case.current_org_id, User.role == "CLINICIAN", User.is_active)))
    load = ownership_service.get_workload(db, case.current_org_id)
    users.sort(key=lambda u: (load.get(u.id, 0), u.email))
    return users[0] if users else None


def auto_request(db, case):
    if _open_consult(db, case): return
    to = _pick_clinician(db, case)
    c = Consultation(case_id=case.id, consult_type="PATIENT_CLINICIAN", mode="TELE", status="REQUESTED", requested_by_patient=False,
                     to_clinician_id=to.id if to else None, reason="Auto-requested after result acknowledgement")
    db.add(c); db.flush()
    case_service.add_event(db, case, "CONSULT_REQUESTED", None, {"consultation_id": c.id, "auto": True}, visible=True)
    if case.status in EARLY:
        case_service.transition(db, case, "CONSULTATION_PENDING", None, "CONSULT_REQUESTED", {"consultation_id": c.id, "auto": True}, True)


def request_consult(db, case, requester: User, payload: dict) -> Consultation:
    ctype = payload.get("consult_type") or "PATIENT_CLINICIAN"
    if requester.role == "PATIENT":
        ctype = "PATIENT_CLINICIAN"
    elif requester.role not in ("CLINICIAN", "COORDINATOR"):
        raise Forbidden()
    if ctype == "PATIENT_CLINICIAN":
        ex = _open_consult(db, case)
        if ex: return ex
    to_id = payload.get("to_clinician_id")
    if ctype == "CLINICIAN_CLINICIAN" and not to_id:
        ref = db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status.in_(["PENDING", "ACCEPTED"])).order_by(Referral.created_at.desc()))
        tgt = db.scalar(select(User).where(User.org_id == ref.to_org_id, User.role == "CLINICIAN")) if ref else None
        if not tgt: raise AppError("VALIDATION_ERROR", "to_clinician_id is required for clinician-to-clinician consults", 400)
        to_id = tgt.id
    if ctype == "PATIENT_CLINICIAN" and not to_id:
        t = _pick_clinician(db, case); to_id = t.id if t else None
    c = Consultation(case_id=case.id, consult_type=ctype, mode=payload.get("mode") or "TELE", status="REQUESTED",
                     requested_by_user_id=None if requester.role == "PATIENT" else requester.id, requested_by_patient=requester.role == "PATIENT",
                     from_clinician_id=requester.id if ctype == "CLINICIAN_CLINICIAN" else None, to_clinician_id=to_id,
                     scheduled_at=None, reason=payload.get("reason"))
    db.add(c); db.flush()
    body = payload.get("reason") or "Consultation requested"
    if payload.get("question_for_specialist"): body += f"\nQuestion: {payload['question_for_specialist']}"
    db.add(ConsultMessage(consultation_id=c.id, sender_user_id=requester.id, sender_is_patient=requester.role == "PATIENT", body=body, sent_at=clock.now()))
    payload_ev = {"consultation_id": c.id, "type": ctype}
    if ctype == "PATIENT_CLINICIAN" and case.status in EARLY:
        case_service.transition(db, case, "CONSULTATION_PENDING", requester, "CONSULT_REQUESTED", payload_ev, True)
    else:
        case_service.add_event(db, case, "CONSULT_REQUESTED", requester, payload_ev, visible=ctype == "PATIENT_CLINICIAN")
    audit_service.log(db, requester, "CREATE", "consultation", c.id)
    db.commit()
    return c


def get_consult(db, cid: str) -> Consultation:
    c = db.get(Consultation, cid)
    if not c: raise NotFound("CONSULTATION_NOT_FOUND", "Consultation not found")
    return c


def assert_participant(db, c: Consultation, user: User):
    case = db.get(Case, c.case_id)
    if user.id in (c.to_clinician_id, c.from_clinician_id): return case
    case_service.assert_can_view_case(db, user, case)
    return case


def schedule(db, c, clinician, when, mode, link=None):
    c.scheduled_at, c.mode, c.status = when, mode or c.mode, "SCHEDULED"
    c.meeting_link = link or f"https://meet.screen2care.demo/{c.id[:8]}"
    db.commit()
    return c


def post_message(db, c, user, body: str):
    assert_participant(db, c, user)
    db.add(ConsultMessage(consultation_id=c.id, sender_user_id=user.id, sender_is_patient=user.role == "PATIENT", body=body, sent_at=clock.now()))
    db.commit()
    return c


def complete(db, c: Consultation, clinician: User, summary: str, advice: str, outcome: str):
    from app.services import test_service
    case = assert_participant(db, c, clinician)
    if c.status == "COMPLETED": raise AppError("INVALID_TRANSITION", "Consultation already completed", 409)
    c.status, c.completed_at, c.summary, c.advice, c.outcome = "COMPLETED", clock.now(), summary, advice, outcome
    if not c.to_clinician_id: c.to_clinician_id = clinician.id
    ev = {"consultation_id": c.id, "outcome": outcome, "summary": summary, "detail": summary}
    if c.consult_type == "CLINICIAN_CLINICIAN":
        case_service.add_event(db, case, "CONSULT_COMPLETED", clinician, ev)
        db.commit(); return case
    if case.status in EARLY:
        case_service.transition(db, case, "CONSULTATION_PENDING", clinician, "CONSULT_REQUESTED", {"consultation_id": c.id}, True)
    if case.status == "CONSULTATION_PENDING":
        case_service.transition(db, case, "CONSULTED", clinician, "CONSULT_COMPLETED", ev, True)
    else:
        case_service.add_event(db, case, "CONSULT_COMPLETED", clinician, ev, visible=True)
    if outcome == "NEEDS_CONFIRMATORY_TEST":
        test_service.order(db, case, clinician, auto=True)
    elif outcome in ("REASSURE_AND_SURVEIL", "TREAT_IN_PRIMARY_CARE") and case.status == "CONSULTED":
        kind = "SURVEILLANCE" if outcome == "REASSURE_AND_SURVEIL" else "TREATMENT"
        case_service.transition(db, case, "TREATMENT_OR_SURVEILLANCE_STARTED", clinician, "TREATMENT_STARTED", {"kind": kind, "detail": f"{kind.title()} in primary care"}, True)
    elif outcome == "URGENT_ADMIT":
        case.is_escalated = True
        case_service.add_event(db, case, "ESCALATED", clinician, {"reason": "Urgent admission advised at consultation"})
        alert_service.raise_alert(db, "URGENT_RESULT", "CRITICAL", f"Urgent admit advised ({case.case_number})", "Create an urgent referral now.", case,
                                  case.current_org_id, "CLINICIAN", case.owner_user_id)
    audit_service.log(db, clinician, "UPDATE", "consultation", c.id, {"op": "complete"})
    db.commit()
    return case


def inbox(db, clinician: User, status=None):
    q = select(Consultation).where(Consultation.to_clinician_id == clinician.id)
    if status: q = q.where(Consultation.status == status)
    return list(db.scalars(q.order_by(Consultation.created_at.desc())))
