"""Risk of NOT completing care. Logistic regression trained on SYNTHETIC behaviour (see behaviour.py).
Runtime uses numpy-free pure python with coefficients in models/risk_v1.json (trained by scripts/train_risk_model.py)."""
import json
import os
from dataclasses import dataclass

from app.ai.behaviour import sigmoid

FEATURES = ["age", "sex_female", "distance_to_nearest_provider_km", "has_smartphone", "literacy_low",
            "daily_wage_worker", "language_not_en", "actionability_level", "prog_diabetes", "prog_hypertension",
            "prog_cervical", "prior_missed_appointments", "hours_since_result", "notification_acknowledged",
            "cost_tier_of_matched_provider", "has_caregiver"]
LABELS = {
    "age": "Age", "sex_female": "Female", "distance_to_nearest_provider_km": "Lives {v:.0f} km from nearest provider",
    "has_smartphone": "Has a smartphone", "literacy_low": "Low literacy", "daily_wage_worker": "Daily-wage worker (work-time conflict)",
    "language_not_en": "Prefers a non-English language", "actionability_level": "Result urgency level",
    "prior_missed_appointments": "Missed {v:.0f} earlier appointment(s)", "hours_since_result": "{v:.0f} h since result",
    "notification_acknowledged": "Has acknowledged the result", "cost_tier_of_matched_provider": "Provider cost tier {v:.0f}",
    "has_caregiver": "Has a caregiver", "prog_diabetes": "Diabetes program", "prog_hypertension": "Hypertension program",
    "prog_cervical": "Cervical program",
}
MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "risk_v1.json")
_model = None
LEVEL_NUM = {"NORMAL": 0, "ROUTINE_FOLLOWUP": 1, "PRIORITY": 2, "URGENT": 3}


@dataclass
class RiskResult:
    score: float
    band: str
    top_factors: list
    model_version: str


def load_model():
    global _model
    if _model is None:
        with open(MODEL_PATH) as f:
            _model = json.load(f)
    return _model


def build_features(case_ctx: dict) -> dict:
    """case_ctx keys: patient(obj), program_code, actionability, history{prior_missed, hours_since_result,
    acknowledged, matched_cost_tier, nearest_provider_km}"""
    p, h = case_ctx["patient"], case_ctx.get("history", {})
    code = case_ctx["program_code"]
    return {
        "age": p.age_years, "sex_female": 1 if p.sex == "F" else 0,
        "distance_to_nearest_provider_km": h.get("nearest_provider_km", 10), "has_smartphone": 1 if p.has_smartphone else 0,
        "literacy_low": 1 if p.literacy_level == "LOW" else 0, "daily_wage_worker": 1 if p.occupation_type == "DAILY_WAGE" else 0,
        "language_not_en": 0 if p.preferred_language == "en" else 1, "actionability_level": LEVEL_NUM.get(case_ctx["actionability"], 1),
        "prog_diabetes": int(code == "DIABETES"), "prog_hypertension": int(code == "HYPERTENSION"),
        "prog_cervical": int(code in ("CERVICAL_CANCER", "BREAST_CANCER")),
        "prior_missed_appointments": h.get("prior_missed", 0), "hours_since_result": h.get("hours_since_result", 0),
        "notification_acknowledged": 1 if h.get("acknowledged") else 0, "cost_tier_of_matched_provider": h.get("matched_cost_tier", 1),
        "has_caregiver": 1 if p.has_caregiver else 0,
    }


def band_of(score: float) -> str:
    return "LOW" if score < 0.3 else "MEDIUM" if score <= 0.6 else "HIGH"


def predict(feats: dict) -> RiskResult:
    m = load_model()
    z = [(feats[n] - mu) / (sd or 1) for n, mu, sd in zip(m["features"], m["mean"], m["std"])]
    contrib = [w * zi for w, zi in zip(m["coef"], z)]
    score = round(sigmoid(sum(contrib) + m["intercept"]), 3)
    order = sorted(range(len(contrib)), key=lambda i: -abs(contrib[i]))[:3]
    top = []
    for i in order:
        n = m["features"][i]
        label = LABELS.get(n, n).format(v=feats[n]) if "{v" in LABELS.get(n, "") else LABELS.get(n, n)
        if n in ("has_smartphone", "notification_acknowledged", "has_caregiver"):
            label = (LABELS[n] if feats[n] else "No " + LABELS[n].replace("Has a ", "").replace("Has ", "")) if n != "notification_acknowledged" else ("Has acknowledged the result" if feats[n] else "Has not acknowledged the result")
        top.append({"factor": label, "contribution": round(contrib[i], 3), "direction": "UP" if contrib[i] > 0 else "DOWN"})
    return RiskResult(score, band_of(score), top, m["version"])
