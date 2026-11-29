// Drives the REAL backend through the frontend's REAL http client (src/api/client.ts: Bearer interceptor, ApiError mapping, admin token for /sim/*).
// Run: VITE_API_BASE_URL=http://localhost:8000 npx tsx scripts/integration-test.ts   (RESETS demo data)
import { createServer } from 'vite';
const base = process.env.VITE_API_BASE_URL || 'http://localhost:8000';
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent', define: { 'import.meta.env.VITE_API_BASE_URL': JSON.stringify(base) } });
const { get, post, ApiError } = await vite.ssrLoadModule('/src/api/client.ts');
const { useAuthStore } = await vite.ssrLoadModule('/src/store/authStore.ts');
let n = 0; const ok = (c: boolean, m: string) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) process.exit(1); n++; };
const as = async (persona: string) => { const r: any = await post('/sim/persona-login', { persona }); useAuthStore.getState().setSession(r.access_token, r.user); return r.user; };
await as('ravi');
await post('/sim/reset'); ok(true, 'POST /sim/reset via client (admin token fetched automatically)');
ok((await get<any>('/auth/me')).email === 'ravi@s2c.demo', 'logged-in persona token still valid after reset (deterministic ids)');
await post('/sim/advance', { hours: 1 }); ok(true, 'POST /sim/advance via client');
await as('worker_selvi');
const pat: any = await post('/patients', { full_name: 'Test Patient', sex: 'M', date_of_birth: '1980-01-01', phone: '9123456789', village_or_area: 'Test', district: 'Namakkal', preferred_language: 'ta', preferred_channel: 'SMS', occupation_type: 'DAILY_WAGE', has_smartphone: false, consent_notifications: true, consent_share_across_providers: true, consent_analytics: true });
ok(pat.mrn.startsWith('S2C-'), 'register patient (exact PatientForm payload)');
const pv: any = await get('/screenings/preview', { program_code: 'DIABETES', raw_values: JSON.stringify({ test_type: 'HBA1C', hba1c: 9.4 }) });
ok(pv.actionability === 'PRIORITY', 'live preview');
const key = crypto.randomUUID(); const body = { patient_id: pat.id, program_code: 'DIABETES', raw_values: { test_type: 'HBA1C', hba1c: 9.4 } };
const s1: any = await post('/screenings', body, { 'Idempotency-Key': key }); const s2: any = await post('/screenings', body, { 'Idempotency-Key': key });
ok(s1.case.id === s2.case.id && !!s1.case.owner?.full_name, 'screening with Idempotency-Key: duplicate returns same case; owner auto-assigned');
let err: any = null; try { await post('/screenings', { ...body, raw_values: { test_type: 'HBA1C', hba1c: 99 } }); } catch (e) { err = e; }
ok(err instanceof ApiError && err.code === 'VALIDATION_ERROR', 'out-of-range value maps to ApiError VALIDATION_ERROR');
const q: any = await get('/cases', { page_size: 100, q: 'Test Patient' }); ok(q.items.length === 1, 'worker case list/search');
const outbox: any = await get('/sim/outbox', { patient_id: pat.id }); ok(outbox.length === 1 && outbox[0].language === 'ta', 'simulated SMS outbox (Tamil)');
const allOut: any = await get('/sim/outbox', {}); ok(Array.isArray(allOut) && allOut.length > 0, 'outbox without patient_id (how the UI calls it)');
await as('dr_arun'); const mine: any = await get('/cases/mine', { page_size: 100 }); ok(mine.items.some((c: any) => c.id === s1.case.id), 'clinician worklist contains the new case');
const det: any = await get('/cases/' + s1.case.id); ok(det.allowed_actions.includes('ADD_NOTE') && !!det.risk.band, 'case detail has allowed_actions + AI risk');
const bad: any = await get('/analytics/summary').catch((e: any) => e); ok(bad instanceof ApiError && bad.status === 403, 'clinician blocked from analytics (403 mapped to ApiError)');
await as('admin_priya'); const s: any = await get('/analytics/summary'); ok(s.closure_rate <= 1 && s.total_cases > 0, 'analytics summary closure_rate is a 0-1 fraction');
const ev: any = await get('/analytics/evaluation'); ok(ev.baseline.closure_rate <= 1 && 'notified_in_sla_pct' in ev.with_screen2care && 'median_days_to_care' in ev.baseline, 'evaluation keys used by EvaluationPage');
await as('ravi'); const pc: any = await get('/cases/my-patient-cases'); ok(Array.isArray(pc), 'patient own cases');
console.log(`\nALL ${n} FRONTEND-CLIENT INTEGRATION CHECKS PASSED against ${base}`); await vite.close(); process.exit(0);
