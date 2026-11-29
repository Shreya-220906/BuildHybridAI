from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from app.core.deps import get_current_user, get_db, require_roles, staff_user
from app.core.errors import Forbidden
from app.db.models import Case
from app.services import (appointment_service as appt, barrier_service, case_service, consult_service, intervention_service, referral_service, serializers, test_service)

r = APIRouter()
CC = ("CLINICIAN", "COORDINATOR")


def _case(db, u, cid):
    c = case_service.get_case(db, cid); case_service.assert_can_view_case(db, u, c); return c


def _detail(db, c, u): return serializers.case_detail(db, c, u)


# ---- consultations ----
class ConsultIn(BaseModel):
    consult_type: str = "PATIENT_CLINICIAN"; mode: str = "TELE"; preferred_time: datetime | None = None; to_clinician_id: str | None = None; reason: str = ""; question_for_specialist: str | None = None
class Msg(BaseModel): body: str
class Sched(BaseModel): scheduled_at: datetime; mode: str = "TELE"; meeting_link: str | None = None
class Complete(BaseModel): summary: str; advice: str; outcome: str


@r.post("/cases/{cid}/consultations")
def req_consult(cid: str, b: ConsultIn, u=Depends(get_current_user), db=Depends(get_db)):
    c = _case(db, u, cid); x = consult_service.request_consult(db, c, u, b.model_dump())
    return serializers.consultation_out(db, x, serializers.Names(db))


