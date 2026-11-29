from app.db import session as S
from app.db.seed.seed import seed_persona_cases

PATIENT = {"full_name": "Anbu Selvan", "email": "anbu@example.com", "password": "secret123", "phone": "9876543210", "sex": "M",
           "date_of_birth": "1990-05-01", "village_or_area": "Kolli", "district": "Namakkal", "preferred_language": "ta", "preferred_channel": "SMS"}


def scen(api, name): return api.sim("/scenario", {"name": name}).json()


def anon(client, path, body): return client.post("/api/v1" + path, json=body)


def test_register_patient_logs_in_and_sees_dashboard(client, api):
    r = anon(client, "/auth/register", PATIENT); assert r.status_code == 201, r.text
    d = r.json(); assert d["user"]["role"] == "PATIENT" and d["user"]["patient_id"]
    h = {"Authorization": "Bearer " + d["access_token"]}
    assert client.get("/api/v1/cases/my-patient-cases", headers=h).json() == []
    assert client.get(f"/api/v1/patients/{d['user']['patient_id']}", headers=h).status_code == 200
    ok = client.post("/api/v1/auth/login", json={"email": "ANBU@example.com", "password": "secret123"}); assert ok.status_code == 200


def test_register_validation(client):
    assert anon(client, "/auth/register", {**PATIENT, "password": "short"}).status_code == 400
    assert anon(client, "/auth/register", {**PATIENT, "password": "onlyletters"}).status_code == 400
    assert anon(client, "/auth/register", {**PATIENT, "email": "nope"}).status_code == 400
    assert anon(client, "/auth/register", {**PATIENT, "phone": "12"}).status_code == 400
    assert anon(client, "/auth/register", {**PATIENT, "date_of_birth": "2999-01-01"}).status_code == 400
    assert anon(client, "/auth/register", {**PATIENT, "sex": "X"}).status_code == 400
    assert anon(client, "/auth/register", PATIENT).status_code == 201
    dup = anon(client, "/auth/register", PATIENT); assert dup.status_code == 409 and dup.json()["error"]["code"] == "EMAIL_TAKEN"
    assert anon(client, "/auth/register", {**PATIENT, "email": "meena@s2c.demo"}).status_code == 409


def test_admin_creates_staff_only(api, client):
    orgs = api.get("admin_priya", "/organizations").json(); phc = next(o for o in orgs if o["org_type"] == "PRIMARY_CARE")
    body = {"full_name": "Dr. Test Doc", "email": "testdoc@s2c.demo", "password": "doctor123", "role": "CLINICIAN", "org_id": phc["id"], "specialty": "GENERAL_PHYSICIAN"}
    assert api.post("worker_selvi", "/users", body).status_code == 403
    assert api.post("ravi", "/users", body).status_code == 403
    assert api.post("admin_priya", "/users", {**body, "specialty": None}).status_code == 400
    assert api.post("admin_priya", "/users", {**body, "org_id": None}).status_code == 400
    assert api.post("admin_priya", "/users", {**body, "role": "PATIENT"}).status_code == 400
    r = api.post("admin_priya", "/users", body); assert r.status_code == 201 and r.json()["role"] == "CLINICIAN"
    assert client.post("/api/v1/auth/login", json={"email": "testdoc@s2c.demo", "password": "doctor123"}).status_code == 200
    assert api.post("admin_priya", "/users", body).status_code == 409


def test_starter_cases_make_every_patient_dashboard_non_empty(api):
    db = S.SessionLocal()
    try: seed_persona_cases(db)
    finally: db.close()
    want = {"ravi": "DIABETES", "lakshmi": "CERVICAL_CANCER", "farid": "HYPERTENSION"}
    for who, prog in want.items():
        cases = api.get(who, "/cases/my-patient-cases").json()
        assert [c["program_code"] for c in cases] == [prog]
        cid = cases[0]["id"]
        assert api.get(who, f"/cases/{cid}").status_code == 200
        assert api.get(who, f"/cases/{cid}/explain", params={"language": "en"}).status_code == 200
        pid = api.login(who)["patient_id"]
        assert api.get(who, f"/patients/{pid}/journey").status_code == 200


def test_accept_recovery_retires_suggestion(api):
    c = scen(api, "ravi")["case"]; cid = c["id"]
    api.post("ravi", f"/cases/{cid}/barriers", {"category": "WORK_TIMING"})
    d = api.get("coord_meena", f"/cases/{cid}").json(); rec = d["recommended_intervention"]; assert rec
    r = api.post("coord_meena", f"/cases/{cid}/interventions", {"type": rec["type"], "channel": rec["channel"], "accepted_recommendation": True}); assert r.status_code == 200
    d = api.get("coord_meena", f"/cases/{cid}").json()
    assert d["recommended_intervention"] is None
    assert any(i["type"] == rec["type"] and i["status"] == "PLANNED" for i in d["interventions"])
    assert any(e["event_type"] == "INTERVENTION_ACCEPTED" for e in d["timeline"])
    again = api.post("coord_meena", f"/cases/{cid}/interventions", {"type": rec["type"], "channel": rec["channel"], "accepted_recommendation": True}); assert again.status_code == 200
    assert len([i for i in api.get("coord_meena", f"/cases/{cid}").json()["interventions"] if i["type"] == rec["type"] and i["status"] == "PLANNED"]) == 1


def test_resolve_alert_is_idempotent(api):
    c = scen(api, "farid")["case"]; cid = c["id"]
    al = [a for a in api.get("admin_priya", "/alerts", params={"status": "OPEN"}).json()["items"] if a["case_id"] == cid]; assert al
    aid = al[0]["id"]
    assert api.post("admin_priya", f"/alerts/{aid}/resolve", {}).json()["status"] == "RESOLVED"
    assert api.post("admin_priya", f"/alerts/{aid}/resolve", {}).json()["status"] == "RESOLVED"
    ev = [e for e in api.get("admin_priya", f"/cases/{cid}").json()["timeline"] if e["event_type"] == "ALERT_RESOLVED"]
    assert len(ev) == 1


def test_provider_options_carry_condition_and_specialty(api):
    c = scen(api, "ravi")["case"]
    opts = api.get("coord_meena", f"/cases/{c['id']}/provider-options").json(); assert opts
    for o in opts:
        assert o["specialty"] == "ENDOCRINOLOGY" and o["condition_code"] == "DIABETES" and o["condition"] and o["condition_detail"]
    rej = api.get("coord_meena", f"/cases/{c['id']}").json()
    assert rej["referrals"] == []
