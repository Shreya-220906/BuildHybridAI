from datetime import date
from sqlalchemy import func, or_, select
from app.core import clock
from app.core.errors import Forbidden, NotFound
from app.db.models import Patient, User
from app.services import audit_service


def get(db, pid) -> Patient:
    p = db.get(Patient, pid)
    if not p: raise NotFound("PATIENT_NOT_FOUND", "Patient not found")
    return p


def create(db, user: User, d: dict) -> Patient:
    n = (db.scalar(select(func.count()).select_from(Patient)) or 0) + 1
    dob = d["date_of_birth"]
    p = Patient(mrn=f"S2C-{n:06d}", full_name=d["full_name"], sex=d["sex"], date_of_birth=dob if isinstance(dob, date) else date.fromisoformat(dob), phone=d["phone"],
                village_or_area=d.get("village_or_area", ""), district=d.get("district", ""), lat=d.get("lat"), lng=d.get("lng"),
                preferred_language=d["preferred_language"], preferred_channel=d["preferred_channel"], has_smartphone=d.get("has_smartphone", False),
                has_caregiver=d.get("has_caregiver") or False, caregiver_name=d.get("caregiver_name"), caregiver_phone=d.get("caregiver_phone"),
                occupation_type=d.get("occupation_type", "OTHER"), literacy_level=d.get("literacy_level"),
                consent_notifications=d.get("consent_notifications", True), consent_share_across_providers=d.get("consent_share_across_providers", False),
                consent_analytics=d.get("consent_analytics", False), consent_recorded_at=clock.now(), origin_org_id=user.org_id)
    db.add(p); db.flush()
    audit_service.log(db, user, "CREATE", "patient", p.id)
    db.commit()
    return p


def search(db, q: str | None, page=1, page_size=20):
    st = select(Patient)
    if q:
        like = f"%{q}%"
        st = st.where(or_(Patient.full_name.ilike(like), Patient.phone.ilike(like), Patient.mrn.ilike(like)))
    rows = list(db.scalars(st.order_by(Patient.full_name)))
    return rows[(page - 1) * page_size: page * page_size], len(rows)


def assert_access(user: User, p: Patient):
    if user.role == "PATIENT" and user.patient_id != p.id: raise Forbidden()


def update_preferences(db, user: User, p: Patient, d: dict) -> Patient:
    assert_access(user, p)
    for k in ("preferred_language", "preferred_channel", "alt_channels", "consent_notifications", "consent_share_across_providers", "consent_analytics"):
        if d.get(k) is not None: setattr(p, k, d[k])
    if any(k.startswith("consent_") and d.get(k) is not None for k in d): p.consent_recorded_at = clock.now()
    audit_service.log(db, user, "UPDATE", "patient", p.id, {"op": "preferences"})
    db.commit()
    return p
