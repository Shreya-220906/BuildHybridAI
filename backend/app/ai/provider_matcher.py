"""Explainable weighted provider ranking. Pure functions: no DB."""
W_ROUTINE = {"distance": .25, "wait_time": .20, "cost": .20, "language": .10, "acceptance_rate": .15, "availability": .10}
W_URGENT = {"distance": .15, "wait_time": .40, "cost": .05, "language": .10, "acceptance_rate": .15, "availability": .15}
TIER_TXT = {1: "government / free", 2: "subsidised", 3: "private"}


def weights_for(urgency: str, barrier: str | None = None, income_low: bool = False) -> dict:
    w = dict(W_URGENT if urgency == "URGENT" else W_ROUTINE)
    if barrier == "COST": w["cost"] += .10
    if barrier in ("DISTANCE", "TRANSPORT"): w["distance"] += .10
    if income_low: w["cost"] *= 1.25
    s = sum(w.values())
    return {k: round(v / s, 4) for k, v in w.items()}


def score_provider(c: dict, patient: dict, weights: dict, sla_hours: float, avg_wait_all: float) -> dict:
    d, wait = c["distance_km"], c["est_wait_days"]
    nxt = c.get("next_slot_hours")
    comp = {
        "distance": 1 - min(d, 100) / 100,
        "wait_time": 1 - min(wait, 30) / 30,
        "cost": 1 - (c["cost_tier"] - 1) / 2,
        "language": 1.0 if patient["language"] in c["languages"] else 0.0,
        "acceptance_rate": c["acceptance_rate"],
        "availability": 0.0 if nxt is None else 1.0 if nxt <= sla_hours else 0.5 if nxt <= 2 * sla_hours else 0.0,
    }
    notes = {
        "distance": f"{d:.0f} km away", "wait_time": f"wait ~{wait:.0f} days vs {avg_wait_all:.0f} avg",
        "cost": f"cost tier {c['cost_tier']} ({TIER_TXT[c['cost_tier']]}), est ₹{c['est_cost_inr']}",
        "language": ("speaks " if comp["language"] else "does not list ") + patient["language"].upper(),
        "acceptance_rate": f"{round(c['acceptance_rate'] * 100)}% of referrals accepted",
        "availability": "next slot in " + (f"{nxt / 24:.0f} days" if nxt is not None else "n/a"),
    }
    components = [{"name": n, "value": round(comp[n], 3), "weight": weights[n], "note": notes[n]} for n in weights]
    score = round(sum(comp[n] * weights[n] for n in weights), 4)
    return {"score": score, "components": components}


def rank(patient: dict, candidates: list[dict], weights: dict, sla_hours: float) -> list[dict]:
    if not candidates: return []
    avg_wait = sum(c["est_wait_days"] for c in candidates) / len(candidates)
    out = []
    for c in candidates:
        s = score_provider(c, patient, weights, sla_hours, avg_wait)
        best = max(s["components"], key=lambda x: x["value"] * x["weight"])
        worst = min(s["components"], key=lambda x: x["value"] * x["weight"] - x["weight"])
        s["summary"] = f"Strongest: {best['name'].replace('_', ' ')} ({best['note']}); weakest: {worst['name'].replace('_', ' ')} ({worst['note']})"
        out.append({**c, "explanation": s})
    out.sort(key=lambda o: (-o["explanation"]["score"], o["org_id"]))
    for i, o in enumerate(out, 1): o["rank"] = i
    return out
