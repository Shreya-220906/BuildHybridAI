from sqlalchemy import func, select
from app.core import clock
from app.db.models import ProviderSlot, ProviderStat, Referral


def run(db) -> int:
    n = 0
    for s in db.scalars(select(ProviderStat)):
        s.pending_referrals = db.scalar(select(func.count()).select_from(Referral).where(Referral.to_org_id == s.org_id, Referral.specialty_required == s.service, Referral.status == "PENDING")) or 0
        nxt = db.scalar(select(func.min(ProviderSlot.slot_start)).where(ProviderSlot.org_id == s.org_id, ProviderSlot.service == s.service, ProviderSlot.is_booked.is_(False), ProviderSlot.slot_start > clock.now()))
        s.next_available_slot, s.updated_at = nxt, clock.now()
        resp = list(db.scalars(select(Referral.status).where(Referral.to_org_id == s.org_id, Referral.specialty_required == s.service, Referral.status.in_(["ACCEPTED", "COMPLETED", "REJECTED", "EXPIRED"]))))
        if len(resp) >= 10:
            s.referral_acceptance_rate = round(0.5 * s.referral_acceptance_rate + 0.5 * sum(r in ("ACCEPTED", "COMPLETED") for r in resp) / len(resp), 3)
        n += 1
    db.commit()
    return n
