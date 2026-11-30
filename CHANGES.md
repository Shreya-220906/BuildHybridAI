# Changes in this build

| Area | What changed |
|---|---|
| Enter Result | Client + server validation, inline errors, stable idempotency key, hidden-field leak fixed (earlier build) |
| Account creation | `POST /auth/register` (patient self sign-up, auto login) and `/register` page; `POST /users` (admin) and Admin → Accounts page for staff |
| Meena's Recovery Accept | Accepting now retires the AI suggestion, keeps the planned action, logs "Recovery action accepted", disables the button while saving and shows a confirmation |
| Valli K's referral Rematch | Rematch opens a modal with ranked alternative hospitals; "Refer to selected hospital" when the case allows a new referral, read-only otherwise |
| Priya's Evaluation Methodology | Section removed (page + EN/TA/HI strings) |
| Resolved alerts | Resolve button only shows on unresolved alerts; resolving twice is a no-op on the server |
| Patient dashboards | Ravi, Lakshmi and Farid get a starter case on seed (`SEED_PERSONA_CASES=true`, default); case page shows the condition; home lists other results; booking page shows condition + speciality |
| Hospital recommendations | Provider options and referrals now carry condition, screening detail and required speciality; shown in the match table, referral panel, referral inbox and patient booking page |

Existing database? Delete `backend/screen2care.db` once so the starter patient cases are seeded (or use Demo → Reset).

## Additional local deployment preparation (2026-11-29)
- Removed the backend source bind-mount from Compose so the container runs the built image contents.
- Added a named Docker volume for SQLite persistence and configured the Compose database path under `/data`.
- Added Docker build-context ignore files for the root, frontend, and backend to exclude local env files, dependencies, caches, and databases.
- Added Node.js 24.12+ prerequisite note to the README because the resolved Firebase packages declare that minimum.
