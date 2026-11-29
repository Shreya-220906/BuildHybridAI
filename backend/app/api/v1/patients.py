import json
from datetime import date, datetime
from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel
from app.core.deps import get_current_user, get_db, require_roles, staff_user
from app.core.errors import AppError, Forbidden
from app.services import journey_service, patient_service, screening_service, serializers

r = APIRouter()


class PatientCreate(BaseModel):
    full_name: str; sex: str; date_of_birth: date; phone: str; village_or_area: str = ""; district: str = ""
    lat: float | None = None; lng: float | None = None; preferred_language: str; preferred_channel: str; has_smartphone: bool
    has_caregiver: bool | None = None; caregiver_name: str | None = None; caregiver_phone: str | None = None; occupation_type: str = "OTHER"
    literacy_level: str | None = None; consent_notifications: bool = True; consent_share_across_providers: bool = False; consent_analytics: bool = False


class Prefs(BaseModel):
    preferred_language: str | None = None; preferred_channel: str | None = None; alt_channels: list[str] | None = None
    consent_notifications: bool | None = None; consent_share_across_providers: bool | None = None; consent_analytics: bool | None = None


class ScreeningIn(BaseModel):
    patient_id: str; program_code: str; performed_at: datetime | None = None; raw_values: dict; notes: str | None = None


@r.post("/patients")
def create(b: PatientCreate, u=Depends(require_roles("SCREENING_WORKER", "CLINICIAN", "COORDINATOR")), db=Depends(get_db)):
    return serializers.patient_detail(patient_service.create(db, u, b.model_dump()))


@r.get("/patients")
def search(q: str | None = None, page: int = 1, page_size: int = 20, u=Depends(staff_user), db=Depends(get_db)):
    rows, total = patient_service.search(db, q, page, page_size)
    return {"items": [serializers.patient_summary(p) for p in rows], "total": total, "page": page, "page_size": page_size}


@r.get("/patients/{pid}")
def get(pid: str, u=Depends(get_current_user), db=Depends(get_db)):
    p = patient_service.get(db, pid); patient_service.assert_access(u, p)
    from app.services import audit_service
    audit_service.log(db, u, "VIEW", "patient", pid); db.commit()
    return serializers.patient_detail(p)


@r.patch("/patients/{pid}/preferences")
def prefs(pid: str, b: Prefs, u=Depends(get_current_user), db=Depends(get_db)):
    return serializers.patient_detail(patient_service.update_preferences(db, u, patient_service.get(db, pid), b.model_dump(exclude_none=True)))


@r.get("/patients/{pid}/journey")
def journey(pid: str, u=Depends(get_current_user), db=Depends(get_db)):
    p = patient_service.get(db, pid); patient_service.assert_access(u, p)
    return journey_service.build_journey(db, pid, u)


@r.post("/screenings")
def create_screening(b: ScreeningIn, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), u=Depends(require_roles("SCREENING_WORKER", "CLINICIAN")), db=Depends(get_db)):
    return screening_service.create_screening(db, u, b.model_dump(), idempotency_key)


@r.get("/screenings/preview")
def preview(program_code: str, raw_values: str = Query("{}"), u=Depends(staff_user), db=Depends(get_db)):
    try: rv = json.loads(raw_values)
    except ValueError: raise AppError("VALIDATION_ERROR", "raw_values must be urlencoded JSON", 400)
    return screening_service.preview(db, program_code, rv)
