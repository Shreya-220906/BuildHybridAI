"""HIDDEN SYNTHETIC BEHAVIOUR MODEL (assumption, not evidence).
Used to (a) label training data for the risk model, (b) simulate the 400 historical cases,
(c) the offline evaluation. Everything derived from it must be labelled 'simulated'."""
import math


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def drop_logit(f: dict) -> float:
    """Log-odds that a patient does NOT complete care. f uses the risk-model feature names."""
    return (-2.4 + 0.035 * f.get("distance_to_nearest_provider_km", 0) + 0.55 * f.get("literacy_low", 0)
            + 0.6 * f.get("daily_wage_worker", 0) + 0.4 * f.get("language_not_en", 0)
            + 0.35 * (1 - f.get("has_smartphone", 1)) + 0.8 * f.get("prior_missed_appointments", 0)
            - 0.6 * f.get("notification_acknowledged", 0) + 0.25 * (f.get("cost_tier_of_matched_provider", 1) - 1)
            - 0.4 * f.get("has_caregiver", 0) + 0.15 * f.get("actionability_level", 0)
            + 0.15 * f.get("sex_female", 0) + 0.002 * min(f.get("hours_since_result", 0), 200))


# assumed success prob that a follow-up *arm* works, by segment traits (used to seed bandit priors)
def channel_success_prob(arm: str, low_lit: bool, smartphone: bool) -> float:
    base = {"SMS": .38, "VOICE_CALL": .50, "WHATSAPP": .42, "COORDINATOR_CALL": .62, "COMMUNITY_WORKER_VISIT": .70, "APP": .40}[arm]
    if low_lit and arm in ("SMS", "APP", "WHATSAPP"): base -= .15
    if low_lit and arm == "VOICE_CALL": base += .20
    if not smartphone and arm in ("APP", "WHATSAPP"): base = .03
    return max(.02, min(.95, base))


# assumed success prob of a barrier-matched intervention (used by seed history + evaluation)
INTERVENTION_SUCCESS = {
    "EVENING_SLOT_OFFER": .68, "TELECONSULT_OFFER": .60, "NEARER_PROVIDER_OFFER": .55, "RESCHEDULE_OFFER": .55,
    "TRANSPORT_HELP": .50, "COST_SUPPORT_INFO": .45, "COORDINATOR_CALL": .60, "COMMUNITY_WORKER_VISIT": .65,
    "VOICE_CALL": .52, "SMS_REMINDER": .42, "LANGUAGE_SWITCH": .60,
}
