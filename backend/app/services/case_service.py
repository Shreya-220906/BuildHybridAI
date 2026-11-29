"""Owns the case state machine. Only transition() may write cases.status."""
from sqlalchemy import func, or_, select
from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.db.models import Appointment, Case, CaseEvent, Consultation, Intervention, Referral, User
from app.services import alert_service, audit_service, sla_service

CLOSED = ["CLOSED_COMPLETED", "CLOSED_NOT_ACTIONABLE", "CLOSED_PATIENT_DECLINED", "CLOSED_UNREACHABLE", "CLOSED_TRANSFERRED", "CLOSED_OTHER"]
_CL = set(CLOSED)
ALLOWED_TRANSITIONS: dict[str, set] = {
    "RESULT_RECORDED": {"PATIENT_NOTIFIED"} | _CL,
    "PATIENT_NOTIFIED": {"PATIENT_ACKNOWLEDGED", "CONSULTATION_PENDING", "CONFIRMATORY_TEST_PENDING", "REFERRAL_PENDING"} | _CL,
    "PATIENT_ACKNOWLEDGED": {"CONSULTATION_PENDING", "CONSULTED", "CONFIRMATORY_TEST_PENDING", "REFERRAL_PENDING"} | _CL,
    "CONSULTATION_PENDING": {"CONSULTED", "CONFIRMATORY_TEST_PENDING", "REFERRAL_PENDING"} | _CL,
    "CONSULTED": {"CONFIRMATORY_TEST_PENDING", "REFERRAL_PENDING", "TREATMENT_OR_SURVEILLANCE_STARTED", "APPOINTMENT_BOOKED"} | _CL,
    "CONFIRMATORY_TEST_PENDING": {"CONFIRMATORY_TEST_DONE"} | _CL,
    "CONFIRMATORY_TEST_DONE": {"REFERRAL_PENDING", "TREATMENT_OR_SURVEILLANCE_STARTED", "APPOINTMENT_BOOKED"} | _CL,
    "REFERRAL_PENDING": {"REFERRAL_ACCEPTED", "REFERRAL_PENDING"} | _CL,
    "REFERRAL_ACCEPTED": {"APPOINTMENT_BOOKED"} | _CL,
    "APPOINTMENT_BOOKED": {"APPOINTMENT_ATTENDED", "APPOINTMENT_MISSED", "APPOINTMENT_BOOKED", "REFERRAL_ACCEPTED"} | _CL,
    "APPOINTMENT_MISSED": {"RECOVERY_IN_PROGRESS"} | _CL,
    "RECOVERY_IN_PROGRESS": {"APPOINTMENT_BOOKED", "REFERRAL_PENDING"} | _CL,
    "APPOINTMENT_ATTENDED": {"TREATMENT_OR_SURVEILLANCE_STARTED"} | _CL,
    "TREATMENT_OR_SURVEILLANCE_STARTED": set(_CL),
    **{c: set() for c in CLOSED},
}