@r.get("/consultations/inbox")
def c_inbox(status: str | None = None, u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    n = serializers.Names(db); return [serializers.consultation_out(db, x, n) | {"case": serializers.case_summary(db, db.get(Case, x.case_id), u)} for x in consult_service.inbox(db, u, status)]


@r.get("/consultations/{xid}")
def get_consult(xid: str, u=Depends(get_current_user), db=Depends(get_db)):
    x = consult_service.get_consult(db, xid); consult_service.assert_participant(db, x, u); return serializers.consultation_out(db, x, serializers.Names(db))


@r.post("/consultations/{xid}/messages")
def post_msg(xid: str, b: Msg, u=Depends(get_current_user), db=Depends(get_db)):
    x = consult_service.post_message(db, consult_service.get_consult(db, xid), u, b.body); return serializers.consultation_out(db, x, serializers.Names(db))


@r.post("/consultations/{xid}/schedule")
def sched(xid: str, b: Sched, u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    x = consult_service.get_consult(db, xid); consult_service.assert_participant(db, x, u)
    return serializers.consultation_out(db, consult_service.schedule(db, x, u, b.scheduled_at, b.mode, b.meeting_link), serializers.Names(db))


@r.post("/consultations/{xid}/complete")
def complete(xid: str, b: Complete, u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    c = consult_service.complete(db, consult_service.get_consult(db, xid), u, b.summary, b.advice, b.outcome); return _detail(db, c, u)


# ---- tests ----
class OrderT(BaseModel): test_name: str | None = None; due_by: datetime | None = None; org_id: str | None = None
class ResultT(BaseModel): performed_at: datetime | None = None; result_values: dict = {}; result_interpretation: str


@r.post("/cases/{cid}/tests")
def order(cid: str, b: OrderT, u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    c = _case(db, u, cid); test_service.order(db, c, u, b.test_name, b.due_by, b.org_id); return _detail(db, c, u)


@r.post("/tests/{tid}/result")
def result(tid: str, b: ResultT, u=Depends(require_roles("CLINICIAN", "SCREENING_WORKER")), db=Depends(get_db)):
    c = test_service.record_result(db, test_service.get_test(db, tid), u, b.result_values, b.result_interpretation, b.performed_at); return _detail(db, c, u)


# ---- referrals ----
class RefIn(BaseModel): to_org_id: str; to_clinician_id: str | None = None; specialty_required: str; urgency: str = "ROUTINE"; reason: str = ""; clinical_summary: str = ""; matched_by_ai: bool = False
class Acc(BaseModel): clinician_id: str | None = None; note: str | None = None
class Rej(BaseModel): reason_code: str; reason_text: str | None = None
class Rem(BaseModel): exclude_org_ids: list[str] | None = None


@r.get("/cases/{cid}/provider-options")
def options(cid: str, specialty: str | None = None, max_distance_km: float | None = None, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    return referral_service.get_provider_options(db, _case(db, u, cid), specialty, max_distance_km)


@r.post("/cases/{cid}/referrals")
def create_ref(cid: str, b: RefIn, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    c = _case(db, u, cid); referral_service.create_referral(db, c, u, b.model_dump()); return _detail(db, c, u)


@r.get("/referrals/inbox")
def r_inbox(status: str | None = "PENDING", u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    n = serializers.Names(db)
    return [serializers.referral_out(x, n) | {"case": serializers.case_summary(db, db.get(Case, x.case_id), u)} for x in referral_service.inbox(db, u, status)]


@r.post("/referrals/{rid}/accept")
def accept(rid: str, b: Acc, u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    c = referral_service.accept(db, referral_service.get_referral(db, rid), u, b.clinician_id, b.note); return _detail(db, c, u)


@r.post("/referrals/{rid}/reject")
def reject(rid: str, b: Rej, u=Depends(require_roles("CLINICIAN")), db=Depends(get_db)):
    c = referral_service.reject(db, referral_service.get_referral(db, rid), u, b.reason_code, b.reason_text); return _detail(db, c, u)


@r.post("/referrals/{rid}/rematch")
def rematch(rid: str, b: Rem, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    return referral_service.rematch(db, referral_service.get_referral(db, rid), u, b.exclude_org_ids)


# ---- appointments ----
class Book(BaseModel): slot_id: str; appointment_type: str | None = None; referral_id: str | None = None
class Resched(BaseModel): new_slot_id: str
class Att(BaseModel): note: str | None = None; treatment_started: bool = False
class Miss(BaseModel): note: str | None = None
class Canc(BaseModel): reason: str = ""


@r.get("/cases/{cid}/slots")
def slots(cid: str, org_id: str | None = None, evening_only: bool = False, tele_only: bool = False, days: int = 14, u=Depends(get_current_user), db=Depends(get_db)):
    c = _case(db, u, cid); n = serializers.Names(db)
    return [serializers.slot_out(s, n) for s in appt.list_slots(db, c, org_id, evening_only, tele_only, days)]


@r.post("/cases/{cid}/appointments")
def book(cid: str, b: Book, u=Depends(get_current_user), db=Depends(get_db)):
    c = _case(db, u, cid); appt.book(db, c, b.slot_id, u, b.appointment_type, b.referral_id); return _detail(db, c, u)


@r.post("/appointments/{aid}/reschedule")
def resched(aid: str, b: Resched, u=Depends(get_current_user), db=Depends(get_db)):
    a = appt._get_appt(db, aid); c = appt.reschedule(db, a, b.new_slot_id, u); return _detail(db, c, u)


@r.post("/appointments/{aid}/attended")
def attended(aid: str, b: Att, u=Depends(require_roles("CLINICIAN", "COORDINATOR", "SCREENING_WORKER")), db=Depends(get_db)):
    c = appt.mark_attended(db, appt._get_appt(db, aid), u, b.note, b.treatment_started); return _detail(db, c, u)


@r.post("/appointments/{aid}/missed")
def missed(aid: str, b: Miss, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    c = appt.mark_missed(db, appt._get_appt(db, aid), u, b.note); return _detail(db, c, u)


@r.post("/appointments/{aid}/cancel")
def cancel(aid: str, b: Canc, u=Depends(get_current_user), db=Depends(get_db)):
    c = appt.cancel(db, appt._get_appt(db, aid), b.reason, u); return _detail(db, c, u)


# ---- barriers & interventions ----
class BarrierIn(BaseModel): appointment_id: str | None = None; category: str; free_text: str | None = None; severity: int = 2
class Infer(BaseModel): free_text: str; language: str = "en"
class IvIn(BaseModel): type: str; channel: str; barrier_report_id: str | None = None; accepted_recommendation: bool = False; note: str | None = None
class Note(BaseModel): note: str | None = None
class Outcome(BaseModel): success: bool; note: str | None = None


@r.post("/cases/{cid}/barriers")
def report(cid: str, b: BarrierIn, u=Depends(get_current_user), db=Depends(get_db)):
    c = _case(db, u, cid)
    br, rec = barrier_service.report_barrier(db, c, u, b.category, b.free_text, b.severity, b.appointment_id)
    return {"barrier": serializers.barrier_out(br), "recommendation": rec if u.role != "PATIENT" else None, "case": _detail(db, c, u)}


@r.post("/cases/{cid}/barriers/infer")
def infer(cid: str, b: Infer, u=Depends(staff_user), db=Depends(get_db)):
    _case(db, u, cid); i = barrier_service.infer_from_text(b.free_text, b.language)
    return {"category": i.category, "confidence": i.confidence, "matched_keywords": i.matched_keywords}


@r.get("/cases/{cid}/interventions")
def ivs(cid: str, u=Depends(staff_user), db=Depends(get_db)):
    from app.db.models import Intervention
    c = _case(db, u, cid); return [serializers.intervention_out(i) for i in db.scalars(select(Intervention).where(Intervention.case_id == c.id).order_by(Intervention.planned_at))]


@r.post("/cases/{cid}/interventions")
def create_iv(cid: str, b: IvIn, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    c = _case(db, u, cid); intervention_service.create(db, c, u, b.model_dump()); return _detail(db, c, u)


@r.post("/interventions/{iid}/execute")
def execute(iid: str, b: Note, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    return serializers.intervention_out(intervention_service.execute(db, intervention_service.get_iv(db, iid), u, b.note))


@r.post("/interventions/{iid}/outcome")
def outcome(iid: str, b: Outcome, u=Depends(require_roles(*CC)), db=Depends(get_db)):
    return serializers.intervention_out(intervention_service.record_outcome(db, intervention_service.get_iv(db, iid), u, b.success, b.note))
