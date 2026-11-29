import json


def scen(api, name): return api.sim("/scenario", {"name": name}).json()


def screen(api, who, pid, prog, raw, key=None):
    return api.post(who, "/screenings", {"patient_id": pid, "program_code": prog, "raw_values": raw}, headers={"Idempotency-Key": key} if key else {})


def pid(api, who): return api.login(who)["patient_id"]


def test_1_normal_closed(api):
    api.login("worker_selvi"); r = screen(api, "worker_selvi", pid(api, "ravi"), "DIABETES", {"test_type": "HBA1C", "hba1c": 5.6}).json()
    assert r["case"]["status"] == "CLOSED_NOT_ACTIONABLE" and r["case"]["owner"] is None


def test_2_priority_owner_language(api):
    r = scen(api, "ravi"); c = r["case"]
    assert c["actionability"] == "PRIORITY" and c["owner"]["full_name"].startswith("Dr. Arun") and c["status"] == "PATIENT_NOTIFIED"
    out = api.sim("/outbox", method="get", params={"patient_id": c["patient"]["id"]}).json()
    assert out and out[0]["language"] == "ta" and "நீரிழிவு" in out[0]["rendered_text"]


def test_3_urgent_alert(api):
    c = scen(api, "farid")["case"]
    assert c["is_urgent"] and c["actionability"] == "URGENT"
    al = api.get("dr_arun", "/alerts", params={"alert_type": "URGENT_RESULT"}).json()["items"]
    assert any(a["case_number"] == c["case_number"] and a["severity"] == "CRITICAL" for a in al)


def test_4_no_ack_overdue(api):
    c = scen(api, "ravi")["case"]
    api.sim("/advance", {"hours": 25})
    al = api.get("coord_meena", "/alerts", params={"alert_type": "OVERDUE_STEP", "page_size": 200}).json()["items"]
    assert any(a["case_number"] == c["case_number"] for a in al)
    ivs = api.get("dr_arun", f"/cases/{c['id']}/interventions").json()
    assert any(i["status"] == "PLANNED" for i in ivs)


def test_9_patient_isolation(api):
    c = scen(api, "ravi")["case"]
    assert api.get("lakshmi", f"/cases/{c['id']}").status_code == 403
    d = api.get("ravi", f"/cases/{c['id']}").json()
    assert d["risk"]["score"] is None and d["alerts"] == [] and d["recommended_intervention"] is None


def test_10_idempotency(api):
    p = pid(api, "ravi")
    a = screen(api, "worker_selvi", p, "DIABETES", {"test_type": "HBA1C", "hba1c": 9.4}, "k1").json()
    b = screen(api, "worker_selvi", p, "DIABETES", {"test_type": "HBA1C", "hba1c": 9.4}, "k1").json()
    assert a["screening"]["id"] == b["screening"]["id"]
    n = api.get("admin_priya", "/cases", params={"q": "Ravi"}).json()["total"]
    assert n == 1


def test_preview(api):
    r = api.get("worker_selvi", "/screenings/preview", params={"program_code": "DIABETES", "raw_values": json.dumps({"test_type": "HBA1C", "hba1c": 9.4})}).json()
    assert r["actionability"] == "PRIORITY" and "D_PRIORITY_1" in r["reasons"][0]