NEXT_ACTION = {
    "RESULT_RECORDED": "Notify the patient", "PATIENT_NOTIFIED": "Waiting for patient to acknowledge",
    "PATIENT_ACKNOWLEDGED": "Consult the patient / order test", "CONSULTATION_PENDING": "Complete the consultation",
    "CONSULTED": "Order test or create referral", "CONFIRMATORY_TEST_PENDING": "Record confirmatory test result",
    "CONFIRMATORY_TEST_DONE": "Create referral or propose closure", "REFERRAL_PENDING": "Waiting for specialist to accept referral",
    "REFERRAL_ACCEPTED": "Patient to book appointment", "APPOINTMENT_BOOKED": "Waiting for appointment",
    "APPOINTMENT_MISSED": "Find out why the patient missed", "RECOVERY_IN_PROGRESS": "Recovery action in progress – rebook",
    "APPOINTMENT_ATTENDED": "Confirm treatment/surveillance started", "TREATMENT_OR_SURVEILLANCE_STARTED": "Verify evidence and close the case",
}
NEXT_ACTION_PATIENT = {
    "RESULT_RECORDED": "We are preparing your result", "PATIENT_NOTIFIED": "Please read your result and tap OK",
    "PATIENT_ACKNOWLEDGED": "A doctor will speak with you", "CONSULTATION_PENDING": "Talk to your doctor",
    "CONSULTED": "Your doctor is arranging the next step", "CONFIRMATORY_TEST_PENDING": "Please get your confirmation test done",
    "CONFIRMATORY_TEST_DONE": "Your doctor is arranging a specialist", "REFERRAL_PENDING": "We are arranging your specialist visit",
    "REFERRAL_ACCEPTED": "Please book your appointment", "APPOINTMENT_BOOKED": "Please attend your appointment",
    "APPOINTMENT_MISSED": "We would like to help – tell us what happened", "RECOVERY_IN_PROGRESS": "Please rebook your visit",
    "APPOINTMENT_ATTENDED": "Your care team is confirming your treatment plan", "TREATMENT_OR_SURVEILLANCE_STARTED": "Your care is under way",
}
EVENT_TITLES = {  # event_type: (staff title, patient title or None=hidden)
    "CASE_OPENED": ("Case opened", "Your screening result was recorded"), "OWNER_ASSIGNED": ("Owner assigned", "A care team member is responsible for you"),
    "OWNER_CHANGED": ("Owner changed", "Your care team changed"), "NOTIFICATION_SENT": ("Patient notified", "You were sent your result"),
    "NOTIFICATION_DELIVERED": ("Notification delivered", None), "PATIENT_ACKNOWLEDGED": ("Patient acknowledged", "You confirmed you saw your result"),
    "UNDERSTANDING_CHECKED": ("Understanding check", "You answered the understanding question"),
    "CONSULT_REQUESTED": ("Consultation requested", "A consultation was requested"), "CONSULT_COMPLETED": ("Consultation completed", "You spoke with a doctor"),
    "TEST_ORDERED": ("Confirmatory test ordered", "A confirmation test was arranged"), "TEST_RESULT_RECORDED": ("Test result recorded", "Your test result was recorded"),
    "REFERRAL_CREATED": ("Referral created", "You were referred to a specialist"), "REFERRAL_ACCEPTED": ("Referral accepted", "A specialist accepted your referral"),
    "REFERRAL_REJECTED": ("Referral rejected", "We are finding another specialist for you"), "REFERRAL_REMATCHED": ("Referral re-matched", None),
    "APPOINTMENT_OFFERED": ("Slots offered", "Appointment times are available"), "APPOINTMENT_BOOKED": ("Appointment booked", "Your appointment is booked"),
    "APPOINTMENT_ATTENDED": ("Appointment attended", "You attended your appointment"), "APPOINTMENT_MISSED": ("Appointment missed", "Your appointment was missed"),
    "BARRIER_REPORTED": ("Barrier reported", "You told us what is making this difficult"), "INTERVENTION_PLANNED": ("Intervention planned", None), "INTERVENTION_ACCEPTED": ("Recovery action accepted", None),
    "INTERVENTION_EXECUTED": ("Intervention executed", "We reached out to help you"), "ALERT_RAISED": ("Alert raised", None),
    "ALERT_RESOLVED": ("Alert resolved", None), "ESCALATED": ("Case escalated", None), "TREATMENT_STARTED": ("Treatment/surveillance started", "Your treatment plan has started"),
    "CLOSURE_PROPOSED": ("Closure proposed", None), "CASE_CLOSED": ("Case closed", "Your follow-up is complete"), "NOTE_ADDED": ("Note added", "A note was added for you"),
}
CLINICAL_EVENTS = {"CONSULT_REQUESTED", "CONSULT_COMPLETED", "TEST_ORDERED", "TEST_RESULT_RECORDED", "REFERRAL_CREATED", "REFERRAL_ACCEPTED",
                   "REFERRAL_REJECTED", "REFERRAL_REMATCHED", "TREATMENT_STARTED", "NOTE_ADDED"}


