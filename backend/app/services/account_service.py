"""Account creation: public patient sign-up and admin-created staff accounts."""
import re
from datetime import date
from sqlalchemy import func, select
from app.core import clock
from app.core.errors import AppError
from app.core.security import hash_password
from app.db.models import Organization, Patient, User
from app.services import audit_service, auth_service

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STAFF_ROLES = ("CLINICIAN", "COORDINATOR", "SCREENING_WORKER", "ADMIN")
LANGS, CHANNELS = ("en", "ta", "hi"), ("SMS", "VOICE_CALL", "APP", "WHATSAPP")


def _bad(msg, field=None): raise AppError("VALIDATION_ERROR", msg, 400, {"errors": [msg], "field": field})


def _clean_email(email: str) -> str:
    e = (email or "").strip().lower()
    if not EMAIL_RE.match(e) or len(e) > 200: _bad("Enter a valid email address", "email")
    return e


def _check_password(pw: str):
    if not pw or len(pw) < 8: _bad("Password must be at least 8 characters", "password")
    if pw.isdigit() or pw.isalpha(): _bad("Password must mix letters and numbers", "password")


def _check_phone(phone: str) -> str:
    p = re.sub(r"[\s-]", "", phone or "")
    if not re.fullmatch(r"\+?\d{10,13}", p): _bad("Enter a valid phone number (10 digits)", "phone")
    return p


def _ensure_email_free(db, email: str):
    if db.scalar(select(User.id).where(func.lower(User.email) == email)): raise AppError("EMAIL_TAKEN", "An account with this email already exists", 409)


def _next_mrn(db) -> str:
    n = (db.scalar(select(func.count()).select_from(Patient)) or 0) + 1
    while db.scalar(select(Patient.id).where(Patient.mrn == f"S2C-{n:06d}")): n += 1
    return f"S2C-{n:06d}"


def register_patient(db, d: dict) -> dict:
    name = (d.get("full_name") or "").strip()
    if len(name) < 2 or len(name) > 120: _bad("Enter your full name", "full_name")
    email = _clean_email(d.get("email")); _check_password(d.get("password")); phone = _check_phone(d.get("phone"))
    if d.get("sex") not in ("M", "F", "O"): _bad("Select your sex", "sex")
    dob = d.get("date_of_birth")
    if not isinstance(dob, date): _bad("Enter your date of birth", "date_of_birth")
    today = clock.now().date(); age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    if dob > today or age > 120: _bad("Enter a valid date of birth", "date_of_birth")
    lang, ch = d.get("preferred_language") or "en", d.get("preferred_channel") or "SMS"
    if lang not in LANGS: _bad("Choose a supported language", "preferred_language")
    if ch not in CHANNELS: _bad("Choose a supported contact channel", "preferred_channel")
    _ensure_email_free(db, email)
    p = Patient(mrn=_next_mrn(db), full_name=name, sex=d["sex"], date_of_birth=dob, phone=phone, village_or_area=(d.get("village_or_area") or "").strip(),
                district=(d.get("district") or "").strip(), preferred_language=lang, preferred_channel=ch, has_smartphone=bool(d.get("has_smartphone")),
                consent_notifications=bool(d.get("consent_notifications", True)), consent_share_across_providers=bool(d.get("consent_share_across_providers", False)),
                consent_analytics=bool(d.get("consent_analytics", False)), consent_recorded_at=clock.now())
    db.add(p); db.flush()
    u = User(email=email, password_hash=hash_password(d["password"]), full_name=name, role="PATIENT", patient_id=p.id, phone=phone, language=lang)
    db.add(u); db.flush()
    audit_service.log(db, u, "CREATE", "account", u.id, {"role": "PATIENT", "self_registered": True})
    db.commit()
    return auth_service.token_for(u)


def create_staff(db, admin: User, d: dict) -> dict:
    name = (d.get("full_name") or "").strip()
    if len(name) < 2: _bad("Enter the full name", "full_name")
    email = _clean_email(d.get("email")); _check_password(d.get("password"))
    role = d.get("role")
    if role not in STAFF_ROLES: _bad("Choose a staff role", "role")
    org_id = d.get("org_id") or None
    if role != "ADMIN":
        if not org_id or not db.get(Organization, org_id): _bad("Choose the organisation this person works at", "org_id")
    if role == "CLINICIAN" and not (d.get("specialty") or "").strip(): _bad("Clinicians need a speciality", "specialty")
    lang = d.get("language") or "en"
    if lang not in LANGS: _bad("Choose a supported language", "language")
    _ensure_email_free(db, email)
    u = User(email=email, password_hash=hash_password(d["password"]), full_name=name, role=role, org_id=org_id if role != "ADMIN" else None,
             phone=_check_phone(d["phone"]) if d.get("phone") else None, specialty=(d.get("specialty") or None) if role == "CLINICIAN" else None, language=lang)
    db.add(u); db.flush()
    audit_service.log(db, admin, "CREATE", "account", u.id, {"role": role})
    db.commit()
    return auth_service.to_user_me(u) | {"specialty": u.specialty}
