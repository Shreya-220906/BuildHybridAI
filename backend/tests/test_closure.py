def test_closure_guard_and_evidence(api):
    r = api.sim("/scenario", {"name": "ravi"}).json()
    cid = r["case"]["id"]
    chk = api.get("dr_arun", f"/cases/{cid}/closure-check").json()
    assert chk["can_close"] is False and chk["missing"]
    res = api.post("dr_arun", f"/cases/{cid}/close", {"closure_type": "CLOSED_COMPLETED", "evidence": ["TREATMENT_STARTED"], "note": "trying"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "CLOSURE_BLOCKED" and res.json()["error"]["details"]["missing_evidence"]
