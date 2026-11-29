"""Train the risk model on SYNTHETIC behaviour labels (app/ai/behaviour.py). Run: python scripts/train_risk_model.py
Output: app/ai/models/risk_v1.json. NOT clinical validation. Label everywhere as 'trained on simulated behaviour'."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from app.ai.behaviour import drop_logit, sigmoid
from app.ai.risk_model import FEATURES, MODEL_PATH


def synth(n, rng):
    rows = []
    for _ in range(n):
        prog = rng.integers(0, 3)
        f = {"age": float(np.clip(rng.normal(48, 12), 25, 85)), "sex_female": int(rng.random() < .55),
             "distance_to_nearest_provider_km": float(rng.gamma(2.2, 7)), "has_smartphone": int(rng.random() < .55),
             "literacy_low": int(rng.random() < .35), "daily_wage_worker": int(rng.random() < .3),
             "language_not_en": int(rng.random() < .88), "actionability_level": int(rng.integers(1, 4)),
             "prog_diabetes": int(prog == 0), "prog_hypertension": int(prog == 1), "prog_cervical": int(prog == 2),
             "prior_missed_appointments": int(rng.choice([0, 1, 2], p=[.75, .18, .07])), "hours_since_result": float(rng.uniform(0, 200)),
             "notification_acknowledged": int(rng.random() < .7), "cost_tier_of_matched_provider": int(rng.integers(1, 4)),
             "has_caregiver": int(rng.random() < .4)}
        rows.append(f)
    return rows


def main():
    rng = np.random.default_rng(42)
    rows = synth(6000, rng)
    X = np.array([[r[k] for k in FEATURES] for r in rows])
    y = np.array([int(rng.random() < sigmoid(drop_logit(r) + rng.normal(0, .3))) for r in rows])
    mean, std = X.mean(0), X.std(0)
    std[std == 0] = 1
    Z = (X - mean) / std
    Xtr, Xte, ytr, yte = train_test_split(Z, y, test_size=.25, random_state=42)
    m = LogisticRegression(max_iter=1000).fit(Xtr, ytr)
    auc = roc_auc_score(yte, m.predict_proba(Xte)[:, 1])
    out = {"version": "risk_v1_synthetic", "trained_on": "SYNTHETIC simulated behaviour (seed 42); not clinical validation",
           "features": FEATURES, "mean": mean.tolist(), "std": std.tolist(), "coef": m.coef_[0].tolist(),
           "intercept": float(m.intercept_[0]), "auc_holdout_synthetic": round(float(auc), 3), "base_rate": round(float(y.mean()), 3)}
    json.dump(out, open(MODEL_PATH, "w"), indent=1)
    print("saved", MODEL_PATH, "AUC(synthetic)=", out["auc_holdout_synthetic"], "base_rate", out["base_rate"])


if __name__ == "__main__":
    main()
