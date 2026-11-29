"""Cost-aware Thompson-sampling over follow-up channels. Pure functions; stats supplied by caller."""
import random

ARMS = ["SMS", "VOICE_CALL", "WHATSAPP", "COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT", "APP"]
COST_PENALTY = {"SMS": 0.0, "APP": 0.0, "WHATSAPP": 0.05, "VOICE_CALL": 0.15, "COORDINATOR_CALL": 0.35, "COMMUNITY_WORKER_VISIT": 0.6}
HUMAN_ARMS = {"COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT"}
ARM_TO_TYPE = {"SMS": "SMS_REMINDER", "APP": "SMS_REMINDER", "WHATSAPP": "SMS_REMINDER", "VOICE_CALL": "VOICE_CALL",
               "COORDINATOR_CALL": "COORDINATOR_CALL", "COMMUNITY_WORKER_VISIT": "COMMUNITY_WORKER_VISIT"}


def segment_key(language: str, literacy: str | None, smartphone: bool) -> str:
    lit = {"LOW": "LOW_LIT", "MEDIUM": "MED_LIT", "HIGH": "HIGH_LIT"}.get(literacy or "", "UNK_LIT")
    return f"{language}|{lit}|{'SMARTPHONE' if smartphone else 'NO_SMARTPHONE'}"


def allowed_arms(smartphone: bool, literacy: str | None, consent_notifications: bool, include_human=True) -> list[str]:
    if not consent_notifications: return ["COORDINATOR_CALL"]
    arms = [a for a in ARMS if include_human or a not in HUMAN_ARMS]
    if not smartphone: arms = [a for a in arms if a not in ("APP", "WHATSAPP")]
    if literacy == "LOW":
        arms = [a for a in arms if a not in ("APP", "SMS", "WHATSAPP")] or arms   # prefer voice
    return arms


def choose_notification_channel(preferred: str, alt: list, smartphone: bool, consent: bool, literacy: str | None, purpose: str) -> str:
    if not consent: return "COORDINATOR_CALL"
    if purpose == "URGENT" and literacy == "LOW": return "VOICE_CALL"
    for ch in [preferred, *alt, "SMS"]:
        if ch in ("APP", "WHATSAPP") and not smartphone: continue
        return ch
    return "SMS"


def sample_thompson(stats: dict, arms: list, seed_str: str, cost_aware=True) -> tuple[str, dict]:
    import hashlib
    rng = random.Random(int(hashlib.sha256(seed_str.encode()).hexdigest(), 16) % (2 ** 32))
    draws = {}
    for a in arms:
        al, be = stats.get(a, (1.0, 1.0))
        theta = rng.betavariate(al, be)
        draws[a] = theta * (1 - COST_PENALTY[a]) if cost_aware else theta
    return max(draws, key=lambda a: (draws[a], a)), draws


def posterior_mean(stats: dict, arm: str) -> tuple[float, int]:
    al, be = stats.get(arm, (1.0, 1.0))
    return al / (al + be), int(al + be - 2)
