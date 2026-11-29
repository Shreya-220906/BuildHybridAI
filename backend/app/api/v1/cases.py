from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.core.deps import get_current_user, get_db, require_roles, staff_user
from app.core.errors import Forbidden
from app.services import (ack_service, alert_service, audit_service, case_service, closure_service, notification_service, ownership_service, serializers)
from app.ai import explainer

r = APIRouter()


class Assign(BaseModel): owner_user_id: str; reason: str | None = None
class Note(BaseModel): body: str; visible_to_patient: bool = False
class Esc(BaseModel): reason: str
class Closure(BaseModel): closure_type: str; evidence: list[str] = []; note: str = ""
class Send(BaseModel): purpose: str = "REMINDER"; channel: str | None = None; language: str | None = None; custom_text: str | None = None
class Ack(BaseModel): understood: bool; comprehension_answer: str | None = None


def _filters(status=None, program_code=None, actionability=None, owner_id=None, org_id=None, overdue=None, unassigned=None, urgent=None, q=None, sort=None):
    return dict(status=status, program_code=program_code, actionability=actionability, owner_id=owner_id, org_id=org_id, overdue=overdue, unassigned=unassigned, urgent=urgent, q=q, sort=sort)


def _page(db, u, f, page, size, mine=False):
    rows, total = case_service.list_cases(db, u, f, page, size, mine)
    return {"items": [serializers.case_summary(db, c, u) for c in rows], "total": total, "page": page, "page_size": size}


@r.get("/cases")
def cases(status: str | None = None, program_code: str | None = None, actionability: str | None = None, owner_id: str | None = None, org_id: str | None = None, overdue: bool | None = None,
          unassigned: bool | None = None, urgent: bool | None = None, q: str | None = None, sort: str | None = None, page: int = 1, page_size: int = 20, u=Depends(staff_user), db=Depends(get_db)):
    return _page(db, u, _filters(status, program_code, actionability, owner_id, org_id, overdue, unassigned, urgent, q, sort), page, page_size)


@r.get("/cases/mine")
def mine(status: str | None = None, program_code: str | None = None, actionability: str | None = None, overdue: bool | None = None, urgent: bool | None = None, q: str | None = None,
         sort: str | None = None, page: int = 1, page_size: int = 20, u=Depends(staff_user), db=Depends(get_db)):
    return _page(db, u, _filters(status, program_code, actionability, None, None, overdue, None, urgent, q, sort), page, page_size, mine=True)


@r.get("/cases/my-patient-cases")
def my_cases(u=Depends(require_roles("PATIENT")), db=Depends(get_db)):
    rows, _ = case_service.list_cases(db, u, {}, 1, 100)
    return [serializers.case_summary(db, c, u) for c in rows]


@r.get("/cases/{cid}")
def get(cid: str, u=Depends(get_current_user), db=Depends(get_db)):
    c = case_service.get_case(db, cid); case_service.assert_can_view_case(db, u, c)
    audit_service.log(db, u, "VIEW", "case", cid); db.commit()
    return serializers.case_detail(db, c, u)


def _case(db, u, cid, roles=None):
    c = case_service.get_case(db, cid)
    if roles and u.role not in roles: raise Forbidden()
    case_service.assert_can_view_case(db, u, c)
    return c


@r.post("/cases/{cid}/assign")
def assign(cid: str, b: Assign, u=Depends(require_roles("COORDINATOR", "ADMIN", "CLINICIAN")), db=Depends(get_db)):
    c = _case(db, u, cid); ownership_service.reassign(db, c, b.owner_user_id, u, b.reason); return serializers.case_detail(db, c, u)


@r.post("/cases/{cid}/notes")
def note(cid: str, b: Note, u=Depends(staff_user), db=Depends(get_db)):
    c = _case(db, u, cid); case_service.add_note(db, c, u, b.body, b.visible_to_patient); return serializers.case_detail(db, c, u)


@r.post("/cases/{cid}/escalate")
def escalate(cid: str, b: Esc, u=Depends(staff_user), db=Depends(get_db)):
    c = _case(db, u, cid); case_service.escalate(db, c, u, b.reason); return serializers.case_detail(db, c, u)


@r.post("/cases/{cid}/propose-closure")
def propose(cid: str, b: Closure, u=Depends(require_roles("COORDINATOR", "CLINICIAN")), db=Depends(get_db)):
    c = _case(db, u, cid); closure_service.propose(db, c, u, b.closure_type, b.evidence, b.note); return serializers.case_detail(db, c, u)


@r.post("/cases/{cid}/close")
def close(cid: str, b: Closure, u=Depends(require_roles("CLINICIAN", "ADMIN")), db=Depends(get_db)):
    c = _case(db, u, cid); closure_service.close(db, c, u, b.closure_type, b.evidence, b.note); return serializers.case_detail(db, c, u)


@r.get("/cases/{cid}/closure-check")
def closure_check(cid: str, closure_type: str | None = None, u=Depends(staff_user), db=Depends(get_db)):
    c = _case(db, u, cid)
    ct = closure_type or closure_service.suggested_type(db, c)
    res = closure_service.can_close(db, c, ct, [], u)
    return {k: res[k] for k in ("can_close", "satisfied", "missing", "suggested_closure_type")} | {"requirement": res["requirement"]}


@r.get("/cases/{cid}/notifications")
def notifs(cid: str, u=Depends(get_current_user), db=Depends(get_db)):
    c = _case(db, u, cid)
    from sqlalchemy import select
    from app.db.models import Notification
    return [serializers.notification_out(n) for n in db.scalars(select(Notification).where(Notification.case_id == c.id, Notification.status != "QUEUED").order_by(Notification.sent_at))]


@r.post("/cases/{cid}/notifications/send")
def send(cid: str, b: Send, u=Depends(require_roles("CLINICIAN", "COORDINATOR")), db=Depends(get_db)):
    c = _case(db, u, cid); return serializers.notification_out(notification_service.manual_send(db, c, u, b.model_dump()))


@r.post("/notifications/{nid}/acknowledge")
def ack(nid: str, b: Ack, u=Depends(require_roles("PATIENT")), db=Depends(get_db)):
    c = ack_service.acknowledge(db, nid, u, b.understood, b.comprehension_answer); return serializers.case_detail(db, c, u)


@r.get("/cases/{cid}/explain")
def explain(cid: str, language: str = "en", u=Depends(get_current_user), db=Depends(get_db)):
    c = _case(db, u, cid)
    ctx = notification_service.build_ctx(db, c)
    return explainer.explain_case(ctx, language)
