from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from app.core import clock
from app.core.config import get_settings
from app.core.deps import get_current_user, get_db, require_roles, staff_user
from app.core.errors import AppError, Forbidden, NotFound
from app.db.models import Alert, Case
from app.services import alert_service, analytics_service as an, notification_service, serializers, sim_service

r = APIRouter()


@r.get("/alerts")
def alerts(status: str | None = None, severity: str | None = None, alert_type: str | None = None, mine: bool = False, page: int = 1, page_size: int = 20, u=Depends(staff_user), db=Depends(get_db)):
    rows, total = alert_service.list_alerts(db, u, status, severity, alert_type, mine, page, page_size)
    cn = {c.id: c.case_number for c in db.scalars(select(Case).where(Case.id.in_([a.case_id for a in rows if a.case_id])))} if rows else {}
    return {"items": [serializers.alert_out(a, cn.get(a.case_id)) for a in rows], "total": total, "page": page, "page_size": page_size}


def _alert(db, aid):
    a = db.get(Alert, aid)
    if not a: raise NotFound("ALERT_NOT_FOUND", "Alert not found")
    return a


class Res(BaseModel): note: str | None = None


@r.post("/alerts/{aid}/acknowledge")
def ack(aid: str, u=Depends(staff_user), db=Depends(get_db)): return serializers.alert_out(alert_service.acknowledge(db, _alert(db, aid), u))


@r.post("/alerts/{aid}/resolve")
def resolve(aid: str, b: Res | None = None, u=Depends(staff_user), db=Depends(get_db)): return serializers.alert_out(alert_service.resolve(db, _alert(db, aid), u, b.note if b else None))


def _f(program_code=None, org_id=None, from_: datetime | None = None, to: datetime | None = None): return {"program_code": program_code, "org_id": org_id, "from": from_, "to": to}


A = require_roles("ADMIN", "COORDINATOR")
for path, fn in (("summary", an.summary), ("funnel", an.funnel), ("delays", an.delays), ("dropoff-reasons", an.dropoff_reasons), ("bottlenecks", an.bottlenecks),
                 ("interventions", an.interventions), ("fairness", an.fairness), ("evaluation", an.evaluation_)):
    def mk(fn):
        def h(program_code: str | None = None, org_id: str | None = None, from_: datetime | None = None, to: datetime | None = None, u=Depends(A), db=Depends(get_db)):
            return fn(db, _f(program_code, org_id, from_, to))
        return h
    r.add_api_route(f"/analytics/{path}", mk(fn), methods=["GET"], name=f"analytics_{path}")


def _demo():
    if not get_settings().DEMO_MODE: raise NotFound("NOT_FOUND", "Demo mode is off")


class Adv(BaseModel): hours: float
class Persona(BaseModel): persona: str
class Reply(BaseModel): case_id: str; text: str; language: str = "en"
class Scen(BaseModel): name: str


@r.get("/sim/state")
def state(): _demo(); return {"sim_now": clock.iso(clock.now()), "demo_mode": True}


@r.post("/sim/advance")
def advance(b: Adv, u=Depends(require_roles("ADMIN")), db=Depends(get_db)): _demo(); return sim_service.advance(db, b.hours)


@r.post("/sim/reset")
def reset(u=Depends(require_roles("ADMIN"))):
    _demo()
    from app.db.seed import seed
    seed.reset_demo()
    return {"status": "reset", "sim_now": clock.iso(clock.now())}


@r.post("/sim/persona-login")
def persona(b: Persona, db=Depends(get_db)): _demo(); return sim_service.persona_login(db, b.persona)


@r.post("/sim/patient-reply")
def reply(b: Reply, u=Depends(staff_user), db=Depends(get_db)): _demo(); return sim_service.patient_reply(db, b.case_id, b.text, b.language)


@r.post("/sim/scenario")
def scenario(b: Scen, u=Depends(staff_user), db=Depends(get_db)): _demo(); return sim_service.scenario(db, b.name)


@r.get("/sim/outbox")
def outbox(patient_id: str | None = None, u=Depends(get_current_user), db=Depends(get_db)):
    _demo()
    if u.role == "PATIENT":
        if patient_id and u.patient_id != patient_id: raise Forbidden()
        patient_id = u.patient_id
    if patient_id is None:   # staff/admin without a filter: most recent simulated messages across patients
        from sqlalchemy import select
        from app.db.models import Notification
        rows = db.scalars(select(Notification).where(Notification.status.in_(["SENT", "DELIVERED", "READ", "ACKNOWLEDGED"])).order_by(Notification.sent_at.desc()).limit(50))
        return [serializers.notification_out(n) for n in rows]
    return [serializers.notification_out(n) for n in notification_service.render_phone_outbox(db, patient_id)]
