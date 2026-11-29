"""Orgs, users, programs, patients (personas), slots, provider stats, bandit priors."""
from datetime import date, datetime, timedelta
import numpy as np
from sqlalchemy import select
from app.ai import channel_selector as cs
from app.ai.behaviour import channel_success_prob
from app.core import clock
from app.core.security import hash_password
import uuid
from app.db.base import new_uuid

_NS = uuid.UUID('6f1c2b1e-5c2a-4b8e-9a53-0d5c2a7e1a11')


def det(kind: str, key: str) -> str:
    """Deterministic ids for orgs/users/persona patients so JWTs stay valid across /sim/reset."""
    return str(uuid.uuid5(_NS, f'{kind}:{key}'))
from app.db.models import (ChannelBanditStat, Organization, Patient, Program, ProviderSlot, ProviderStat, SimState, User)
from app.db.seed.programs import PROGRAMS

ORGS = [  # key, name, type, district, city, lat, lng, phone, tier, languages, services
    ("phc", "PHC Kolli Hills", "PRIMARY_CARE", "Namakkal", "Kolli Hills", 11.2500, 78.3400, "04286-255001", 1, ["ta", "en"], ["BP_CHECK", "HBA1C"]),
    ("sc2", "Pethanaickenpalayam Screening Centre", "SCREENING_CENTRE", "Salem", "Pethanaickenpalayam", 11.5000, 78.4800, "04282-261002", 1, ["ta", "hi", "en"], ["BP_CHECK", "HBA1C"]),
    ("sc3", "Sathyamangalam Community Screening Centre", "SCREENING_CENTRE", "Erode", "Sathyamangalam", 11.5050, 77.2380, "04295-223003", 1, ["ta", "en"], ["BP_CHECK", "HBA1C", "VIA"]),
    ("lab1", "Namakkal Public Health Lab", "LAB", "Namakkal", "Namakkal", 11.2190, 78.1670, "04286-221004", 1, ["ta", "en"], ["HBA1C", "BP_CHECK"]),
    ("lab2", "Salem Diagnostics Lab", "LAB", "Salem", "Salem", 11.6600, 78.1500, "0427-2330005", 2, ["ta", "hi", "en"], ["HBA1C", "COLPOSCOPY"]),
    ("hospA", "Namakkal District Hospital (Hospital A)", "HOSPITAL", "Namakkal", "Namakkal", 11.2215, 78.1650, "04286-221006", 1, ["ta", "en"], ["ENDOCRINOLOGY", "CARDIOLOGY"]),
    ("hospB", "Salem Government Hospital (Hospital B)", "HOSPITAL", "Salem", "Salem", 11.6643, 78.1460, "0427-2312007", 1, ["ta", "hi", "en"], ["ENDOCRINOLOGY", "CARDIOLOGY", "GYNAECOLOGY_ONCOLOGY"]),
    ("clinEndo", "Salem Endocrine & Diabetes Clinic", "SPECIALIST_CLINIC", "Salem", "Salem", 11.6500, 78.1600, "0427-2400008", 3, ["ta", "en", "hi"], ["ENDOCRINOLOGY"]),
    ("clinHeart", "Namakkal Heart Clinic", "SPECIALIST_CLINIC", "Namakkal", "Namakkal", 11.2300, 78.1800, "04286-229009", 2, ["ta", "en"], ["CARDIOLOGY"]),
    ("clinOnc", "Salem Women's Oncology Clinic", "SPECIALIST_CLINIC", "Salem", "Salem", 11.6700, 78.1400, "0427-2450010", 2, ["ta", "hi", "en"], ["GYNAECOLOGY_ONCOLOGY", "COLPOSCOPY"]),
]
# email, name, role, org key, specialty, lang
STAFF = [
    ("selvi", "Selvi Murugan", "SCREENING_WORKER", "phc", None, "ta"), ("arun", "Dr. Arun Kumar", "CLINICIAN", "phc", "GENERAL_PHYSICIAN", "ta"),
    ("meena", "Meena Rajan", "COORDINATOR", "phc", None, "ta"), ("priya", "Priya Natarajan", "ADMIN", None, None, "en"),
    ("kavya", "Dr. Kavya Sundaram", "CLINICIAN", "hospA", "ENDOCRINOLOGY", "ta"), ("mohan", "Dr. Mohan Raj", "CLINICIAN", "hospA", "CARDIOLOGY", "ta"),
    ("ramesh", "Dr. Ramesh Iyer", "CLINICIAN", "hospB", "ENDOCRINOLOGY", "en"), ("latha", "Dr. Latha Venkat", "CLINICIAN", "hospB", "CARDIOLOGY", "en"),
    ("anand", "Dr. Anand Pillai", "CLINICIAN", "clinEndo", "ENDOCRINOLOGY", "en"), ("vikram", "Dr. Vikram Shah", "CLINICIAN", "clinHeart", "CARDIOLOGY", "hi"),
    ("nisha", "Dr. Nisha Bhat", "CLINICIAN", "clinOnc", "GYNAECOLOGY_ONCOLOGY", "ta"),
    ("sunita", "Dr. Sunita Rao", "CLINICIAN", "sc2", "GENERAL_PHYSICIAN", "hi"), ("ganesh", "Ganesh Babu", "COORDINATOR", "sc2", None, "ta"),
    ("worker2", "Kalai Selvan", "SCREENING_WORKER", "sc2", None, "ta"), ("hamid", "Dr. Hamid Khan", "CLINICIAN", "sc3", "GENERAL_PHYSICIAN", "hi"),
    ("zoya", "Zoya Fatima", "COORDINATOR", "sc3", None, "hi"), ("worker3", "Mani Kandan", "SCREENING_WORKER", "sc3", None, "ta"),
]
PERSONAS = {  # key, full name, sex, dob, phone, village, lat, lng, lang, channel, smartphone, caregiver, literacy, occupation, income
    "ravi": ("Ravi Kumar", "M", date(1980, 3, 14), "9876500001", "Seliyur, Kolli Hills", 11.38, 78.20, "ta", "SMS", False, True, "LOW", "DAILY_WAGE", "LOW"),
    "lakshmi": ("Lakshmi Devi", "F", date(1985, 7, 2), "9876500002", "Valavandi, Kolli Hills", 11.28, 78.32, "ta", "APP", True, False, "MEDIUM", "HOMEMAKER", "LOW"),
    "farid": ("Farid Ansari", "M", date(1971, 1, 20), "9876500003", "Aarapalli, Kolli Hills", 11.22, 78.30, "hi", "SMS", True, False, "MEDIUM", "DAILY_WAGE", "LOW"),
}
_pw = None


