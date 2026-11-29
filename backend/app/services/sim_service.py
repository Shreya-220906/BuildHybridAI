from sqlalchemy import func, select
from app.core import clock
from app.core.errors import AppError, NotFound
from app.db.models import Alert, Case, SimState, User
from app.jobs import scheduler
from app.services import auth_service, barrier_service, case_service, serializers

PERSONAS = {"ravi": "ravi", "lakshmi": "lakshmi", "farid": "farid", "dr_arun": "arun", "dr_kavya": "kavya", "dr_ramesh": "ramesh", "dr_nisha": "nisha", "dr_vikram": "vikram",
            "coord_meena": "meena", "admin_priya": "priya", "worker_selvi": "selvi"}


def persist_clock(db):
    st = db.get(SimState, 1)
    if st: st.offset_seconds = clock.get_offset_seconds(); db.commit()


def load_clock(db):
    st = db.get(SimState, 1)
    if st: clock.set_offset_seconds(st.offset_seconds or 0)


def advance(db, hours: float) -> dict:
    if hours <= 0 or hours > 24 * 60: raise AppError("VALIDATION_ERROR", "hours must be between 0 and 1440", 400)
    before = db.scalar(select(func.count()).select_from(Alert)) or 0
    touched = 0
    steps = max(1, int(round(hours)))
    for _ in range(steps):
        clock.advance(hours / steps)
        r = scheduler.tick(db)
        touched += r.get("cases_touched", 0) + r.get("auto_missed", 0)
    persist_clock(db)
    from app.jobs import provider_stats_refresh
    provider_stats_refresh.run(db)
    after = db.scalar(select(func.count()).select_from(Alert)) or 0
    return {"sim_now": clock.iso(clock.now()), "alerts_created": after - before, "cases_touched": touched}


def persona_login(db, persona: str) -> dict:
    key = PERSONAS.get(persona.lower().replace("@s2c.demo", ""), persona.lower().replace("@s2c.demo", ""))
    u = db.scalar(select(User).where(User.email == f"{key}@s2c.demo"))
    if not u: raise NotFound("PERSONA_NOT_FOUND", f"Unknown persona {persona}")
    return auth_service.token_for(u)


def patient_reply(db, case_id: str, text: str, language: str = "en"):
    case = case_service.get_case(db, case_id)
    inf = barrier_service.infer_from_text(text, language)
    b, rec = barrier_service.report_barrier(db, case, None, inf.category, text, 2, None)
    return {"inferred": {"category": inf.category, "confidence": inf.confidence, "matched_keywords": inf.matched_keywords, "needs_human_review": inf.needs_human_review},
            "barrier": serializers.barrier_out(b), "recommendation": rec}


def scenario(db, name: str):
    from app.services import screening_service
    from app.db.models import Patient
    cfgs = {"ravi": ("ravi", "selvi", "DIABETES", {"test_type": "HBA1C", "hba1c": 9.4}), "farid": ("farid", "selvi", "HYPERTENSION", {"sbp": 186, "dbp": 122}),
            "lakshmi": ("lakshmi", "selvi", "CERVICAL_CANCER", {"method": "VIA", "result": "POSITIVE"})}
    if name not in cfgs: raise NotFound("SCENARIO_NOT_FOUND", "Scenarios: ravi, farid, lakshmi")
    pk, worker, prog, raw = cfgs[name]
    pu = db.scalar(select(User).where(User.email == f"{pk}@s2c.demo")); wu = db.scalar(select(User).where(User.email == f"{worker}@s2c.demo"))
    return screening_service.create_screening(db, wu, {"patient_id": pu.patient_id, "program_code": prog, "raw_values": raw}, None)
