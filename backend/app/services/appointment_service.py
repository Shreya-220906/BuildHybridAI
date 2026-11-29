from datetime import timedelta
from sqlalchemy import select, update
from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.core.geo import distance_km
from app.db.models import Appointment, Organization, ProviderSlot, Referral, User
from app.services import alert_service, audit_service, case_service, notification_service, referral_service


def is_evening(dt) -> bool:
    ist = clock.to_ist(dt)
    m = ist.hour * 60 + ist.minute
    return 17 * 60 + 30 <= m < 20 * 60


def case_service_name(db, case) -> str:
    r = db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status.in_(["ACCEPTED", "COMPLETED"])).order_by(Referral.created_at.desc()))
    return r.specialty_required if r else referral_service.program_specialty(case)


def offer_slots(db, case, org_id, service, days=14):
    n = db.query(ProviderSlot).filter(ProviderSlot.org_id == org_id, ProviderSlot.service == service, ProviderSlot.is_booked.is_(False),
                                      ProviderSlot.slot_start > clock.now(), ProviderSlot.slot_start < clock.now() + timedelta(days=days)).count()
    case_service.add_event(db, case, "APPOINTMENT_OFFERED", None, {"org_id": org_id, "service": service, "slots": n, "detail": f"{n} slots available"}, visible=True)


def list_slots(db, case, org_id=None, evening_only=False, tele_only=False, days=14):
    service = case_service_name(db, case)
    q = select(ProviderSlot).where(ProviderSlot.service == service, ProviderSlot.is_booked.is_(False), ProviderSlot.slot_start > clock.now(),
                                   ProviderSlot.slot_start < clock.now() + timedelta(days=days))
    if org_id:
        q = q.where(ProviderSlot.org_id == org_id)
    elif case.status == "REFERRAL_ACCEPTED":
        r = db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status == "ACCEPTED").order_by(Referral.created_at.desc()))
        if r: q = q.where(ProviderSlot.org_id == r.to_org_id)
    if tele_only: q = q.where(ProviderSlot.mode == "TELE")
    slots = list(db.scalars(q.order_by(ProviderSlot.slot_start)))
    if evening_only: slots = [s for s in slots if is_evening(s.slot_start)]
    return slots[:80]


def _get_appt(db, aid) -> Appointment:
    a = db.get(Appointment, aid)
    if not a: raise NotFound("APPOINTMENT_NOT_FOUND", "Appointment not found")
    return a


def _can_act_on_case(db, user, case):
    if user.role == "PATIENT":
        if user.patient_id != case.patient_id: raise Forbidden()
    else:
        case_service.assert_can_view_case(db, user, case)


def _take_slot(db, slot_id):
    s = db.get(ProviderSlot, slot_id)
    if not s: raise NotFound("SLOT_NOT_FOUND", "Slot not found")
    if s.slot_start <= clock.now(): raise AppError("VALIDATION_ERROR", "Slot is in the past", 400)
    res = db.execute(update(ProviderSlot).where(ProviderSlot.id == slot_id, ProviderSlot.is_booked.is_(False)).values(is_booked=True))
    if res.rowcount == 0: raise AppError("SLOT_TAKEN", "That slot was just taken. Please pick another.", 409)
    db.refresh(s)
    return s


def _create_appt(db, case, slot, user, appt_type, referral_id, reschedule_of=None):
    org = db.get(Organization, slot.org_id)
    p = case.patient
    plat, plng = (p.lat, p.lng) if p.lat is not None else (org.lat, org.lng)
    a = Appointment(case_id=case.id, patient_id=p.id, referral_id=referral_id, org_id=slot.org_id, clinician_id=slot.clinician_id, appointment_type=appt_type,
                    status="BOOKED", slot_id=slot.id, slot_start=slot.slot_start, slot_end=slot.slot_end, offered_at=clock.now(), booked_at=clock.now(),
                    reschedule_of_id=reschedule_of, mode=slot.mode, travel_distance_km=0 if slot.mode == "TELE" else distance_km(plat, plng, org.lat, org.lng),
                    est_cost_inr=referral_service.COST_INR[org.cost_tier])
    db.add(a); db.flush()
    slot.appointment_id = a.id
    return a, org


def _notify_booking(db, case, a, org):
    when = clock.to_ist(a.slot_start).strftime("%d %b, %I:%M %p")
    ctx = {"org": org.name, "when": when, "contact": org.phone or ""}
    notification_service.send(db, case, "APPOINTMENT_CONFIRM", template_key="appointment_confirm", ctx_extra=ctx)
    for hrs in (24, 2):
        t = a.slot_start - timedelta(hours=hrs)
        if t > clock.now():
            notification_service.schedule_reminder(db, case, "REMINDER", t, "appointment_reminder", ctx)


def book(db, case, slot_id: str, user: User, appointment_type: str | None = None, referral_id: str | None = None):
    from app.services import intervention_service
    _can_act_on_case(db, user, case)
    if "APPOINTMENT_BOOKED" not in case_service.ALLOWED_TRANSITIONS.get(case.status, set()):
        raise AppError("INVALID_TRANSITION", f"Cannot book an appointment while case is {case.status}", 409)
    was_recovery = case.status == "RECOVERY_IN_PROGRESS"
    slot = _take_slot(db, slot_id)
    if referral_id is None:
        r = db.scalar(select(Referral).where(Referral.case_id == case.id, Referral.status == "ACCEPTED").order_by(Referral.created_at.desc()))
        referral_id = r.id if r else None
    a, org = _create_appt(db, case, slot, user, appointment_type or "SPECIALIST_CONSULT", referral_id)
    case_service.transition(db, case, "APPOINTMENT_BOOKED", user, "APPOINTMENT_BOOKED",
                            {"appointment_id": a.id, "org": org.name, "slot_start": clock.iso(a.slot_start), "detail": f"{org.name}, {clock.to_ist(a.slot_start).strftime('%d %b %I:%M %p')}"}, True)
    case.current_step_due_at = a.slot_end + timedelta(hours=2)
    _notify_booking(db, case, a, org)
    if was_recovery: intervention_service.on_rebook(db, case, a, slot)
    audit_service.log(db, user, "CREATE", "appointment", a.id)
    db.commit()
    return case


