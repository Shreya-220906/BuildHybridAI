import numpy as np
from sqlalchemy import select
from app.core import clock
from app.db import session as S
from app.db.base import Base
from app.db.models import Case
from app.db.seed import base, history


def seed_all(db, with_history=True):
    ctx = base.seed_base(db)
    base.seed_slots(db, ctx["orgs"], ctx["users"])
    base.seed_bandit_priors(db)
    db.commit()
    if with_history:
        history.generate(db, np.random.default_rng(42), ctx)
        db.commit()
        from app.jobs import provider_stats_refresh, sla_sweep
        provider_stats_refresh.run(db)
        sla_sweep.run(db)
        from app.core.config import get_settings
        if get_settings().SEED_PERSONA_CASES: seed_persona_cases(db)
    return ctx


def seed_persona_cases(db):
    """Give the three demo patients (Ravi, Lakshmi, Farid) a real screening result + case so each patient dashboard has content on first login."""
    from app.services import sim_service
    for name in ("ravi", "lakshmi", "farid"):
        try: sim_service.scenario(db, name)
        except Exception:
            db.rollback()


def reset_demo(with_history=True):
    clock.reset()
    Base.metadata.drop_all(S.engine)
    S.init_db()
    db = S.SessionLocal()
    try: seed_all(db, with_history)
    finally: db.close()


def ensure_seeded():
    S.init_db()
    db = S.SessionLocal()
    try:
        from app.db.models import User
        empty = db.scalar(select(User.id).limit(1)) is None
    finally: db.close()
    if empty: reset_demo()
