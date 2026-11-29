"""Live end-to-end smoke test over HTTP: screening -> closure. Works against local or deployed API.
Usage: python scripts/smoke_demo.py http://localhost:8000     (needs DEMO_MODE=true on the server; resets demo data!)"""
import sys, httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/") + "/api/v1"
c = httpx.Client(timeout=60)
ok_n = 0


def check(cond, msg):
    global ok_n
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: sys.exit(1)
    ok_n += 1


def login(p):
    r = c.post(BASE + "/sim/persona-login", json={"persona": p}).json()
    return {"Authorization": "Bearer " + r["access_token"]}, r["user"]


H = {k: login(k) for k in ("admin_priya", "worker_selvi", "dr_arun", "dr_kavya", "dr_ramesh", "ravi", "coord_meena")}
h = lambda k: H[k][0]  # noqa
call = lambda m, who, path, **kw: c.request(m, BASE + path, headers=h(who), **kw)  # noqa
check(c.get(BASE + "/health").json()["status"] == "ok", "health")
check(call("POST", "admin_priya", "/sim/reset").status_code == 200, "demo reset (admin)")
H = {k: login(k) for k in H}
check(c.post(BASE + "/sim/reset").status_code == 401, "reset without token rejected")
r = call("POST", "worker_selvi", "/sim/scenario", json={"name": "ravi"}).json(); cid = r["case"]["id"]
check(r["case"]["actionability"] == "PRIORITY" and r["case"]["owner"]["full_name"].startswith("Dr. Arun"), "worker screens Ravi HbA1c 9.4 -> PRIORITY, owner auto-assigned")
out = call("GET", "ravi", f"/sim/outbox?patient_id={H['ravi'][1]['patient_id']}").json()
check(out and out[0]["language"] == "ta", "Tamil SMS in (simulated) outbox")
d = call("GET", "ravi", f"/cases/{cid}").json()
d = call("POST", "ravi", f"/notifications/{d['notifications'][0]['id']}/acknowledge", json={"understood": True, "comprehension_answer": "VISIT_DOCTOR"}).json()
check(d["status"] == "CONSULTATION_PENDING", "patient acknowledges -> consult pending")
cons = next(x for x in call("GET", "dr_arun", "/consultations/inbox").json() if x["case_id"] == cid)
d = call("POST", "dr_arun", f"/consultations/{cons['id']}/complete", json={"summary": "s", "advice": "a", "outcome": "NEEDS_CONFIRMATORY_TEST"}).json()
d = call("POST", "dr_arun", f"/tests/{d['tests'][0]['id']}/result", json={"result_values": {}, "result_interpretation": "ABNORMAL"}).json()
check(d["status"] == "CONFIRMATORY_TEST_DONE", "consult -> test -> abnormal result")
opts = call("GET", "dr_arun", f"/cases/{cid}/provider-options").json()
check("Hospital A" not in opts[0]["org_name"], "matcher ranks congested Hospital A below Hospital B")
d = call("POST", "dr_arun", f"/cases/{cid}/referrals", json={"to_org_id": opts[0]["org_id"], "specialty_required": "ENDOCRINOLOGY", "matched_by_ai": True}).json()
d = call("POST", "dr_ramesh", f"/referrals/{d['referrals'][0]['id']}/reject", json={"reason_code": "NO_CAPACITY"}).json()
check(d["referrals"][0]["status"] == "REJECTED", "specialist rejects -> REJECTED")
alts = call("POST", "dr_arun", f"/referrals/{d['referrals'][0]['id']}/rematch", json={}).json()
a = next(o for o in alts if "Hospital A" in o["org_name"])
d = call("POST", "dr_arun", f"/cases/{cid}/referrals", json={"to_org_id": a["org_id"], "specialty_required": "ENDOCRINOLOGY"}).json()
d = call("POST", "dr_kavya", f"/referrals/{d['referrals'][-1]['id']}/accept", json={}).json()
check(d["status"] == "REFERRAL_ACCEPTED", "re-match -> accepted")
sl = next(s for s in call("GET", "ravi", f"/cases/{cid}/slots").json() if not s["is_evening"] and s["mode"] == "IN_PERSON")
check(call("POST", "ravi", f"/cases/{cid}/appointments", json={"slot_id": sl["id"]}).json()["status"] == "APPOINTMENT_BOOKED", "patient books slot")
check(call("POST", "dr_arun", f"/cases/{cid}/appointments", json={"slot_id": sl["id"]}).status_code == 409, "double booking -> 409 SLOT_TAKEN")
call("POST", "admin_priya", "/sim/advance", json={"hours": 336})
check(call("GET", "ravi", f"/cases/{cid}").json()["status"] == "RECOVERY_IN_PROGRESS", "+14 days -> missed -> recovery")
rep = call("POST", "worker_selvi", "/sim/patient-reply", json={"case_id": cid, "text": "3", "language": "ta"}).json()
check(rep["recommendation"]["type"] == "EVENING_SLOT_OFFER", "barrier 'work timing' -> AI recommends evening slot")
ev = call("GET", "ravi", f"/cases/{cid}/slots?evening_only=true").json()
check(call("POST", "ravi", f"/cases/{cid}/appointments", json={"slot_id": ev[0]["id"]}).json()["status"] == "APPOINTMENT_BOOKED", "patient rebooks evening slot")
bad = call("POST", "dr_kavya", f"/cases/{cid}/close", json={"closure_type": "CLOSED_COMPLETED", "evidence": [], "note": "x"})
check(bad.status_code == 409 and bad.json()["error"]["code"] == "CLOSURE_BLOCKED", "close without evidence -> CLOSURE_BLOCKED")
call("POST", "admin_priya", "/sim/advance", json={"hours": 240})
d = call("POST", "dr_kavya", f"/cases/{cid}/close", json={"closure_type": "CLOSED_COMPLETED", "evidence": [], "note": "verified"}).json()
check(d["status"] == "CLOSED_COMPLETED", "attended + treatment started -> closed with evidence")
f = call("POST", "worker_selvi", "/sim/scenario", json={"name": "farid"}).json()
al = call("GET", "dr_arun", "/alerts?alert_type=URGENT_RESULT").json()["items"]
check(any(a["case_number"] == f["case"]["case_number"] and a["severity"] == "CRITICAL" for a in al), "Farid BP 186/122 -> CRITICAL alert (rules only)")
for p in ("summary", "funnel", "delays", "dropoff-reasons", "bottlenecks", "interventions", "fairness", "evaluation"):
    check(call("GET", "admin_priya", f"/analytics/{p}").status_code == 200, f"analytics/{p}")
print(f"\nALL {ok_n} SMOKE CHECKS PASSED against {BASE}")
