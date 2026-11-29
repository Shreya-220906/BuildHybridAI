# Backend → Frontend handoff (read this, 3 minutes)
Base URL `/api/v1`. Contract = doc 03; these are the **only deviations/extensions**:
1. `*_pct` fields are percentages 0–100. In `/analytics/summary`, `closure_rate`, `appointment_completion_rate`, `referral_completion_rate` are **0–1 fractions** (UI multiplies by 100). `/analytics/evaluation` also carries `closure_rate`/`appointment_completion` (fractions) + `notified_in_sla_pct`, `unresolved_actionable_pct`, `median_days_to_care` for the EvaluationPage.
2. `POST /screenings`: for NORMAL results `case` is **non-null** (a CLOSED_NOT_ACTIONABLE case) so notification is tracked.
3. `GET /screenings/preview` adds `valid`, `rule_id`, `is_urgent`; incomplete input returns `actionability:null` + error strings in `reasons` (no 400).
4. `GET /cases/{id}/explain` adds `steps[]` (checklist) and `comprehension{question,options[{key,label}],correct}` for the understanding check (answer keys: VISIT_DOCTOR/WAIT/IGNORE → send as `comprehension_answer`).
5. `GET /cases/{id}/closure-check?closure_type=` optional; adds `requirement`. `409 CLOSURE_BLOCKED` → `error.details.missing_evidence[]`.
6. `GET /referrals/inbox` and `GET /consultations/inbox` return plain arrays; each item has an extra `case: CaseSummary`.
7. `GET /analytics/fairness` returns an array (one object per dimension) with extra `max_gap_pct_points`, `flagged`. `/analytics/evaluation` has `baseline`, `with_screen2care`, `assumptions[]`, `fairness`, `label`.
8. Patient `CaseSummary` adds `upcoming_appointment`. Patient-variant `CaseDetail` has risk nulls, `alerts:[]`, `interventions:[]`, `recommended_intervention:null`, and only patient-visible timeline events.
9. Extra demo endpoints: `POST /sim/scenario {name: ravi|farid|lakshmi}` (creates the canonical screening as Selvi), `/sim/outbox` needs no auth.
10. `phone_masked` is always masked. Referral reject does **not** change case status (stays REFERRAL_PENDING; referral.status=REJECTED) – call `POST /referrals/{id}/rematch` for options, then create a new referral.
11. The server returns `allowed_actions` – render buttons only from it.
12. Slots: `GET /cases/{id}/slots` without `org_id` returns slots across all orgs that offer the case's specialty (use for nearer-provider/evening/tele recovery offers).
Dataset note for the frontend: nothing to do – values come from the backend; just show footer "Prototype – synthetic data; clinical values sampled from public datasets, journeys simulated" and "thresholds are configurable demo values".
Generate types: `npx openapi-typescript http://localhost:8000/openapi.json -o src/api/schema.d.ts` (responses are mostly untyped dicts; use doc 03 types).

## Changes after security hardening (IMPORTANT for DemoPanel)
- `POST /sim/persona-login` is still open (needed for the Login page persona buttons) but only when `DEMO_MODE=true`.
- `POST /sim/reset` and `POST /sim/advance` now require an **ADMIN** token (log in as `admin_priya` first). Staff tokens get 403, no token 401.
- `POST /sim/scenario` and `POST /sim/patient-reply` require any staff token. `GET /sim/outbox` requires any token (patients may only read their own `patient_id`).
- So the DemoPanel needs two tokens: the persona currently shown, and an admin token for time-travel/reset (call persona-login for `admin_priya` once and keep it separately).
