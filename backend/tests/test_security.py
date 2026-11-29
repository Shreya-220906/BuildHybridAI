def test_destructive_demo_endpoints_need_admin(api, client):
    assert client.post("/api/v1/sim/reset").status_code == 401
    assert client.post("/api/v1/sim/advance", json={"hours": 1}).status_code == 401
    api.login("dr_arun")
    assert api.post("dr_arun", "/sim/reset").status_code == 403
    assert api.post("ravi", "/sim/advance", {"hours": 1}).status_code == 403
    assert client.get("/api/v1/sim/outbox", params={"patient_id": "x"}).status_code == 401


def test_patient_cannot_read_other_outbox(api):
    r = api.sim("/scenario", {"name": "ravi"}).json()
    other = api.login("lakshmi")["patient_id"]
    assert api.get("lakshmi", "/sim/outbox", params={"patient_id": r["case"]["patient"]["id"]}).status_code == 403
    assert api.get("lakshmi", "/sim/outbox", params={"patient_id": other}).status_code == 200


def test_bad_token_rejected(client):
    assert client.get("/api/v1/cases", headers={"Authorization": "Bearer nope"}).status_code == 401
