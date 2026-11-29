import os, tempfile
_d = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite:///{_d}/test.db", SCHEDULER_ENABLED="false", AUTO_SEED="true", DEMO_MODE="true", SEED_PERSONA_CASES="false")
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def admin_headers(client):
    t = client.post("/api/v1/sim/persona-login", json={"persona": "admin_priya"}).json()["access_token"]
    return {"Authorization": "Bearer " + t}


@pytest.fixture(autouse=True)
def _reset(client):
    assert client.post("/api/v1/sim/reset", headers=admin_headers(client)).status_code == 200
    yield


class Api:
    def __init__(self, c): self.c, self.tok = c, {}
    def login(self, who):
        r = self.c.post("/api/v1/sim/persona-login", json={"persona": who}).json()
        self.tok[who] = {"Authorization": "Bearer " + r["access_token"]}; return r["user"]
    def _u(self, who):
        if who not in self.tok: self.login(who)
        return self.tok[who]
    def sim(self, path, json=None, method="post", **kw):
        h = self._u("admin_priya")
        return (self.c.post if method == "post" else self.c.get)("/api/v1/sim" + path, headers=h, **({"json": json or {}} if method == "post" else kw))
    def get(self, who, path, **kw): return self.c.get("/api/v1" + path, headers=self._u(who), **kw)
    def post(self, who, path, json=None, **kw): return self.c.post("/api/v1" + path, headers={**self._u(who), **kw.pop("headers", {})}, json=json or {}, **kw)


@pytest.fixture
def api(client): return Api(client)
