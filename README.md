# Screen2Care – integrated project (backend + frontend)
Simulated notifications only (no real SMS). Synthetic data. Thresholds are demo values pending clinical validation.

## Status (honest)
- Backend: 33/33 pytest tests pass; 26-step live HTTP smoke test passes.
- Frontend: typechecks and builds with mocks OFF. **No browser was available, so I could NOT click through the UI.** Integration is verified at the API level: 16 checks through the frontend's real HTTP client + a response-shape diff against the frontend's own mock handlers (see TEST_REPORT.md). Do one manual click-through of the 7-minute demo before presenting.
- Deployment: Render/Vercel configs written but **not deployed by me**.

## Run locally (backend)
```
cd backend
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env      # keep DEMO_MODE=true locally; JWT_SECRET may stay as-is only in demo mode
uvicorn app.main:app --reload --port 8000                  # first boot seeds ~5 s; open http://localhost:8000/docs
pytest -q                                                  # 33 tests, ~75 s
python scripts/smoke_demo.py http://localhost:8000         # live end-to-end check (RESETS demo data)
```
Personas, password `demo1234`: selvi (worker) · arun (clinician) · kavya / ramesh / nisha / vikram (specialists) · meena (coordinator) · priya (admin) · ravi / lakshmi / farid (patients) `@s2c.demo`.
Docker alternative: `docker compose up --build` (backend on :8000).

## Deploy
**1. Backend → Render**
1. Push this folder to a GitHub repo.
2. Render → New → Blueprint → select the repo (uses `render.yaml`). It generates a strong `JWT_SECRET`.
3. When prompted for `CORS_ORIGINS`, enter your future Vercel URL (you can edit it later in Environment).
4. Wait for deploy, then open `https://<service>.onrender.com/api/v1/health` → `{"status":"ok","demo_mode":true,...}`.
Notes: free tier sleeps when idle (first request ~30-60 s) and its disk is ephemeral, so data reseeds on each restart. For a judged demo, open the URL a few minutes before. For persistent data use a paid disk or Postgres (not tested).
**2. Frontend → Vercel**
1. Vercel → Add New Project → import repo → **Root Directory: `frontend`** (framework Vite; `vercel.json` handles SPA routing).
2. Environment Variables: `VITE_API_BASE_URL=https://<service>.onrender.com` (no `/api/v1`), `VITE_USE_MOCKS=false`.
3. Deploy, then copy the Vercel URL into Render `CORS_ORIGINS` (or rely on the `*.vercel.app` regex already set) and redeploy the API if you changed it.
**3. Check:** `python backend/scripts/smoke_demo.py https://<service>.onrender.com` (needs DEMO_MODE=true; resets demo data). Then click through the demo script in the UI.
**Going non-demo:** set `DEMO_MODE=false` and a 32+ char `JWT_SECRET` (the app refuses to start otherwise). That disables all `/sim/*` endpoints including persona login.

## Run locally (frontend)
```
cd frontend
npm ci
cp .env.example .env          # VITE_USE_MOCKS=false, VITE_API_BASE_URL=http://localhost:8000
npm run dev                   # http://localhost:5173  (backend must be running on :8000)
```
Log in with a Demo persona button. The 🧪 Demo panel (bottom-right) advances the simulated clock and resets data. The SMS outbox is clearly **simulated**.
Optional checks (backend running, they reset demo data): `npm run test:integration` and `npm run test:contract` (set `VITE_API_BASE_URL`).

## What I changed in the frontend (minimal)
1. `src/api/client.ts`: admin token for `/sim/reset` and `/sim/advance` (backend protects them). 2. `.env` / `.env.example`: mocks off. 3. `vercel.json`, `scripts/*` (tests), two npm scripts. No UI/pages were rewritten.
## What I changed in the backend for the frontend
Summary rates as 0–1 fractions; evaluation keys the EvaluationPage reads; `/sim/outbox` works without `patient_id`; deterministic ids so a demo reset does not log the user out. Other response differences are in `FRONTEND_HANDOFF.md`.

## Layout
`backend/` API + tests + scripts · `contracts/` openapi.json + enums.json · `frontend/` React app (mocks off) · `render.yaml` · `docker-compose.yml` · datasets are in the separate `screen2care-datasets.zip`.
