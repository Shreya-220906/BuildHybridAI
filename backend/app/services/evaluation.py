"""Offline SIMULATED evaluation: baseline vs Screen2Care arm. Not clinical evidence.
All uplifts below are ASSUMPTIONS stated in the output JSON."""
import json, os, statistics as st
import numpy as np
from app.ai.behaviour import INTERVENTION_SUCCESS, drop_logit, sigmoid
from app.ai.risk_model import FEATURES

CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "analytics_cache", "evaluation.json")
ASSUMPTIONS = [
    "Patient features and a hidden behaviour model (app/ai/behaviour.py) drive completion; clinical values are not used in this simulation.",
    "Baseline = single SMS at result, no owner, no tracking, no recovery, no provider matching, notice in a default language.",
    "Baseline: median 30h to notification; 14d to consult; 25d to appointment; referral->appointment conversion 70%.",
    "Screen2Care: language-matched notice (removes language effect), acknowledgement + reminders (ack prob 0.90 vs 0.65), provider matching (distance effect -30%).",
    "Screen2Care: barrier-aware recovery succeeds with the per-intervention probabilities in INTERVENTION_SUCCESS (avg ~0.55) for patients who miss an appointment.",
    "Screen2Care: documented closure for 97% of completed cases (closure guard); baseline documents 20% informally.",
    "Seeded RNG (42). Numbers show what the pipeline would measure, not real-world effect size.",
]


def _synth(n, rng):
    out = []
    for _ in range(n):
        prog = int(rng.integers(0, 3))
        lang = rng.choice(["en", "ta", "hi"], p=[.12, .62, .26])
        out.append({"age": float(np.clip(rng.normal(48, 12), 25, 85)), "sex_female": int(rng.random() < .55), "distance_to_nearest_provider_km": float(rng.gamma(2.2, 7)),
                    "has_smartphone": int(rng.random() < .55), "literacy_low": int(rng.random() < .35), "daily_wage_worker": int(rng.random() < .3),
                    "language_not_en": int(lang != "en"), "lang": str(lang), "actionability_level": int(rng.integers(1, 4)), "prog": prog,
                    "prior_missed_appointments": 0, "hours_since_result": 0, "notification_acknowledged": 0, "cost_tier_of_matched_provider": int(rng.integers(1, 4)),
                    "has_caregiver": int(rng.random() < .4), "sex": "F" if rng.random() < .55 else "M", "district": str(rng.choice(["Namakkal", "Salem", "Erode"]))})
    return out


def _arm(pats, rng, s2c: bool):
    rows = []
    for f in pats:
        g = dict(f)
        if s2c:
            g["notification_acknowledged"] = int(rng.random() < .90)
            g["language_not_en"] = 0
            g["distance_to_nearest_provider_km"] *= .7
        else:
            g["notification_acknowledged"] = int(rng.random() < .65)
        notify_h = float(rng.lognormal(np.log(2.5 if s2c else 30), .6))
        engaged = rng.random() < (.95 if s2c else .72)
        consult_h = notify_h + float(rng.lognormal(np.log(40 if s2c else 14 * 24), .5)) if engaged else None
        ref_conv = rng.random() < (.93 if s2c else .70) if engaged else False
        appt_h = consult_h + float(rng.lognormal(np.log(6 * 24 if s2c else 11 * 24), .5)) if ref_conv else None
        attended = bool(appt_h) and rng.random() > sigmoid(drop_logit(g))
        recovered = False
        if appt_h and not attended and s2c:
            recovered = rng.random() < float(np.mean(list(INTERVENTION_SUCCESS.values())))
            if recovered: appt_h += 4 * 24
        done = attended or recovered
        treat_h = appt_h + 24 if done else None
        documented = done and rng.random() < (.97 if s2c else .20)
        rows.append({"notify": notify_h, "consult": consult_h, "appt": appt_h, "treat": treat_h, "ref": ref_conv, "booked": bool(appt_h), "done": done,
                     "documented": bool(documented), "lang": f["lang"], "sex": f["sex"], "district": f["district"]})
    return rows


def _metrics(rows):
    med = lambda k: round(st.median([r[k] for r in rows if r[k] is not None]), 1) if any(r[k] is not None for r in rows) else None  # noqa
    n = len(rows); booked = [r for r in rows if r["booked"]]
    pct = lambda x: round(100 * x / n, 1)  # noqa
    return {"median_hours_to_notification": med("notify"), "median_hours_to_consult": med("consult"), "median_hours_to_appointment": med("appt"),
            "median_hours_to_treatment": med("treat"), "referral_completion_pct": pct(sum(r["ref"] for r in rows)),
            "appointment_completion_pct": round(100 * sum(r["done"] for r in booked) / max(len(booked), 1), 1),
            "unresolved_actionable_45d_pct": pct(sum(1 for r in rows if not r["done"] or (r["treat"] or 0) > 45 * 24)),
            "documented_closure_pct": pct(sum(r["documented"] for r in rows)), "loop_closure_rate_pct": pct(sum(r["done"] and r["documented"] for r in rows)),
            # aliases read by the frontend EvaluationPage (closure_rate & appointment_completion are 0-1 fractions; *_pct are 0-100)
            "closure_rate": round(sum(r["done"] and r["documented"] for r in rows) / n, 3),
            "appointment_completion": round(sum(r["done"] for r in booked) / max(len(booked), 1), 3),
            "notified_in_sla_pct": pct(sum(1 for r in rows if r["notify"] <= 6)),   # SLA assumption: PRIORITY notify <= 6h
            "unresolved_actionable_pct": pct(sum(1 for r in rows if not r["done"] or (r["treat"] or 0) > 45 * 24)),
            "median_days_to_care": round(st.median([r["treat"] for r in rows if r["treat"] is not None]) / 24, 1) if any(r["treat"] is not None for r in rows) else None}


def _fair(rows):
    out = []
    for dim in ("lang", "sex", "district"):
        groups = []
        for k in sorted({r[dim] for r in rows}):
            g = [r for r in rows if r[dim] == k]
            groups.append({"key": k, "cases": len(g), "loop_closure_pct": round(100 * sum(r["done"] and r["documented"] for r in g) / len(g), 1)})
        out.append({"dimension": {"lang": "language"}.get(dim, dim), "groups": groups})
    return out


def run(n=2000, seed=42) -> dict:
    rng = np.random.default_rng(seed)
    pats = _synth(n, rng)
    base, s2c = _arm(pats, np.random.default_rng(seed + 1), False), _arm(pats, np.random.default_rng(seed + 2), True)
    res = {"baseline": _metrics(base), "with_screen2care": _metrics(s2c), "simulated": True, "n_cases": n, "seed": seed, "assumptions": ASSUMPTIONS,
           "fairness": {"baseline": _fair(base), "with_screen2care": _fair(s2c)},
           "label": "Simulated results under stated assumptions - not clinical evidence."}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(res, open(CACHE, "w"), indent=1)
    return res


def load() -> dict:
    if not os.path.exists(CACHE): return run()
    return json.load(open(CACHE))
