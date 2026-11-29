from apscheduler.schedulers.background import BackgroundScheduler
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.jobs import auto_missed, provider_stats_refresh, sla_sweep
from app.services import notification_service, referral_service

_sched = None


def _wrap(fn):
    def inner():
        db = SessionLocal()
        try: fn(db)
        except Exception:
            import logging; logging.getLogger("s2c.jobs").exception("job failed"); db.rollback()
        finally: db.close()
    return inner


def tick(db) -> dict:
    """One simulated/real tick: used by scheduler jobs and by /sim/advance."""
    out = {}
    out["dispatched"] = notification_service.dispatch_due(db); out["delivered"] = notification_service.simulate_delivery(db); db.commit()
    out["referrals_expired"] = referral_service.expire_stale(db); db.commit()
    out["auto_missed"] = auto_missed.run(db)
    out.update(sla_sweep.run(db))
    return out


def start():
    global _sched
    s = get_settings()
    if not s.SCHEDULER_ENABLED or _sched: return
    _sched = BackgroundScheduler(timezone="UTC")
    _sched.add_job(_wrap(sla_sweep.run), "interval", seconds=s.SLA_SWEEP_SECONDS, id="sla_sweep", max_instances=1)
    _sched.add_job(_wrap(auto_missed.run), "interval", minutes=5, id="auto_missed", max_instances=1)
    _sched.add_job(_wrap(provider_stats_refresh.run), "interval", minutes=10, id="provider_stats", max_instances=1)
    _sched.add_job(_wrap(referral_service.expire_stale), "interval", minutes=10, id="referral_expire", max_instances=1)
    _sched.add_job(_wrap(lambda db: (notification_service.dispatch_due(db), notification_service.simulate_delivery(db), db.commit())), "interval", seconds=60, id="reminders", max_instances=1)
    _sched.start()


def stop():
    global _sched
    if _sched: _sched.shutdown(wait=False); _sched = None
