from datetime import date
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from app.core import clock
from app.core.config import get_settings
from app.core.deps import get_current_user, get_db, require_roles
from app.core.enums import all_enums
from app.db.models import Organization, User
from app.services import account_service, auth_service, program_service

r = APIRouter()


class Login(BaseModel):
    email: str
    password: str


@r.get("/health")
def health():
    return {"status": "ok", "demo_mode": get_settings().DEMO_MODE, "sim_now": clock.iso(clock.now()) if clock.is_simulated() else None}


@r.get("/version")
def version(): return {"version": "1.0.0", "contract": "v1.0"}


@r.post("/auth/login")
def login(b: Login, db=Depends(get_db)): return auth_service.authenticate(db, b.email, b.password)


class Register(BaseModel):
    full_name: str; email: str; password: str; phone: str; sex: str; date_of_birth: date
    village_or_area: str = ""; district: str = ""; preferred_language: str = "en"; preferred_channel: str = "SMS"; has_smartphone: bool = False
    consent_notifications: bool = True; consent_share_across_providers: bool = False; consent_analytics: bool = False


class StaffCreate(BaseModel):
    full_name: str; email: str; password: str; role: str; org_id: str | None = None; specialty: str | None = None; phone: str | None = None; language: str = "en"


@r.post("/auth/register", status_code=201)
def register(b: Register, db=Depends(get_db)): return account_service.register_patient(db, b.model_dump())


@r.post("/users", status_code=201)
def create_user(b: StaffCreate, u=Depends(require_roles("ADMIN")), db=Depends(get_db)): return account_service.create_staff(db, u, b.model_dump())


@r.get("/auth/me")
def me(u=Depends(get_current_user)): return auth_service.to_user_me(u)


@r.get("/programs")
def programs(u=Depends(get_current_user), db=Depends(get_db)):
    return [{"code": p.code, "name": p.name, "is_active": p.is_active} for p in program_service.list_programs(db)]


@r.get("/programs/{code}")
def program(code: str, u=Depends(get_current_user), db=Depends(get_db)): return program_service.public_view(program_service.get_config(db, code))


@r.get("/organizations")
def orgs(org_type: str | None = None, service: str | None = None, u=Depends(get_current_user), db=Depends(get_db)):
    out = []
    for o in db.scalars(select(Organization)):
        if org_type and o.org_type != org_type: continue
        if service and service not in (o.services or []): continue
        out.append({"id": o.id, "name": o.name, "org_type": o.org_type, "district": o.district, "city": o.city, "lat": o.lat, "lng": o.lng, "services": o.services,
                    "languages_supported": o.languages_supported, "cost_tier": o.cost_tier})
    return out


@r.get("/users")
def users(role: str | None = None, org_id: str | None = None, u=Depends(require_roles("COORDINATOR", "ADMIN", "CLINICIAN")), db=Depends(get_db)):
    q = select(User).where(User.is_active, User.role != "PATIENT")
    if role: q = q.where(User.role == role)
    if org_id: q = q.where(User.org_id == org_id)
    return [{"id": x.id, "full_name": x.full_name, "role": x.role, "org_name": x.org.name if x.org else None, "specialty": x.specialty} for x in db.scalars(q)]


@r.get("/enums")
def enums(u=Depends(get_current_user)): return all_enums()
