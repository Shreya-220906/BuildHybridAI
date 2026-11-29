# Screen2Care: Frontend

React 18 + Vite + TypeScript + Tailwind + React Router 6 + TanStack Query v5 + Recharts + react-i18next + Zustand + Axios + MSW.
Dark, healthcare-themed UI for five roles (screening worker, clinician, coordinator, admin, patient), built to the frozen API contract (doc 03 v1.0).

## Run it

```bash
npm install
cp .env.example .env        # VITE_USE_MOCKS=true runs with NO backend (MSW mock server)
npm run dev                 # http://localhost:5173
```

Sign in with a **Demo persona** button on the login page, or use `selvi@s2c.demo`, `arun@s2c.demo`, `kavya@s2c.demo`, `ramesh@s2c.demo`, `meena@s2c.demo`, `priya@s2c.demo`, `ravi@s2c.demo`, `lakshmi@s2c.demo`, `farid@s2c.demo` (password `demo1234`).
The floating **Demo** button (bottom-right) switches persona, advances the simulated clock (+1h / +24h / +3d) and resets data. `/demo` is the full control page with an SMS outbox.

## Integrating with the backend

1. Set `VITE_USE_MOCKS=false` and `VITE_API_BASE_URL=http://localhost:8000`.
2. Generate types from the live schema: `npm run gen:types` (writes `src/api/schema.d.ts`; re-export from `src/api/types.ts` when ready).
3. Walk the checkpoints in the spec (CP0 → CP3). The mock handlers in `src/mocks/handlers.ts` are the executable reference of what the UI expects.

Contract notes where the doc was ambiguous (confirm with backend):
- `GET /analytics/fairness` is read as `[{dimension, groups:[{key, cases, notified_in_sla_pct, closed_pct, median_time_to_care_hours}]}]`.
- `GET /analytics/evaluation` metrics: `closure_rate, median_days_to_care, appointment_completion, notified_in_sla_pct, unresolved_actionable_pct` (fractions for `closure_rate` and `appointment_completion`).
- `GET /enums` returns `status_labels` and `status_order` (the UI falls back to built-in labels).
- `GET /consultations/inbox` should include `case_id` on each item so the UI can link to the case.
- `POST /screenings` returns `case` also for NORMAL (a CLOSED_NOT_ACTIONABLE case), per doc §5 default.
- The UI never hard-codes role logic for buttons: it renders `allowed_actions` from `GET /cases/{id}`.

## Structure

```
src/
  api/        client.ts (Axios, Bearer, ApiError), types.ts, queryKeys.ts, hooks/*  (every hook in doc 05 §2)
  mocks/      db.ts (in-memory backend logic), handlers.ts (MSW routes for doc 03), browser.ts
  store/      authStore (persisted), uiStore (language, toasts, demo panel)
  i18n/       en / ta / hi  (namespaces: common, status, patient, staff, barriers, explainer)
  layouts/    StaffLayout, PatientLayout (mobile-first, 480px), AuthLayout
  components/ common · cases · patient · referral · charts · forms
  pages/      auth · worker · clinician · coordinator · admin · patient · demo
  lib/        constants, format (Asia/Kolkata), guards, speech (read-aloud), status
```

## Routes

`/login` · `/worker` `/worker/patients/new` `/worker/screen/:patientId` `/worker/cases` · `/clinician` `/clinician/cases/:caseId` `/clinician/consults` `/clinician/referrals` · `/coordinator` `/coordinator/cases/:caseId` `/coordinator/recovery` · `/admin` `/admin/bottlenecks` `/admin/fairness` `/admin/evaluation` `/admin/cases` (+ `/admin/cases/:caseId`) · `/patient` `/patient/cases/:caseId` `/patient/book/:caseId` `/patient/consult/:consultId` `/patient/help/:caseId` `/patient/settings` `/patient/journey` · `/demo`

## Responsible-AI surface (visible in the UI)
AI outputs are always labelled **AI suggestion** with Accept / Override; urgency is rule-based and shown with its rule; results are worded as screening, never diagnosis; closure is blocked without evidence and a named human; consent is captured explicitly in three languages; footer reads "Prototype – synthetic data"; thresholds are labelled configurable demo values.

## Known gaps / TODO
- Native-speaker review of Tamil/Hindi strings (`src/i18n/*.json`, patient form consent text, mock explainer templates).
- PWA service worker + IndexedDB offline queue (P2): manifest is included.
- Cervical program form, Breast cancer = config only (renders automatically once backend returns its `input_fields`).
- Bundle is a single chunk (~1 MB); split charts with dynamic imports if needed.

## Integrated with the real backend (added)
- `.env`: `VITE_USE_MOCKS=false`, `VITE_API_BASE_URL=http://localhost:8000` (no `/api/v1`). Set `VITE_USE_MOCKS=true` only to work without a backend.
- `src/api/client.ts` now fetches an **admin** token (persona `admin_priya`) for `/sim/reset` and `/sim/advance`, which the backend protects.
- Checks you can run against a live backend (they RESET demo data):
  - `VITE_API_BASE_URL=http://localhost:8000 npm run test:integration` – 16 checks through the real HTTP client.
  - `VITE_API_BASE_URL=http://localhost:8000 npm run test:contract` – diffs the mock handlers' response shapes (what the UI was built on) against the real backend.
- Vercel: Root Directory `frontend`, env `VITE_API_BASE_URL=https://<render-service>.onrender.com`, `VITE_USE_MOCKS=false`. `vercel.json` handles SPA routing.
