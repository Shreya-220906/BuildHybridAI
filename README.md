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
Docker alternative: copy `.env.example` to `.env`, fill Firebase values, then run `docker compose up --build` (frontend on :5173, backend on :8000; SQLite persists in a named Docker volume).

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

## Prerequisites

- Node.js **24.12 or newer** is recommended/required by the current Firebase dependencies.
- Python 3.11+ for the backend.
- Docker Desktop with Docker Compose for the Docker option.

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


## Deployment-ready package notes

This archive has deployment templates added while preserving the application source, including `frontend/src/lib/firebase.ts` and `frontend/src/main.tsx`.

- Added `.env.example` templates at project, frontend, and backend levels. Copy the appropriate template to `.env` or `.env.local` and fill in your Firebase project values.
- Added the Apache License 2.0 file.
- Updated ignore rules to exclude environment files, local databases, generated build output, dependencies, and runtime cache from Git.
- Updated frontend Docker build arguments so Vite receives Firebase and App Check site-key configuration at build time.
- Updated Compose to run both frontend and backend locally.
- This package is prepared for deployment, but it has **not been deployed** to Render, Vercel, or GitHub from this environment.

### Local Docker deployment

1. In the project root, copy `.env.example` to `.env`.
2. Fill all Firebase and reCAPTCHA Enterprise values in `.env` (Firebase web API key is public-facing configuration; restrict it by referrer in Google/Firebase settings).
3. Ensure `JWT_SECRET` is a long random string (32+ characters for non-demo mode; demo mode is set for this sample deployment).
4. Run `docker compose up --build`.
5. Open the frontend at `http://localhost:5173`; backend health at `http://localhost:8000/api/v1/health`.
6. Stop containers with `docker compose down`.

### GitHub public repository hygiene

- Do not upload `.env`, `.env.local`, or any environment file with filled values.
- Do not upload databases, WAL/SHM files, `node_modules`, or `dist` output.
- Use `.env.example` files only; templates contain blank Firebase fields and a placeholder JWT value.
- This app is a demo with synthetic data and simulated notifications. Do not use real patient information.
- Before making the repository public, inspect `git status` and the staged file list; confirm no credentials, debug tokens, database records, or personal/health data are included.

### Render backend + Vercel frontend

1. Create a public GitHub repository and push the project root (`s2c/`).
2. In Render, create a Blueprint from the repository and select the existing `render.yaml`; set `CORS_ORIGINS` to the deployed Vercel URL. Keep `DEMO_MODE=true` for the demo. The generated JWT secret is configured by the Blueprint.
3. In Vercel, import the same repository and set Root Directory to `frontend`. Set the frontend environment variables from `frontend/.env.example`, with `VITE_API_BASE_URL` set to the Render service base URL (without `/api/v1`) and `VITE_USE_MOCKS=false`.
4. Add the Vercel domain to the Firebase App Check / reCAPTCHA Enterprise allowed domains. Review App Check enforcement and API-key HTTP-referrer restrictions in Firebase/Google Cloud.
5. After deployment, test `/api/v1/health`, sign-in using demo persona buttons, patient/clinician AI explanation flows, and browser console/network errors.
6. Verify both inference paths on supported Chrome hardware and when on-device inference is unavailable. On-device model availability is browser/device-dependent.

### Firebase production safety note

The existing Firebase integration files are intentionally preserved as requested. The frontend currently contains development App Check debug-token mode gated by `import.meta.env.DEV`; there is no literal debug token value in the source. Confirm that debug-token mode is not used in production, revoke any previously registered debug tokens in Firebase, and verify the live site with a normal browser. Also review the two App Check initialization locations before release; do not deploy until runtime verification confirms there is no duplicate-initialization error.

### Local verification notes (deployment-preparation package)

- `docker-compose.yml` is YAML-validated. Docker image builds and container health checks still need to be run on a machine with Docker installed.
- The Docker backend uses a named `screen2care_db` volume at `/data` so the SQLite demo database persists across container restarts. `docker compose down -v` removes that persisted volume.
- The current Firebase/reCAPTCHA configuration values must be supplied in the root `.env` before building the frontend container. Empty Firebase values are only placeholders and will cause the app's Firebase initialization checks to fail at runtime.
- Frontend dependencies currently require Node.js 24.12+ according to the Firebase package engine metadata; use a matching Node version if installing/building outside Docker.
- This environment could not complete `npm ci` (timed out) and could not install Python dependencies (network/DNS unavailable), so frontend build, backend tests, and Docker execution were not re-run as part of this preparation.