def pw():
    global _pw
    if _pw is None: _pw = hash_password("demo1234", rounds=6)
    return _pw


def seed_base(db) -> dict:
    now = clock.now()
    programs = {}
    for code, name, active, cfg in PROGRAMS:
        p = Program(code=code, name=name, description=cfg["display_name"]["en"], is_active=active, pathway_config=cfg); db.add(p); programs[code] = p
    orgs = {}
    for k, name, t, dist, city, lat, lng, ph, tier, langs, svc in ORGS:
        o = Organization(id=det('org', k), name=name, org_type=t, district=dist, city=city, lat=lat, lng=lng, phone=ph, is_active=True, cost_tier=tier, languages_supported=langs, services=svc)
        db.add(o); orgs[k] = o
    db.flush()
    users = {}
    for em, name, role, ok, spec, lang in STAFF:
        u = User(id=det("user", em), email=f"{em}@s2c.demo", password_hash=pw(), full_name=name, role=role, org_id=orgs[ok].id if ok else None, specialty=spec, language=lang, phone="9000000000")
        db.add(u); users[em] = u
    pats = {}
    for k, (nm, sx, dob, ph, vil, lat, lng, lang, ch, sm, cg, lit, occ, inc) in PERSONAS.items():
        p = Patient(id=det('patient', k), mrn=f"S2C-{900000 + len(pats) + 1}", full_name=nm, sex=sx, date_of_birth=dob, phone=ph, village_or_area=vil, district="Namakkal", lat=lat, lng=lng,
                    preferred_language=lang, preferred_channel=ch, alt_channels=["SMS"] if ch != "SMS" else [], has_smartphone=sm, has_caregiver=cg, caregiver_name="Family member" if cg else None,
                    literacy_level=lit, occupation_type=occ, monthly_income_band=inc, consent_notifications=True, consent_share_across_providers=True, consent_analytics=True,
                    consent_recorded_at=now, origin_org_id=orgs["phc"].id)
        db.add(p); pats[k] = p
    db.flush()
    for k, p in pats.items():
        u = User(id=det("user", k), email=f"{k}@s2c.demo", password_hash=pw(), full_name=p.full_name, role="PATIENT", patient_id=p.id, phone=p.phone, language=p.preferred_language)
        db.add(u); users[k] = u
    db.add(SimState(id=1, offset_seconds=0))
    db.flush()
    return {"programs": programs, "orgs": orgs, "users": users, "patients": pats}