def reschedule(db, appt: Appointment, new_slot_id: str, user: User):
    case = case_service.get_case(db, appt.case_id)
    _can_act_on_case(db, user, case)
    if appt.status != "BOOKED": raise AppError("INVALID_TRANSITION", f"Appointment is {appt.status}", 409)
    slot = _take_slot(db, new_slot_id)
    old = db.get(ProviderSlot, appt.slot_id)
    if old: old.is_booked, old.appointment_id = False, None
    appt.status = "RESCHEDULED"
    a, org = _create_appt(db, case, slot, user, appt.appointment_type, appt.referral_id, appt.id)
    case_service.transition(db, case, "APPOINTMENT_BOOKED", user, "APPOINTMENT_BOOKED", {"appointment_id": a.id, "rescheduled_from": appt.id, "detail": "Rescheduled"}, True)
    case.current_step_due_at = a.slot_end + timedelta(hours=2)
    _notify_booking(db, case, a, org)
    db.commit()
    return case


def cancel(db, appt: Appointment, reason: str, user: User):
    case = case_service.get_case(db, appt.case_id)
    _can_act_on_case(db, user, case)
    if appt.status != "BOOKED": raise AppError("INVALID_TRANSITION", f"Appointment is {appt.status}", 409)
    appt.status = "CANCELLED"
    s = db.get(ProviderSlot, appt.slot_id)
    if s: s.is_booked, s.appointment_id = False, None
    if case.status == "APPOINTMENT_BOOKED":
        case_service.transition(db, case, "REFERRAL_ACCEPTED", user, "NOTE_ADDED", {"body": f"Appointment cancelled: {reason}", "detail": reason}, True)
    db.commit()
    return case


def mark_attended(db, appt: Appointment, user, note=None, treatment_started=False):
    from app.services import closure_service
    case = case_service.get_case(db, appt.case_id)
    if user is not None:
        if user.role not in ("CLINICIAN", "COORDINATOR", "SCREENING_WORKER"): raise Forbidden()
        case_service.assert_can_view_case(db, user, case)
    if appt.status != "BOOKED": raise AppError("INVALID_TRANSITION", f"Appointment is {appt.status}", 409)
    appt.status, appt.attended_at = "ATTENDED", clock.now()
    if appt.referral_id:
        r = db.get(Referral, appt.referral_id)
        if r: r.status = "COMPLETED"
    case_service.transition(db, case, "APPOINTMENT_ATTENDED", user, "APPOINTMENT_ATTENDED", {"appointment_id": appt.id, "note": note, "detail": note or "Attended"}, True)
    if treatment_started:
        case_service.transition(db, case, "TREATMENT_OR_SURVEILLANCE_STARTED", user, "TREATMENT_STARTED", {"kind": "TREATMENT", "detail": "Treatment started"}, True)
        ev = sorted(closure_service.collect_evidence(db, case))
        case_service.add_event(db, case, "CLOSURE_PROPOSED", None, {"closure_type": "CLOSED_COMPLETED", "evidence": ev, "detail": "Evidence on file – closure can be authorised"})
    if user is not None: audit_service.log(db, user, "UPDATE", "appointment", appt.id, {"op": "attended"})
    db.commit()
    return case


def mark_missed(db, appt: Appointment, user, note=None):
    from app.services import barrier_service, intervention_service
    case = case_service.get_case(db, appt.case_id)
    if user is not None:
        if user.role not in ("CLINICIAN", "COORDINATOR"): raise Forbidden()
        case_service.assert_can_view_case(db, user, case)
    if appt.status != "BOOKED": raise AppError("INVALID_TRANSITION", f"Appointment is {appt.status}", 409)
    appt.status, appt.missed_marked_at = "MISSED", clock.now()
    case_service.transition(db, case, "APPOINTMENT_MISSED", user, "APPOINTMENT_MISSED", {"appointment_id": appt.id, "note": note, "detail": note or "Patient did not attend"}, True)
    case_service.refresh_risk(db, case, "appointment_missed")
    barrier_service.prompt_for_barrier(db, case)
    intervention_service.plan_for_case(db, case)
    case_service.transition(db, case, "RECOVERY_IN_PROGRESS", None, "INTERVENTION_PLANNED", {"detail": "Recovery planning started"}, False)
    db.commit()
    return case


def auto_missed(db) -> int:
    n = 0
    for a in list(db.scalars(select(Appointment).where(Appointment.status == "BOOKED", Appointment.slot_end < clock.now() - timedelta(hours=2)))):
        from app.db.models import Case
        case = db.get(Case, a.case_id)
        if case.patient_id and db.scalar(select(User.id).where(User.patient_id == case.patient_id)):   # scripted demo personas
            scripted_attend = is_evening(a.slot_start) or a.mode == "TELE"
        else:
            scripted_attend = False
        if scripted_attend: mark_attended(db, a, None, "Attended (simulated)", treatment_started=True)
        else: mark_missed(db, a, None, "Auto-marked: no attendance recorded")
        n += 1
    return n