def test_full_demo_loop(api):
    c = scen(api, "ravi")["case"]; cid = c["id"]
    # patient acknowledges (understanding check) -> auto consult
    d = api.get("ravi", f"/cases/{cid}").json()
    nid = d["notifications"][0]["id"]
    d = api.post("ravi", f"/notifications/{nid}/acknowledge", {"understood": True, "comprehension_answer": "VISIT_DOCTOR"}).json()
    assert d["status"] == "CONSULTATION_PENDING"
    ex = api.get("ravi", f"/cases/{cid}/explain", params={"language": "ta"}).json()
    assert ex["text"] and ex["comprehension"]["options"]
    # doctor completes consult -> test
    inbox = api.get("dr_arun", "/consultations/inbox").json()
    cons = next(x for x in inbox if x["case_id"] == cid)
    d = api.post("dr_arun", f"/consultations/{cons['id']}/complete", {"summary": "s", "advice": "a", "outcome": "NEEDS_CONFIRMATORY_TEST"}).json()
    assert d["status"] == "CONFIRMATORY_TEST_PENDING"
    d = api.post("dr_arun", f"/tests/{d['tests'][0]['id']}/result", {"result_values": {"hba1c": 9.1}, "result_interpretation": "ABNORMAL"}).json()
    assert d["status"] == "CONFIRMATORY_TEST_DONE"
    # provider options: A closest but congested, B ranks first
    opts = api.get("dr_arun", f"/cases/{cid}/provider-options").json()
    names = [o["org_name"] for o in opts]
    assert "Hospital A" in names[1] or "Hospital A" in names[0]
    top = opts[0]
    assert "Hospital A" not in top["org_name"] and top["explanation"]["components"]
    a_opt = next(o for o in opts if "Hospital A" in o["org_name"])
    assert a_opt["distance_km"] < top["distance_km"]
    d = api.post("dr_arun", f"/cases/{cid}/referrals", {"to_org_id": top["org_id"], "specialty_required": "ENDOCRINOLOGY_OR_PHYSICIAN", "urgency": "ROUTINE", "matched_by_ai": True, "reason": "r", "clinical_summary": "c"}).json()
    assert d["status"] == "REFERRAL_PENDING"
    ref = d["referrals"][0]
    # specialist at top org rejects
    rej_user = {"Salem Government Hospital (Hospital B)": "dr_ramesh"}.get(top["org_name"], "dr_ramesh")
    d = api.post(rej_user, f"/referrals/{ref['id']}/reject", {"reason_code": "NO_CAPACITY", "reason_text": "full"}).json()
    assert d["referrals"][0]["status"] == "REJECTED"
    assert any(a["alert_type"] == "REFERRAL_REJECTED" for a in api.get("dr_arun", f"/cases/{cid}").json()["alerts"])
    alts = api.post("dr_arun", f"/referrals/{ref['id']}/rematch", {}).json()
    assert alts and all(o["org_id"] != top["org_id"] for o in alts)
    d = api.post("dr_arun", f"/cases/{cid}/referrals", {"to_org_id": next(o for o in alts if "Hospital A" in o["org_name"])["org_id"], "specialty_required": "ENDOCRINOLOGY"}).json()
    ref2 = d["referrals"][-1]
    d = api.post("dr_kavya", f"/referrals/{ref2['id']}/accept", {}).json()
    assert d["status"] == "REFERRAL_ACCEPTED" and d["owner"]["full_name"].startswith("Dr. Kavya")
    # patient books a morning slot
    slots = api.get("ravi", f"/cases/{cid}/slots").json()
    morning = next(s for s in slots if not s["is_evening"] and s["mode"] == "IN_PERSON")
    d = api.post("ravi", f"/cases/{cid}/appointments", {"slot_id": morning["id"], "appointment_type": "SPECIALIST_CONSULT"}).json()
    assert d["status"] == "APPOINTMENT_BOOKED"
    # slot double booking (6)
    r2 = api.post("lakshmi", f"/cases/{cid}/appointments", {"slot_id": morning["id"]})
    assert r2.status_code == 403
    r3 = api.post("dr_arun", f"/cases/{cid}/appointments", {"slot_id": morning["id"]})
    assert r3.status_code in (409,)
    # time passes -> missed
    api.sim("/advance", {"hours": 24 * 14})
    d = api.get("ravi", f"/cases/{cid}").json()
    assert d["status"] == "RECOVERY_IN_PROGRESS"
    rep = api.sim("/patient-reply", {"case_id": cid, "text": "3", "language": "ta"}).json()
    assert rep["inferred"]["category"] == "WORK_TIMING" and rep["recommendation"]["type"] == "EVENING_SLOT_OFFER"
    ev = [s for s in api.get("ravi", f"/cases/{cid}/slots", params={"evening_only": True}).json()]
    assert ev
    d = api.post("ravi", f"/cases/{cid}/appointments", {"slot_id": ev[0]["id"]}).json()
    assert d["status"] == "APPOINTMENT_BOOKED"
    api.sim("/advance", {"hours": 24 * 10})
    d = api.get("dr_kavya", f"/cases/{cid}").json()
    assert d["status"] == "TREATMENT_OR_SURVEILLANCE_STARTED"
    chk = api.get("dr_kavya", f"/cases/{cid}/closure-check").json(); assert chk["can_close"]
    d = api.post("dr_kavya", f"/cases/{cid}/close", {"closure_type": "CLOSED_COMPLETED", "evidence": [], "note": "done"}).json()
    assert d["status"] == "CLOSED_COMPLETED" and d["closure"]["closed_by"].startswith("Dr. Kavya")


def test_analytics_endpoints(api):
    for p in ("summary", "funnel", "delays", "dropoff-reasons", "bottlenecks", "interventions", "fairness", "evaluation"):
        r = api.get("admin_priya", f"/analytics/{p}"); assert r.status_code == 200, (p, r.text)
    b = api.get("admin_priya", "/analytics/bottlenecks").json()
    assert any(x["severity"] == "HIGH" and "Hospital A" in x["org_name"] for x in b["providers"])
    assert api.get("ravi", "/analytics/summary").status_code == 403


def test_summary_rates_are_fractions_and_eval_keys(api):
    s = api.get("admin_priya", "/analytics/summary").json()
    assert 0 <= s["closure_rate"] <= 1 and 0 <= s["appointment_completion_rate"] <= 1 and 0 <= s["referral_completion_rate"] <= 1
    ev = api.get("admin_priya", "/analytics/evaluation").json()
    for arm in ("baseline", "with_screen2care"):
        for k in ("closure_rate", "appointment_completion", "notified_in_sla_pct", "unresolved_actionable_pct", "median_days_to_care"): assert k in ev[arm]
    assert ev["with_screen2care"]["closure_rate"] > ev["baseline"]["closure_rate"]


def test_outbox_without_patient_id_and_token_survives_reset(api, client):
    api.sim("/scenario", {"name": "ravi"})
    assert len(api.get("dr_arun", "/sim/outbox").json()) > 0                     # staff: recent messages
    assert api.get("ravi", "/sim/outbox").status_code == 200                      # patient: own only
    hdr = api._u("ravi"); assert client.get("/api/v1/auth/me", headers=hdr).status_code == 200
    assert api.sim("/reset").status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 200          # deterministic ids: token still valid
