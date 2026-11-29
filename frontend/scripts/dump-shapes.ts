// Contract check: runs the SAME request list against (a) the MSW mock handlers the UI was built on, or (b) a real backend,
// and writes the responses to JSON. `compare-shapes.mjs` then reports keys the UI expects that the backend does not return.
//   mock: npx tsx scripts/dump-shapes.ts mock out/mock.json
//   real: npx tsx scripts/dump-shapes.ts real out/real.json http://localhost:8000
import { writeFileSync, mkdirSync } from 'node:fs';
const [mode, out, realBase] = process.argv.slice(2);
const BASE = mode === 'mock' ? 'http://mock.test' : (realBase || 'http://localhost:8000');
const API = BASE + '/api/v1';
if (mode === 'mock') {
  const { setupServer } = await import('msw/node');
  const { handlers } = await import('../src/mocks/handlers');
  (globalThis as any).localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
  setupServer(...handlers).listen({ onUnhandledRequest: 'bypass' });
}
const res: Record<string, any> = {};
const tok: Record<string, string> = {};
const user: Record<string, any> = {};
async function call(who: string | null, method: string, path: string, body?: any, key?: string) {
  const headers: any = { 'content-type': 'application/json' };
  if (who) headers.Authorization = 'Bearer ' + tok[who];
  const r = await fetch(API + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  let j: any = null; try { j = await r.json(); } catch { /* empty */ }
  res[key || `${method} ${path.replace(/\/(cases|patients|notifications|consultations|referrals|tests|appointments|interventions|alerts)\/(?!mine|inbox|my-patient-cases)[^/?]+/g, '/$1/:id').replace(/patient_id=[^&]+/, 'patient_id=:id')}${who ? ' @' + who : ''}`] = { status: r.status, body: j };
  return { status: r.status, body: j };
}
for (const p of ['ravi', 'lakshmi', 'farid', 'dr_arun', 'dr_kavya', 'dr_ramesh', 'coord_meena', 'admin_priya', 'worker_selvi']) {
  const r = await call(null, 'POST', '/sim/persona-login', { persona: p }); tok[p] = r.body.access_token; user[p] = r.body.user;
}
if (mode === 'real') { await call('admin_priya', 'POST', '/sim/reset'); for (const p of Object.keys(tok)) { const r = await call(null, 'POST', '/sim/persona-login', { persona: p }); tok[p] = r.body.access_token; user[p] = r.body.user; }
  await call('worker_selvi', 'POST', '/sim/scenario', { name: 'ravi' }); await call('worker_selvi', 'POST', '/sim/scenario', { name: 'farid' }); }

if (mode === 'real') {   // drive Ravi's case far enough that every nested list (consults, tests, referrals, appointments, barriers, interventions) is populated
  const rc = (await call('ravi', 'GET', '/cases/my-patient-cases', undefined, 'tmp1')).body[0].id; delete res['tmp1'];
  const q = async (who: string, m: string, p: string, b?: any) => (await call(who, m, p, b, 'tmp')).body;
  let d = await q('ravi', 'GET', `/cases/${rc}`); d = await q('ravi', 'POST', `/notifications/${d.notifications[0].id}/acknowledge`, { understood: true, comprehension_answer: 'VISIT_DOCTOR' });
  const cons = (await q('dr_arun', 'GET', '/consultations/inbox')).find((x: any) => x.case_id === rc);
  await q('ravi', 'POST', `/consultations/${cons.id}/messages`, { body: 'hello doctor' });
  d = await q('dr_arun', 'POST', `/consultations/${cons.id}/complete`, { summary: 's', advice: 'a', outcome: 'NEEDS_CONFIRMATORY_TEST' });
  d = await q('dr_arun', 'POST', `/tests/${d.tests[0].id}/result`, { result_values: { hba1c: 9.1 }, result_interpretation: 'ABNORMAL' });
  const opts = await q('dr_arun', 'GET', `/cases/${rc}/provider-options`);
  d = await q('dr_arun', 'POST', `/cases/${rc}/referrals`, { to_org_id: opts[0].org_id, specialty_required: 'ENDOCRINOLOGY_OR_PHYSICIAN', urgency: 'ROUTINE', reason: 'r', clinical_summary: 'c', matched_by_ai: true });
  d = await q('dr_ramesh', 'POST', `/referrals/${d.referrals[0].id}/reject`, { reason_code: 'NO_CAPACITY', reason_text: 'full' });
  const alts = await q('dr_arun', 'POST', `/referrals/${d.referrals[0].id}/rematch`, {});
  d = await q('dr_arun', 'POST', `/cases/${rc}/referrals`, { to_org_id: alts.find((o: any) => o.org_name.includes('Hospital A')).org_id, specialty_required: 'ENDOCRINOLOGY' });
  d = await q('dr_kavya', 'POST', `/referrals/${d.referrals[1].id}/accept`, {});
  const sl = (await q('ravi', 'GET', `/cases/${rc}/slots`)).find((x: any) => !x.is_evening && x.mode === 'IN_PERSON');
  await q('ravi', 'POST', `/cases/${rc}/appointments`, { slot_id: sl.id, appointment_type: 'SPECIALIST_CONSULT' });
  await q('admin_priya', 'POST', '/sim/advance', { hours: 336 });
  await q('worker_selvi', 'POST', '/sim/patient-reply', { case_id: rc, text: '3', language: 'ta' });
}
const G = (w: string, p: string) => call(w, 'GET', p);
await G('dr_arun', '/auth/me'); await G('dr_arun', '/programs'); await G('dr_arun', '/programs/DIABETES'); await G('dr_arun', '/organizations');
await G('dr_arun', '/users'); await G('dr_arun', '/enums'); await G('dr_arun', '/health'.replace('/health', '/auth/me'));
await call(null, 'GET', '/health'); await G('dr_arun', '/sim/state');
const pats = (await G('worker_selvi', '/patients?q=Ravi')).body; const pid = user.ravi.patient_id;
await G('worker_selvi', `/patients/${pid}`); await G('dr_arun', `/patients/${pid}/journey`); await G('ravi', `/patients/${pid}/journey`);
await call('worker_selvi', 'GET', '/screenings/preview?program_code=DIABETES&raw_values=' + encodeURIComponent(JSON.stringify({ test_type: 'HBA1C', hba1c: 9.4 })));
const mine = (await G('dr_arun', '/cases/mine?page_size=100')).body; await G('dr_arun', '/cases?page_size=100'); await G('worker_selvi', '/cases?page_size=100');
const pc = (await G('ravi', '/cases/my-patient-cases')).body; const cid = pc[0].id;
await G('dr_arun', `/cases/${cid}`); await G('ravi', `/cases/${cid}`); await G('ravi', `/cases/${cid}/explain?language=ta`); await G('dr_arun', `/cases/${cid}/closure-check`);
await G('dr_arun', `/cases/${cid}/notifications`); await G('dr_arun', `/cases/${cid}/interventions`); await G('dr_arun', `/cases/${cid}/provider-options`); await G('ravi', `/cases/${cid}/slots`);
const n = (await G('ravi', `/cases/${cid}`)).body.notifications?.[0];
if (n) await call('ravi', 'POST', `/notifications/${n.id}/acknowledge`, { understood: true, comprehension_answer: 'VISIT_DOCTOR' }, 'POST /notifications/:id/acknowledge');
await G('dr_arun', '/consultations/inbox'); await G('dr_kavya', '/referrals/inbox?status=PENDING'); await G('dr_arun', '/alerts?status=OPEN&page_size=50');
const ci = (await G('dr_arun', '/consultations/inbox')).body?.[0]; if (ci) await G('dr_arun', `/consultations/${ci.id}`);
await call('ravi', 'POST', `/cases/${cid}/barriers`, { category: 'WORK_TIMING' }, 'POST /cases/:id/barriers');
await call('dr_arun', 'POST', `/cases/${cid}/barriers/infer`, { free_text: 'velai', language: 'ta' }, 'POST /cases/:id/barriers/infer');
await call('dr_arun', 'POST', `/cases/${cid}/notes`, { body: 'x' }, 'POST /cases/:id/notes');
await call('dr_arun', 'POST', `/cases/${cid}/close`, { closure_type: 'CLOSED_COMPLETED', evidence: [], note: 'x' }, 'POST /cases/:id/close (blocked)');
for (const a of ['summary', 'funnel', 'delays', 'dropoff-reasons', 'bottlenecks', 'interventions', 'fairness', 'evaluation']) await G('admin_priya', `/analytics/${a}`);
await call('dr_arun', 'POST', '/sim/outbox'.replace('POST', ''), undefined).catch(() => {}); await G('ravi', `/sim/outbox?patient_id=${pid}`);
mkdirSync('out', { recursive: true }); writeFileSync(out, JSON.stringify(res, null, 1)); console.log('wrote', out, Object.keys(res).length, 'responses'); process.exit(0);