def add_event(db, case, event_type, actor, payload=None, visible=False, from_status=None, to_status=None, actor_type=None, at=None):
    at_ = actor_type or ("PATIENT" if getattr(actor, "role", None) == "PATIENT" else "USER" if actor else "SYSTEM")
    ev = CaseEvent(case_id=case.id, event_type=event_type, from_status=from_status, to_status=to_status,
                   actor_user_id=getattr(actor, "id", None), actor_type=at_, occurred_at=at or clock.now(), payload=payload or {},
                   visible_to_patient=visible, message_key="event." + event_type.lower())
    db.add(ev)
    return ev


def transition(db, case, to_status, actor, event_type, payload=None, visible_to_patient=False):
    frm = case.status
    if to_status not in ALLOWED_TRANSITIONS.get(frm, set()):
        raise AppError("INVALID_TRANSITION", f"Cannot move case from {frm} to {to_status}", 409, {"from": frm, "to": to_status})
    now = clock.now()
    if case.current_step_due_at and now > case.current_step_due_at:
        case.delay_minutes_total += int((now - case.current_step_due_at).total_seconds() // 60)
    case.status = to_status
    if to_status in _CL:
        case.current_step_due_at = None
    else:
        case.current_step_due_at = sla_service.compute_due(case, case.program.pathway_config)
    add_event(db, case, event_type, actor, payload, visible_to_patient, from_status=frm, to_status=to_status)
    db.flush()
    return case


def _case_number(db) -> str:
    n = (db.scalar(select(func.count()).select_from(Case)) or 0) + 1
    return f"C-{clock.now().year}-{n:06d}"


def nearest_provider_km(db, patient) -> float:
    from app.db.models import Organization
    from app.core.geo import distance_km
    orgs = db.scalars(select(Organization).where(Organization.org_type.in_(["HOSPITAL", "SPECIALIST_CLINIC"]), Organization.is_active))
    ds = [distance_km(patient.lat, patient.lng, o.lat, o.lng) for o in orgs]
    return min(ds) if ds else 10.0


def refresh_risk(db, case, reason: str):
    from app.ai import risk_model
    prior = db.scalar(select(func.count()).select_from(Appointment).where(Appointment.patient_id == case.patient_id, Appointment.status == "MISSED")) or 0
    from app.db.models import Notification
    acked = db.scalar(select(func.count()).select_from(Notification).where(Notification.case_id == case.id, Notification.acknowledged_at.is_not(None))) or 0
    hist = {"prior_missed": prior, "hours_since_result": (clock.now() - case.opened_at).total_seconds() / 3600, "acknowledged": acked > 0,
            "matched_cost_tier": case.current_org.cost_tier if case.current_org else 1, "nearest_provider_km": nearest_provider_km(db, case.patient)}
    feats = risk_model.build_features({"patient": case.patient, "program_code": case.program.code, "actionability": case.actionability, "history": hist})
    r = risk_model.predict(feats)
    case.risk_score, case.risk_band = r.score, r.band
    case.risk_explanation = {"top_factors": r.top_factors, "model_version": r.model_version}
    audit_service.record_ai(db, case.id, "RISK", {"features": feats, "reason": reason}, {"score": r.score, "band": r.band},
                            {"top_factors": r.top_factors}, r.model_version)


def open_case(db, screening, interp):
    from app.services import notification_service, ownership_service
    from app.db.models import Patient
    patient = db.get(Patient, screening.patient_id)
    c = Case(case_number=_case_number(db), patient_id=screening.patient_id, program_id=screening.program_id, screening_id=screening.id,
             origin_org_id=screening.org_id, current_org_id=screening.org_id, status="RESULT_RECORDED", actionability=interp.level,
             is_urgent=interp.is_urgent, opened_at=clock.now())
    db.add(c)
    db.flush()
    db.refresh(c)
    add_event(db, c, "CASE_OPENED", db.get(User, screening.performed_by_user_id) if screening.performed_by_user_id else None,
              {"actionability": interp.level, "rule_id": interp.rule_id, "reasons": interp.reasons}, visible=True, to_status="RESULT_RECORDED")
    if interp.level != "NORMAL":
        refresh_risk(db, c, "case_opened")
        ownership_service.auto_assign(db, c)
    c.current_step_due_at = sla_service.compute_due(c, c.program.pathway_config)
    notification_service.send_result_notice(db, c)
    if interp.is_urgent:
        alert_service.raise_urgent(db, c)
    return c


# ---------- visibility & listing ----------
def referral_org_ids(db, case_id) -> set:
    return {r for (r,) in db.execute(select(Referral.to_org_id).where(Referral.case_id == case_id))}


def assert_can_view_case(db, user: User, case: Case):
    if user.role == "ADMIN": return
    if user.role == "PATIENT":
        if user.patient_id != case.patient_id: raise Forbidden("This case belongs to another patient")
        return
    if case.owner_user_id == user.id or case.origin_org_id == user.org_id or case.current_org_id == user.org_id: return
    if user.role != "SCREENING_WORKER":
        if user.org_id in referral_org_ids(db, case.id): return
        if db.scalar(select(Consultation.id).where(Consultation.case_id == case.id, or_(Consultation.to_clinician_id == user.id, Consultation.from_clinician_id == user.id))):
            return
    raise Forbidden("You do not have access to this case")


def get_case(db, case_id: str) -> Case:
    c = db.get(Case, case_id)
    if not c: raise NotFound("CASE_NOT_FOUND", "Case not found")
    return c


def list_cases(db, viewer: User, f: dict, page=1, page_size=20, mine=False):
    q = select(Case)
    if viewer.role == "PATIENT":
        q = q.where(Case.patient_id == viewer.patient_id)
    elif viewer.role != "ADMIN":
        ref_cases = select(Referral.case_id).where(Referral.to_org_id == viewer.org_id)
        if viewer.role == "SCREENING_WORKER":
            q = q.where(Case.origin_org_id == viewer.org_id)
        else:
            q = q.where(or_(Case.origin_org_id == viewer.org_id, Case.current_org_id == viewer.org_id, Case.owner_user_id == viewer.id, Case.id.in_(ref_cases)))
    if mine: q = q.where(Case.owner_user_id == viewer.id)
    now = clock.now()
    if f.get("status"): q = q.where(Case.status.in_(str(f["status"]).split(",")))
    if f.get("program_code"): q = q.where(Case.program.has(code=f["program_code"]))
    if f.get("actionability"): q = q.where(Case.actionability.in_(str(f["actionability"]).split(",")))
    if f.get("owner_id"): q = q.where(Case.owner_user_id == f["owner_id"])
    if f.get("org_id"): q = q.where(or_(Case.origin_org_id == f["org_id"], Case.current_org_id == f["org_id"]))
    if f.get("overdue"): q = q.where(Case.status.notlike("CLOSED_%"), Case.current_step_due_at < now)
    if f.get("unassigned"): q = q.where(Case.owner_user_id.is_(None), Case.status.notlike("CLOSED_%"))
    if f.get("urgent"): q = q.where(Case.is_urgent.is_(True), Case.status.notlike("CLOSED_%"))
    if f.get("q"):
        like = f"%{f['q']}%"
        from app.db.models import Patient
        q = q.where(or_(Case.case_number.ilike(like), Case.patient.has(Patient.full_name.ilike(like))))
    sort = f.get("sort") or "due"
    rank = {"URGENT": 0, "PRIORITY": 1, "ROUTINE_FOLLOWUP": 2, "NORMAL": 3}
    rows = list(db.scalars(q))
    if sort == "opened": rows.sort(key=lambda c: c.opened_at, reverse=True)
    elif sort == "risk": rows.sort(key=lambda c: -(c.risk_score or 0))
    else: rows.sort(key=lambda c: (c.status.startswith("CLOSED_"), rank.get(c.actionability, 3), c.current_step_due_at or now.replace(year=2999)))
    total = len(rows)
    return rows[(page - 1) * page_size: page * page_size], total


# ---------- actions ----------
def add_note(db, case, user, body: str, visible_to_patient: bool = False):
    add_event(db, case, "NOTE_ADDED", user, {"body": body}, visible=visible_to_patient)
    audit_service.log(db, user, "UPDATE", "case", case.id, {"op": "note"})
    db.commit()
    return case


def escalate(db, case, user, reason: str):
    case.is_escalated = True
    add_event(db, case, "ESCALATED", user, {"reason": reason})
    role = "COORDINATOR" if user.role == "CLINICIAN" else "ADMIN"
    alert_service.raise_alert(db, "OVERDUE_STEP", "CRITICAL" if case.is_urgent else "WARNING", f"Escalated: {case.case_number}",
                              f"Escalated by {user.full_name}: {reason}", case, case.current_org_id, role, dedupe=False)
    audit_service.log(db, user, "UPDATE", "case", case.id, {"op": "escalate"})
    db.commit()
    return case


def compute_allowed_actions(db, case, viewer: User) -> list[str]:
    s, role = case.status, viewer.role
    if s in _CL:
        return []
    acts = []
    if role == "PATIENT":
        if s == "PATIENT_NOTIFIED": acts.append("ACKNOWLEDGE")
        if s in ("PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED", "CONSULTED", "REFERRAL_PENDING", "REFERRAL_ACCEPTED", "APPOINTMENT_BOOKED"):
            acts.append("REQUEST_CONSULT")
        if s in ("REFERRAL_ACCEPTED", "RECOVERY_IN_PROGRESS", "APPOINTMENT_BOOKED"): acts.append("BOOK_APPOINTMENT")
        if s != "RESULT_RECORDED": acts.append("REPORT_BARRIER")
        return acts
    if role == "SCREENING_WORKER":
        return []
    acts += ["ADD_NOTE", "ESCALATE"]
    pending_ref = db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status == "PENDING", Referral.to_org_id == viewer.org_id))
    open_consult = db.scalar(select(Consultation.id).where(Consultation.case_id == case.id, Consultation.status.in_(["REQUESTED", "SCHEDULED"])))
    planned_iv = db.scalar(select(Intervention.id).where(Intervention.case_id == case.id, Intervention.status == "PLANNED"))
    if role == "ADMIN":
        acts += ["REASSIGN_OWNER", "CLOSE_CASE"]
        return acts
    if s in ("PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED", "CONSULTATION_PENDING", "CONSULTED"): acts += ["REQUEST_CONSULT"]
    if role == "CLINICIAN":
        if s in ("PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED", "CONSULTATION_PENDING", "CONSULTED"): acts += ["ORDER_TEST"]
        if open_consult and s in ("CONSULTATION_PENDING", "PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED"): acts.append("COMPLETE_CONSULT")
        if s == "CONFIRMATORY_TEST_PENDING": acts.append("RECORD_TEST_RESULT")
        if pending_ref: acts += ["ACCEPT_REFERRAL", "REJECT_REFERRAL"]
    if s in ("PATIENT_NOTIFIED", "PATIENT_ACKNOWLEDGED", "CONSULTATION_PENDING", "CONSULTED", "CONFIRMATORY_TEST_DONE", "REFERRAL_PENDING", "RECOVERY_IN_PROGRESS"):
        acts.append("CREATE_REFERRAL")
    if s in ("REFERRAL_ACCEPTED", "RECOVERY_IN_PROGRESS", "CONSULTED"): acts.append("BOOK_APPOINTMENT")
    if s == "APPOINTMENT_BOOKED": acts += ["MARK_ATTENDED", "MARK_MISSED"]
    if s in ("APPOINTMENT_MISSED", "RECOVERY_IN_PROGRESS", "PATIENT_NOTIFIED"): acts.append("REPORT_BARRIER")
    if planned_iv: acts.append("EXECUTE_INTERVENTION")
    acts.append("REASSIGN_OWNER")
    if s != "RESULT_RECORDED":
        acts.append("PROPOSE_CLOSURE")
        if role == "CLINICIAN": acts.append("CLOSE_CASE")
    return list(dict.fromkeys(acts))