def clinician_for(users, org_key_to_id, org_id, service):
    for u in users.values():
        if u.role == "CLINICIAN" and u.org_id == org_id and u.specialty == service: return u.id
    return None


def seed_slots(db, orgs, users, now=None):
    now = now or clock.now()
    rng = np.random.default_rng(7)
    start_day = datetime(now.year, now.month, now.day)
    for k, o in orgs.items():
        for svc in o.services:
            if svc not in ("ENDOCRINOLOGY", "CARDIOLOGY", "GYNAECOLOGY_ONCOLOGY"): continue
            first_day = 9 if (k == "hospA" and svc == "ENDOCRINOLOGY") else 1 if k in ("hospB", "clinOnc") else 2   # Hospital A endocrinology is congested
            doc = clinician_for(users, None, o.id, svc)
            for d in range(first_day, 22):
                day = start_day + timedelta(days=d)
                ist_slots = [(9, 0), (10, 30), (14, 0)] if not (k == "hospA" and svc == "ENDOCRINOLOGY") else [(10, 0)]
                ist_slots += [(17, 30), (18, 30)]
                if rng.random() < .6: ist_slots.append((11, 30))
                for h, m in ist_slots:
                    s = day + timedelta(hours=h, minutes=m) - timedelta(hours=5, minutes=30)
                    db.add(ProviderSlot(org_id=o.id, clinician_id=doc, service=svc, slot_start=s, slot_end=s + timedelta(minutes=30), mode="IN_PERSON"))
                tele = day + timedelta(hours=15, minutes=0) - timedelta(hours=5, minutes=30)
                if k != "hospA" or svc != "ENDOCRINOLOGY": db.add(ProviderSlot(org_id=o.id, clinician_id=doc, service=svc, slot_start=tele, slot_end=tele + timedelta(minutes=20), mode="TELE"))
    WAIT = {("hospA", "ENDOCRINOLOGY"): (14, .45, 96), ("hospA", "CARDIOLOGY"): (5, .85, 30), ("hospB", "ENDOCRINOLOGY"): (3, .92, 14), ("hospB", "CARDIOLOGY"): (4, .90, 16),
            ("hospB", "GYNAECOLOGY_ONCOLOGY"): (6, .88, 20), ("clinEndo", "ENDOCRINOLOGY"): (2, .95, 10), ("clinHeart", "CARDIOLOGY"): (3, .93, 12), ("clinOnc", "GYNAECOLOGY_ONCOLOGY"): (4, .94, 12)}
    for k, o in orgs.items():
        for svc in o.services:
            if (k, svc) in WAIT:
                w, a, r = WAIT[(k, svc)]
                db.add(ProviderStat(org_id=o.id, service=svc, pending_referrals=0, avg_wait_days=w, referral_acceptance_rate=a, median_response_hours=r, updated_at=now))


def seed_bandit_priors(db):
    rng = np.random.default_rng(42)
    for lang in ("en", "ta", "hi"):
        for lit in ("LOW", "MEDIUM", "HIGH"):
            for sm in (True, False):
                seg = cs.segment_key(lang, lit, sm)
                for arm in cs.ARMS:
                    p = channel_success_prob(arm, lit == "LOW", sm)
                    n = 34 if (lang == "ta" and lit == "LOW" and not sm) else 30
                    s = int(rng.binomial(n, p))
                    if lang == "ta" and lit == "LOW" and not sm and arm == "VOICE_CALL": s = 24   # 71% - documented seed prior
                    db.add(ChannelBanditStat(segment_key=seg, channel=arm, alpha=1 + s, beta=1 + n - s, updated_at=clock.now()))
