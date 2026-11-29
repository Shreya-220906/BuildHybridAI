from app.ai import provider_matcher as pm


def cand(i, d, w, tier, acc=.9, nxt=48):
    return {"org_id": i, "org_name": i, "org_type": "HOSPITAL", "distance_km": d, "est_wait_days": w, "cost_tier": tier, "est_cost_inr": 50, "languages": ["ta"], "next_slot": None, "next_slot_hours": nxt, "acceptance_rate": acc}


def test_ranking_stable_and_weights():
    cs = [cand("A", 18, 11.5, 1, .45, 216), cand("B", 32, 2.5, 1, .92, 24)]
    w = pm.weights_for("ROUTINE")
    a = pm.rank({"language": "ta"}, cs, w, 168); b = pm.rank({"language": "ta"}, list(reversed(cs)), w, 168)
    assert [x["org_id"] for x in a] == [x["org_id"] for x in b] == ["B", "A"]
    assert abs(sum(w.values()) - 1) < 1e-6
    assert pm.weights_for("ROUTINE", "COST")["cost"] > w["cost"]
