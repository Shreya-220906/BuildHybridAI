# Test report (run 2026-11-21 in the build sandbox)
Environment: fresh virtualenv from `requirements-dev.txt`; Python 3.12.3; FastAPI 0.165, SQLAlchemy 2.1.9, Pydantic 2.14, PyJWT 2.15, bcrypt 5.0, numpy 2.5.

## 1. Automated tests – `pytest -q tests` → **33 passed, 0 failed** (~71 s)
- test_state_machine (4): every status has rules; closed states terminal; happy path allowed; illegal moves rejected.
- test_interpretation (13): HbA1c 6.4/6.5/8.9/9.0/11.9/12.0; BP 139/89, 140/90, 160/100, 180/120, 186/122; cervical; symptom rule; validation errors.
- test_matcher (1): stable ordering, weights sum to 1, cost-barrier shift.
- test_closure (1): close without evidence → 409 CLOSURE_BLOCKED with missing_evidence.
- test_security (3): reset/advance need admin (401/403); patient cannot read another patient's outbox; bad token → 401.
- test_api_core_loop (11, incl. summary-fraction/evaluation-key and outbox/token-after-reset tests): normal→auto-closed; PRIORITY owner+Tamil SMS; URGENT CRITICAL alert; no-ack → OVERDUE alert + planned intervention; patient isolation (403, no staff fields); idempotency; live preview; **full demo loop** (ack → consult → test → provider ranking → reject → re-match → accept → book → double-book 409 → missed → barrier → evening rebook → attended → close); all 8 analytics endpoints + Hospital A flagged HIGH bottleneck.
(Fixed during this run: one regression I introduced in the outbox endpoint while securing it; JWT dev secret lengthened.)

## 2. Live HTTP smoke test (real uvicorn, scheduler on) – `scripts/smoke_demo.py` → **26/26 checks passed**
Covers the screening-to-closure workflow over HTTP, secured reset, Farid urgent alert and analytics.
## 3. Other verified checks
- Startup guard: `DEMO_MODE=false` + short secret → app refuses to start. ✔
- CORS preflight: `https://*.vercel.app` origin allowed incl. `Idempotency-Key` header; unknown origin → 400. ✔
- Persistence: restart on the same SQLite file kept data (402 cases, simulated clock) with no reseed. ✔
- Fresh-venv install from requirements.txt works. ✔

## 4. Frontend integration (verified at API level, NOT through a browser)
- `npm ci`, `tsc --noEmit` and `vite build` (mocks off, API base baked in, no mock code in the bundle) – all succeed.
- `scripts/integration-test.ts` – **16/16 checks pass** against the real backend through the frontend's real `src/api/client.ts` (Bearer interceptor, ApiError mapping, automatic admin token for reset/advance, patient registration with the exact PatientForm payload, Idempotency-Key duplicate, validation error mapping, role 403, outbox, analytics, evaluation keys).
- `scripts/dump-shapes.ts` + `compare-shapes.mjs` – the frontend's own MSW mock handlers vs the real backend (48 responses, nested lists populated by driving Ravi's case through consult→test→referral→reject→rematch→accept→book→missed→barrier). Result: no missing keys the UI reads and no type clashes. 15 reported differences are mock-internal fields (`case_id/patient_id` on notifications, `from_org_id/to_org_id` on referrals, `barrier_report_id` on interventions) that no component reads (grepped).
- Bugs found and fixed through this: summary `closure_rate` was a percent but the UI multiplies by 100 (would show 7500%); EvaluationPage read metric names the backend did not return; `/sim/outbox` required `patient_id` but the UI calls it without; `/sim/reset` and `/sim/advance` returned 401/403 for the UI's tokens; a reset invalidated the logged-in user's token.

## Not verified / limitations
- **No browser/UI run**: rendering, i18n, navigation, read-aloud and layouts at 375/1280 px were not exercised. Do a manual click-through of the demo (Login → Selvi screens Ravi → Ravi acknowledges → Arun consult/test/referral → reject → re-match → book → +14d → barrier → evening rebook → close → admin dashboard) before presenting.
- **Render and Vercel: configs only; nothing deployed.** Docker images not built here.
- Render free-tier disk is ephemeral (data reseeds on restart); Postgres untested.
- NHANES unobtainable here → HbA1c/BP/age tables are approximate placeholders (see dataset package).
- OpenAPI response schemas are mostly untyped dicts; the frontend keeps its hand-written types.
- Persona login is intentionally open when DEMO_MODE=true (anyone can act as any persona); never use real data.
- Simulated SMS only; Tamil/Hindi text unreviewed by native speakers; risk model trained on synthetic behaviour; thresholds are demo values; no rate limiting, refresh tokens or encryption at rest.
