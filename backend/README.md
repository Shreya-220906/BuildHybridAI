# Screen2Care backend
```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
uvicorn app.main:app --reload --port 8000     # auto-seeds on first boot (~5 s)
pytest -q                                      # 33 tests (full demo loop included)
```
Docs: http://localhost:8000/docs · Personas (password `demo1234`): selvi, arun, kavya, ramesh, nisha, vikram, meena, priya, ravi, lakshmi, farid @s2c.demo
Demo helpers: `POST /api/v1/sim/{reset,advance,persona-login,patient-reply,scenario}`, `GET /api/v1/sim/outbox?patient_id=`.
