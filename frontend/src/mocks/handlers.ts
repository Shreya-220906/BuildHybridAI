import { http, HttpResponse } from 'msw';
import * as D from './db';
import { fail, MockErr, iso, nowMs, uid, S } from './db';

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
type Ctx = { u: any; params: any; body: any; q: URLSearchParams };
const R = (m: 'get' | 'post' | 'patch', p: string, fn: (c: Ctx) => any, open = false) =>
  http[m](`*/api/v1${p}`, async ({ request, params }) => {
    await sleep(120);
    const tok = (request.headers.get('Authorization') || '').replace('Bearer mock.', '');
    const u = D.userById(tok) ?? null; let body: any = {};
    if (m !== 'get') { try { body = await request.json(); } catch { /* empty */ } }
    try {
      if (!u && !open) fail(401, 'UNAUTHENTICATED', 'Please sign in');
      return HttpResponse.json(fn({ u, params, body, q: new URL(request.url).searchParams }));
    } catch (e) {
      if (e instanceof MockErr) return HttpResponse.json({ error: { code: e.code, message: e.message, details: e.details } }, { status: e.status });
      throw e;
    }
  });
const staff = (u: any) => { if (u.role === 'PATIENT') fail(403, 'FORBIDDEN', 'Staff only'); };
const roles = (u: any, ...r: string[]) => { if (!r.includes(u.role)) fail(403, 'FORBIDDEN', 'Your role cannot do this'); };
const mine = (c: any, u: any) => { if (u.role === 'PATIENT' && c.patient_id !== u.patient_id) fail(403, 'FORBIDDEN', 'You can only view your own cases'); return c; };
const cs = (id: string, u: any) => mine(D.getCase(id), u);
const page = (items: any[], q: URLSearchParams) => { const p = +(q.get('page') || 1), ps = +(q.get('page_size') || 20); return { items: items.slice((p - 1) * ps, p * ps), total: items.length, page: p, page_size: ps }; };
const filt = (q: URLSearchParams) => (c: any) => {
  const s = D.summary(c); const g = (k: string) => q.get(k);
  return (!g('status') || c.status === g('status')) && (!g('program_code') || c.program_code === g('program_code')) && (!g('actionability') || c.actionability === g('actionability')) && (!g('owner_id') || c.owner_id === g('owner_id')) &&
    (g('overdue') !== 'true' || s.is_overdue) && (g('unassigned') !== 'true' || !c.owner_id) && (g('urgent') !== 'true' || c.is_urgent) && (!g('q') || (s.patient.full_name + c.case_number).toLowerCase().includes(g('q')!.toLowerCase()));
};
const sorted = (list: any[], q: URLSearchParams) => { const k = q.get('sort') || 'due'; return list.slice().sort((a, b) => k === 'opened' ? b.opened_at - a.opened_at : k === 'risk' ? b.risk.score - a.risk.score : (a.is_urgent ? -1 : 0) - (b.is_urgent ? -1 : 0) || (a.due_at ?? 9e15) - (b.due_at ?? 9e15)); };
const actor = (u: any) => ({ actor: u.full_name, type: u.role === 'PATIENT' ? 'PATIENT' : 'USER' });
const by = (u: any) => (u.role === 'PATIENT' ? 'PATIENT' : 'COORDINATOR');

const analytics = () => {
  const open = D.CASES.filter((c) => !c.status.startsWith('CLOSED_'));
  return { total_cases: 1200 + D.CASES.length, open_cases: 420 + open.length, closed_cases: 780, closure_rate: 0.65, urgent_open: open.filter((c) => c.is_urgent).length, overdue_open: open.filter((c) => D.summary(c).is_overdue).length, unassigned_open: open.filter((c) => !c.owner_id).length,
    median_hours: { to_notification: 2, to_ack: 9, to_consult: 41, to_referral_accept: 38, to_appointment: 120, to_treatment: 190, to_closure: 410 }, appointment_completion_rate: 0.71, referral_completion_rate: 0.68, unresolved_actionable: 214 };
};

export const handlers = [
  R('post', '/auth/login', ({ body }) => { const u = D.USERS.find((x) => x.email === body.email); if (!u || body.password !== 'demo1234') fail(401, 'UNAUTHENTICATED', 'Wrong email or password'); return { access_token: `mock.${u.id}`, token_type: 'bearer', user: D.userMe(u) }; }, true),
  R('get', '/auth/me', ({ u }) => D.userMe(u)),
  R('post', '/auth/register', ({ body }) => {
    const bad = (m: string, field?: string): never => fail(400, 'VALIDATION_ERROR', m, { errors: [m], field });
    const email = String(body.email || '').trim().toLowerCase(); if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) bad('Enter a valid email address', 'email');
    if (!body.password || body.password.length < 8 || /^\d+$/.test(body.password) || /^[A-Za-z]+$/.test(body.password)) bad('Password must be at least 8 characters and mix letters and numbers', 'password');
    if (String(body.full_name || '').trim().length < 2) bad('Enter your full name', 'full_name'); if (!/^\+?\d{10,13}$/.test(String(body.phone || '').replace(/[\s-]/g, ''))) bad('Enter a valid phone number (10 digits)', 'phone');
    if (!['M', 'F', 'O'].includes(body.sex)) bad('Select your sex', 'sex'); const dob = Date.parse(body.date_of_birth); if (Number.isNaN(dob) || dob > nowMs()) bad('Enter a valid date of birth', 'date_of_birth');
    if (D.USERS.some((x) => x.email === email)) fail(409, 'EMAIL_TAKEN', 'An account with this email already exists');
    const pid = uid('p'); D.PATIENTS.push({ id: pid, mrn: `S2C-${900100 + D.PATIENTS.length}`, full_name: body.full_name.trim(), age_years: Math.floor((nowMs() - dob) / 31557600000), sex: body.sex, phone: body.phone, village_or_area: body.village_or_area || '', district: body.district || '', preferred_language: body.preferred_language || 'en', preferred_channel: body.preferred_channel || 'SMS', lat: null, lng: null, has_smartphone: !!body.has_smartphone, has_caregiver: false, caregiver_name: null, occupation_type: 'OTHER', literacy_level: null, alt_channels: [], consent_notifications: body.consent_notifications !== false, consent_share_across_providers: false, consent_analytics: false });
    const u = { id: uid('u'), email, full_name: body.full_name.trim(), role: 'PATIENT', org_id: null, specialty: null, language: body.preferred_language || 'en', patient_id: pid }; D.USERS.push(u);
    return { access_token: `mock.${u.id}`, token_type: 'bearer', user: D.userMe(u) };
  }, true),
  R('post', '/users', ({ u, body }) => {
    roles(u, 'ADMIN'); const bad = (m: string, field?: string): never => fail(400, 'VALIDATION_ERROR', m, { errors: [m], field }); const email = String(body.email || '').trim().toLowerCase();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) bad('Enter a valid email address', 'email'); if (!body.password || body.password.length < 8) bad('Password must be at least 8 characters', 'password');
    if (!['CLINICIAN', 'COORDINATOR', 'SCREENING_WORKER', 'ADMIN'].includes(body.role)) bad('Choose a staff role', 'role'); if (body.role !== 'ADMIN' && !D.ORGS.some((o) => o.id === body.org_id)) bad('Choose the organisation this person works at', 'org_id');
    if (body.role === 'CLINICIAN' && !body.specialty) bad('Clinicians need a speciality', 'specialty'); if (D.USERS.some((x) => x.email === email)) fail(409, 'EMAIL_TAKEN', 'An account with this email already exists');
    const n = { id: uid('u'), email, full_name: String(body.full_name || '').trim(), role: body.role, org_id: body.role === 'ADMIN' ? null : body.org_id, specialty: body.role === 'CLINICIAN' ? body.specialty : null, language: body.language || 'en', patient_id: null }; D.USERS.push(n); return { ...D.userMe(n), specialty: n.specialty };
  }),
  R('get', '/health', () => ({ status: 'ok', demo_mode: true, sim_now: iso(nowMs()) }), true),
  R('get', '/programs', () => D.PROGRAMS.map((p) => ({ code: p.code, name: p.name, is_active: true }))),
  R('get', '/programs/:code', ({ params }) => D.programInfo(params.code)),
  R('get', '/organizations', ({ q }) => D.ORGS.filter((o) => (!q.get('org_type') || o.org_type === q.get('org_type')) && (!q.get('service') || o.services.includes(q.get('service')))).map(({ dist, wait, acc, pending, ...o }) => o)),
  R('get', '/users', ({ q }) => D.USERS.filter((x) => x.role !== 'PATIENT' && (!q.get('role') || x.role === q.get('role')) && (!q.get('org_id') || x.org_id === q.get('org_id'))).map((x) => ({ id: x.id, full_name: x.full_name, role: x.role, org_name: x.org_id ? D.ORGS.find((o) => o.id === x.org_id)?.name : '—', specialty: x.specialty }))),
  R('get', '/enums', () => ({ status_labels: D.STATUS_LABELS, status_order: Object.keys(D.STATUS_LABELS) })),

  R('get', '/patients', ({ u, q }) => { staff(u); const s = (q.get('q') || '').toLowerCase(); return page(D.PATIENTS.filter((p) => !s || (p.full_name + p.phone + p.mrn).toLowerCase().includes(s)).map(D.patientSummary), q); }),
  R('post', '/patients', ({ u, body }) => { staff(u); const id = uid('p'); const age = new Date().getFullYear() - new Date(body.date_of_birth || '1980-01-01').getFullYear(); const p = { alt_channels: [], lat: null, lng: null, caregiver_name: null, literacy_level: null, has_caregiver: false, ...body, id, mrn: `S2C-${String(129 + D.PATIENTS.length - 6).padStart(6, '0')}`, age_years: age }; D.PATIENTS.push(p); return D.patientDetail(p); }),
  R('get', '/patients/:id/journey', ({ u, params }) => {
    const p = D.PATIENTS.find((x) => x.id === params.id) || fail(404, 'PATIENT_NOT_FOUND', 'Not found'); if (u.role === 'PATIENT' && u.patient_id !== p.id) fail(403, 'FORBIDDEN', 'Not yours');
    const cases = D.CASES.filter((c) => c.patient_id === p.id); const gaps: any[] = [];
    cases.forEach((c) => { if (c.status === 'PATIENT_ACKNOWLEDGED' && !c.consultations.length) gaps.push({ kind: 'MISSING_CONSULT', case_id: c.id, description: 'No doctor consultation recorded yet' }); if (['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(c.status)) gaps.push({ kind: 'MISSING_FOLLOWUP', case_id: c.id, description: 'Missed appointment not yet rebooked' }); });
    return { patient: D.patientSummary(p), cases: cases.map((c) => D.summary(c, u.role === 'PATIENT')), merged_timeline: cases.flatMap((c) => D.detail(c, u).timeline).sort((a: any, b: any) => b.occurred_at.localeCompare(a.occurred_at)), gaps };
  }),
  R('patch', '/patients/:id/preferences', ({ u, params, body }) => { const p = D.PATIENTS.find((x) => x.id === params.id) || fail(404, 'PATIENT_NOT_FOUND', 'Not found'); if (u.role === 'PATIENT' && u.patient_id !== p.id) fail(403, 'FORBIDDEN', 'Not yours'); Object.assign(p, body); return D.patientDetail(p); }),
  R('get', '/patients/:id', ({ u, params }) => { const p = D.PATIENTS.find((x) => x.id === params.id) || fail(404, 'PATIENT_NOT_FOUND', 'Not found'); if (u.role === 'PATIENT' && u.patient_id !== p.id) fail(403, 'FORBIDDEN', 'Not yours'); return D.patientDetail(p); }),

  R('get', '/screenings/preview', ({ q }) => { const code = q.get('program_code') || ''; let raw: any = {}; try { raw = JSON.parse(q.get('raw_values') || '{}'); } catch { /* ignore */ } const r = D.interpret(code, raw); return { actionability: r.level, reasons: r.reasons, will_create_case: true }; }),
  R('post', '/screenings', ({ u, body }) => {
    if (!['SCREENING_WORKER', 'CLINICIAN'].includes(u.role)) fail(403, 'FORBIDDEN', 'Not allowed'); const key = ''; void key;
    const p = D.PATIENTS.find((x) => x.id === body.patient_id) || fail(404, 'PATIENT_NOT_FOUND', 'Patient not found');
    const c = D.openCase(p, body.program_code, body.raw_values, u, body.notes);
    return { screening: c.screening, case: D.summary(c), message: c.actionability === 'NORMAL' ? 'Normal result. Case closed as not actionable; patient notified.' : `Case ${c.case_number} created, owner ${D.userById(c.owner_id)?.full_name}, patient notified via ${p.preferred_channel} in ${{ en: 'English', ta: 'Tamil', hi: 'Hindi' }[p.preferred_language as 'en']}.` };
  }),

  R('get', '/cases/mine', ({ u, q }) => { staff(u); const l = D.CASES.filter((c) => c.owner_id === u.id || (!c.owner_id && c.org_id === u.org_id)).filter(filt(q)); return page(sorted(l, q).map((c) => D.summary(c)), q); }),
  R('get', '/cases/my-patient-cases', ({ u }) => D.CASES.filter((c) => c.patient_id === u.patient_id).map((c) => D.summary(c, true))),
  R('get', '/cases/:id/closure-check', ({ u, params }) => { staff(u); return D.closureCheck(D.getCase(params.id)); }),
  R('get', '/cases/:id/notifications', ({ u, params }) => cs(params.id, u).notifications),
  R('get', '/cases/:id/explain', ({ u, params, q }) => D.explain(cs(params.id, u), (q.get('language') || 'en') as any)),
  R('get', '/cases/:id/provider-options', ({ u, params, q }) => { roles(u, 'CLINICIAN', 'COORDINATOR', 'ADMIN'); return D.providerOptions(D.getCase(params.id), q.get('specialty') || undefined); }),
  R('get', '/cases/:id/slots', ({ u, params, q }) => { const c = cs(params.id, u); const org = q.get('org_id') || c.referrals.slice(-1)[0]?.to_org_id || c.org_id; const days = +(q.get('days') || 14);
    return D.SLOTS.filter((s) => s.org_id === org && !D.BOOKED.has(s.id) && Date.parse(s.slot_start) > nowMs() && Date.parse(s.slot_start) < nowMs() + days * 864e5 && (q.get('evening_only') !== 'true' || s.is_evening) && (q.get('tele_only') !== 'true' || s.mode === 'TELE')); }),
  R('get', '/cases/:id/interventions', ({ u, params }) => { staff(u); return D.getCase(params.id).interventions; }),
  R('get', '/cases/:id', ({ u, params }) => D.detail(cs(params.id, u), u)),
  R('get', '/cases', ({ u, q }) => { staff(u); return page(sorted(D.CASES.filter(filt(q)), q).map((c) => D.summary(c)), q); }),

  R('post', '/cases/:id/assign', ({ u, params, body }) => { roles(u, 'COORDINATOR', 'ADMIN', 'CLINICIAN'); const c = D.getCase(params.id); const o = D.userById(body.owner_user_id) || fail(404, 'USER_NOT_FOUND', 'Unknown user'); const had = c.owner_id; c.owner_id = o.id;
    D.ev(c, had ? 'OWNER_CHANGED' : 'OWNER_ASSIGNED', `Owner ${had ? 'changed to' : 'assigned:'} ${o.full_name}`, { ...actor(u), detail: body.reason }); D.ALERTS.filter((a) => a.case_id === c.id && a.alert_type === 'UNASSIGNED_CASE').forEach((a) => (a.status = 'RESOLVED')); return D.detail(c, u); }),
  R('post', '/cases/:id/notes', ({ u, params, body }) => { staff(u); const c = D.getCase(params.id); D.ev(c, 'NOTE_ADDED', 'Note added', { ...actor(u), detail: body.body, pv: !!body.visible_to_patient }); return D.detail(c, u); }),
  R('post', '/cases/:id/escalate', ({ u, params, body }) => { staff(u); const c = D.getCase(params.id); c.is_escalated = true; D.ev(c, 'ESCALATED', 'Escalated', { ...actor(u), detail: body.reason }); D.raise(c, 'OVERDUE_STEP', 'CRITICAL', `Escalated: ${c.case_number}`, body.reason, 'COORDINATOR'); return D.detail(c, u); }),
  R('post', '/cases/:id/propose-closure', ({ u, params, body }) => { roles(u, 'COORDINATOR', 'CLINICIAN'); const c = D.getCase(params.id); D.ev(c, 'CLOSURE_PROPOSED', `Closure proposed: ${body.closure_type}`, { ...actor(u), detail: body.note }); return D.detail(c, u); }),
  R('post', '/cases/:id/close', ({ u, params, body }) => {
    roles(u, 'CLINICIAN', 'ADMIN'); const c = D.getCase(params.id); const chk = D.closureCheck(c);
    const needSpecific: any = { CLOSED_PATIENT_DECLINED: 'PATIENT_DECLINED_DOCUMENTED', CLOSED_UNREACHABLE: 'UNREACHABLE_AFTER_ATTEMPTS', CLOSED_TRANSFERRED: 'TRANSFERRED_OUT' }[body.closure_type as string];
    const ok = needSpecific ? (body.evidence || []).includes(needSpecific) : body.closure_type === 'CLOSED_OTHER' ? (body.evidence || []).includes('CLINICIAN_OVERRIDE') : chk.can_close;
    if (!ok || !(body.note || '').trim()) fail(409, 'CLOSURE_BLOCKED', 'Closure needs evidence and a note', { missing_evidence: needSpecific ? [needSpecific] : body.closure_type === 'CLOSED_OTHER' ? ['CLINICIAN_OVERRIDE'] : D.ANY_OF, note_required: true });
    D.go(c, body.closure_type, 'CASE_CLOSED', `Case closed: ${body.closure_type.replace('CLOSED_', '').toLowerCase()}`, { ...actor(u), detail: body.note, pv: true });
    c.closure = { type: body.closure_type, closed_by: u.full_name, note: body.note, closed_at: iso(nowMs()), evidence: body.evidence?.length ? body.evidence : chk.satisfied }; c.due_at = null; D.notify(c, 'RESULT_NOTICE', 'Your care episode is complete. Thank you.'); return D.detail(c, u);
  }),

  R('post', '/cases/:id/notifications/send', ({ u, params, body }) => { roles(u, 'CLINICIAN', 'COORDINATOR'); return D.notify(D.getCase(params.id), body.purpose, body.custom_text); }),
  R('post', '/notifications/:id/acknowledge', ({ u, params, body }) => { roles(u, 'PATIENT'); const c = D.CASES.find((x) => x.notifications.some((n: any) => n.id === params.id)) || fail(404, 'NOTIFICATION_NOT_FOUND', 'Not found'); mine(c, u);
    c.notifications.find((n: any) => n.id === params.id).acknowledged_at = iso(nowMs()); D.ev(c, 'UNDERSTANDING_CHECKED', body.understood ? 'Patient says they understand' : 'Patient asked for a call', { actor: u.full_name, type: 'PATIENT', pv: true });
    if (c.status === 'PATIENT_NOTIFIED') D.go(c, 'PATIENT_ACKNOWLEDGED', 'PATIENT_ACKNOWLEDGED', 'Patient acknowledged', { actor: u.full_name, type: 'PATIENT', pv: true });
    if (!body.understood) D.raise(c, 'PATIENT_UNREACHABLE', 'WARNING', `${u.full_name} needs a call`, 'Patient did not understand the result notice.', 'COORDINATOR'); return D.detail(c, u); }),

  R('post', '/cases/:id/consultations', ({ u, params, body }) => {
    const c = cs(params.id, u); const to = body.to_clinician_id || c.owner_id || 'u_arun'; const patient = u.role === 'PATIENT';
    const x = { id: uid('co'), case_id: c.id, consult_type: patient ? 'PATIENT_CLINICIAN' : body.consult_type, mode: body.mode || 'TELE', status: 'REQUESTED', from_id: patient ? null : u.id, to_id: to, scheduled_at: null, completed_at: null, summary: null, advice: null, outcome: null, meeting_link: null, reason: body.reason, messages: [] as any[] };
    c.consultations.push(x); D.ev(c, 'CONSULT_REQUESTED', patient ? 'Patient requested a doctor consultation' : 'Consult requested', { ...actor(u), detail: body.reason, pv: true });
    if (['PATIENT_NOTIFIED', 'PATIENT_ACKNOWLEDGED'].includes(c.status)) D.go(c, 'CONSULTATION_PENDING', 'CONSULT_REQUESTED', 'Consultation pending', { pv: true }); return { ...x, from_clinician: D.userById(x.from_id)?.full_name ?? null, to_clinician: D.userById(to)?.full_name ?? null };
  }),
  R('get', '/consultations/inbox', ({ u, q }) => { roles(u, 'CLINICIAN'); return D.CASES.flatMap((c) => c.consultations.map((x: any) => ({ ...x, case_number: c.case_number }))).filter((x: any) => x.to_id === u.id && (!q.get('status') || x.status === q.get('status'))).map((x: any) => ({ ...x, from_clinician: D.userById(x.from_id)?.full_name ?? 'Patient', to_clinician: D.userById(x.to_id)?.full_name ?? null })); }),
  R('get', '/consultations/:id', ({ u, params }) => { const c = D.CASES.find((k) => k.consultations.some((x: any) => x.id === params.id)) || fail(404, 'CONSULT_NOT_FOUND', 'Not found'); mine(c, u); const x = c.consultations.find((k: any) => k.id === params.id); return { ...x, from_clinician: D.userById(x.from_id)?.full_name ?? null, to_clinician: D.userById(x.to_id)?.full_name ?? null }; }),
  R('post', '/consultations/:id/messages', ({ u, params, body }) => { const c = D.CASES.find((k) => k.consultations.some((x: any) => x.id === params.id)) || fail(404, 'CONSULT_NOT_FOUND', 'Not found'); mine(c, u); const x = c.consultations.find((k: any) => k.id === params.id);
    x.messages.push({ id: uid('m'), sender_name: u.full_name, sender_is_patient: u.role === 'PATIENT', body: body.body, sent_at: iso(nowMs()) }); return { ...x, from_clinician: D.userById(x.from_id)?.full_name ?? null, to_clinician: D.userById(x.to_id)?.full_name ?? null }; }),
  R('post', '/consultations/:id/schedule', ({ u, params, body }) => { roles(u, 'CLINICIAN'); const c = D.CASES.find((k) => k.consultations.some((x: any) => x.id === params.id))!; const x = c.consultations.find((k: any) => k.id === params.id); Object.assign(x, { status: 'SCHEDULED', scheduled_at: body.scheduled_at, mode: body.mode, meeting_link: body.meeting_link || 'https://meet.example/s2c-demo' }); return { ...x, from_clinician: null, to_clinician: u.full_name }; }),
  R('post', '/consultations/:id/complete', ({ u, params, body }) => { roles(u, 'CLINICIAN'); const c = D.CASES.find((k) => k.consultations.some((x: any) => x.id === params.id)) || fail(404, 'CONSULT_NOT_FOUND', 'Not found'); const x = c.consultations.find((k: any) => k.id === params.id);
    Object.assign(x, { status: 'COMPLETED', completed_at: iso(nowMs()), summary: body.summary, advice: body.advice, outcome: body.outcome }); D.ev(c, 'CONSULT_COMPLETED', 'Consultation completed', { ...actor(u), detail: body.advice, pv: true });
    if (['CONSULTATION_PENDING', 'PATIENT_ACKNOWLEDGED', 'PATIENT_NOTIFIED'].includes(c.status)) D.go(c, 'CONSULTED', 'CONSULT_COMPLETED', 'Consulted', { ...actor(u), pv: true }); c.owner_id = c.owner_id ?? u.id; return D.detail(c, u); }),

  R('post', '/cases/:id/tests', ({ u, params, body }) => { roles(u, 'CLINICIAN'); const c = D.getCase(params.id); c.tests.push({ id: uid('t'), test_name: body.test_name, status: 'ORDERED', ordered_at: iso(nowMs()), due_by: body.due_by || iso(nowMs() + 168 * 36e5), performed_at: null, org_id: body.org_id ?? null, result_values: null, result_interpretation: null });
    D.go(c, 'CONFIRMATORY_TEST_PENDING', 'TEST_ORDERED', `Test ordered: ${body.test_name}`, { ...actor(u), pv: true }); return D.detail(c, u); }),
  R('post', '/tests/:id/result', ({ u, params, body }) => { roles(u, 'CLINICIAN', 'SCREENING_WORKER'); const c = D.CASES.find((k) => k.tests.some((t: any) => t.id === params.id)) || fail(404, 'TEST_NOT_FOUND', 'Not found'); const t = c.tests.find((k: any) => k.id === params.id);
    Object.assign(t, { status: 'DONE', performed_at: body.performed_at || iso(nowMs()), result_values: body.result_values, result_interpretation: body.result_interpretation }); D.go(c, 'CONFIRMATORY_TEST_DONE', 'TEST_RESULT_RECORDED', `Test result: ${body.result_interpretation}`, { ...actor(u), pv: true }); return D.detail(c, u); }),

  R('post', '/cases/:id/referrals', ({ u, params, body }) => { roles(u, 'CLINICIAN', 'COORDINATOR'); const c = D.getCase(params.id); const opt = D.providerOptions(c, body.specialty_required).find((o) => o.org_id === body.to_org_id);
    c.referrals.push({ id: uid('rf'), status: 'PENDING', from_org_id: u.org_id ?? c.org_id, to_org_id: body.to_org_id, to_clinician_id: body.to_clinician_id ?? null, specialty_required: body.specialty_required, urgency: body.urgency, reason: body.reason, clinical_summary: body.clinical_summary, created_at: iso(nowMs()), accept_by: iso(nowMs() + 48 * 36e5), responded_at: null, rejection_reason: null, matched_by_ai: !!body.matched_by_ai, match_explanation: opt?.explanation ?? null });
    D.go(c, 'REFERRAL_PENDING', 'REFERRAL_CREATED', `Referral sent to ${D.ORGS.find((o) => o.id === body.to_org_id)?.name}`, { ...actor(u), detail: body.matched_by_ai ? 'AI-ranked provider accepted by clinician (human decision logged)' : 'Provider chosen by clinician' }); return D.detail(c, u); }),
  R('get', '/referrals/inbox', ({ u, q }) => { roles(u, 'CLINICIAN'); return D.CASES.flatMap((c) => c.referrals.map((r: any) => ({ ...r, c }))).filter((r: any) => r.to_org_id === u.org_id && (!q.get('status') || r.status === q.get('status'))).map(({ c, ...r }: any) => ({ ...r, from_org_name: D.ORGS.find((o) => o.id === r.from_org_id)?.name, to_org_name: D.ORGS.find((o) => o.id === r.to_org_id)?.name, to_clinician: null, case: D.summary(c) })); }),
  R('post', '/referrals/:id/accept', ({ u, params, body }) => { roles(u, 'CLINICIAN'); const c = D.CASES.find((k) => k.referrals.some((r: any) => r.id === params.id)) || fail(404, 'REFERRAL_NOT_FOUND', 'Not found'); const r = c.referrals.find((k: any) => k.id === params.id);
    if (u.org_id !== r.to_org_id) fail(403, 'FORBIDDEN', 'Only the target organisation can respond'); Object.assign(r, { status: 'ACCEPTED', responded_at: iso(nowMs()), to_clinician_id: body.clinician_id || u.id }); c.owner_id = u.id; c.org_id = r.to_org_id;
    D.go(c, 'REFERRAL_ACCEPTED', 'REFERRAL_ACCEPTED', `Referral accepted by ${u.full_name}`, { ...actor(u), detail: body.note, pv: true }); return D.detail(c, u); }),
  R('post', '/referrals/:id/reject', ({ u, params, body }) => { roles(u, 'CLINICIAN'); const c = D.CASES.find((k) => k.referrals.some((r: any) => r.id === params.id)) || fail(404, 'REFERRAL_NOT_FOUND', 'Not found'); const r = c.referrals.find((k: any) => k.id === params.id);
    if (u.org_id !== r.to_org_id) fail(403, 'FORBIDDEN', 'Only the target organisation can respond'); Object.assign(r, { status: 'REJECTED', responded_at: iso(nowMs()), rejection_reason: `${body.reason_code}: ${body.reason_text}` });
    D.ev(c, 'REFERRAL_REJECTED', `Referral rejected by ${u.full_name}`, { ...actor(u), detail: r.rejection_reason }); D.raise(c, 'REFERRAL_REJECTED', 'CRITICAL', `Referral rejected: ${c.case_number}`, `${r.rejection_reason}. Re-match options are ready.`, 'CLINICIAN'); return D.detail(c, u); }),
  R('post', '/referrals/:id/rematch', ({ u, params, body }) => { const c = D.CASES.find((k) => k.referrals.some((r: any) => r.id === params.id)) || fail(404, 'REFERRAL_NOT_FOUND', 'Not found'); D.ev(c, 'REFERRAL_REMATCHED', 'Re-matched to other providers', { ...actor(u) }); return D.providerOptions(c).filter((o) => !(body.exclude_org_ids || []).includes(o.org_id)); }),

  R('post', '/cases/:id/appointments', ({ u, params, body }) => {
    const c = cs(params.id, u); const s = D.SLOTS.find((x) => x.id === body.slot_id) || fail(404, 'SLOT_NOT_FOUND', 'Slot not found'); if (D.BOOKED.has(s.id)) fail(409, 'SLOT_TAKEN', 'That slot was just taken');
    D.BOOKED.add(s.id); const org = D.ORGS.find((o) => o.id === s.org_id); c.appointments.push({ id: uid('ap'), slot_id: s.id, status: 'BOOKED', appointment_type: body.appointment_type, org_id: s.org_id, clinician_name: s.clinician_name, slot_start: s.slot_start, slot_end: s.slot_end, mode: s.mode, travel_distance_km: s.mode === 'TELE' ? 0 : org.dist, est_cost_inr: s.mode === 'TELE' ? 0 : [0, 150, 600][org.cost_tier - 1] });
    D.go(c, 'APPOINTMENT_BOOKED', 'APPOINTMENT_BOOKED', `Appointment booked at ${org.name}`, { ...actor(u), pv: true }); D.notify(c, 'APPOINTMENT_CONFIRM', `Appointment confirmed: ${org.name}, ${s.slot_start.slice(0, 16).replace('T', ' ')} UTC.`);
    c.interventions.filter((i: any) => i.status === 'EXECUTED').forEach((i: any) => { i.status = 'SUCCEEDED'; i.outcome_success = true; }); c.barriers.forEach((b: any) => (b.resolved = true)); return D.detail(c, u);
  }),
  R('post', '/appointments/:id/reschedule', ({ u, params, body }) => { const c = D.CASES.find((k) => k.appointments.some((a: any) => a.id === params.id))!; const a = c.appointments.find((k: any) => k.id === params.id); const s = D.SLOTS.find((x) => x.id === body.new_slot_id) || fail(404, 'SLOT_NOT_FOUND', 'Slot not found'); if (D.BOOKED.has(s.id)) fail(409, 'SLOT_TAKEN', 'That slot was just taken');
    D.BOOKED.delete(a.slot_id); D.BOOKED.add(s.id); Object.assign(a, { slot_id: s.id, slot_start: s.slot_start, slot_end: s.slot_end, org_id: s.org_id, mode: s.mode, status: 'BOOKED' }); D.ev(c, 'APPOINTMENT_BOOKED', 'Appointment rescheduled', { ...actor(u), pv: true }); return D.detail(c, u); }),
  R('post', '/appointments/:id/attended', ({ u, params, body }) => { roles(u, 'CLINICIAN', 'COORDINATOR', 'SCREENING_WORKER'); const c = D.CASES.find((k) => k.appointments.some((a: any) => a.id === params.id)) || fail(404, 'APPOINTMENT_NOT_FOUND', 'Not found'); c.appointments.find((k: any) => k.id === params.id).status = 'ATTENDED';
    D.go(c, 'APPOINTMENT_ATTENDED', 'APPOINTMENT_ATTENDED', 'Appointment attended', { ...actor(u), detail: body.note, pv: true }); if (body.treatment_started) D.go(c, 'TREATMENT_OR_SURVEILLANCE_STARTED', 'TREATMENT_STARTED', 'Treatment / surveillance started', { ...actor(u), pv: true }); return D.detail(c, u); }),
  R('post', '/appointments/:id/missed', ({ u, params, body }) => { const c = D.CASES.find((k) => k.appointments.some((a: any) => a.id === params.id)) || fail(404, 'APPOINTMENT_NOT_FOUND', 'Not found'); c.appointments.find((k: any) => k.id === params.id).status = 'MISSED'; D.go(c, 'APPOINTMENT_MISSED', 'APPOINTMENT_MISSED', 'Appointment missed', { ...actor(u), detail: body.note, pv: true }); return D.detail(c, u); }),
  R('post', '/appointments/:id/cancel', ({ u, params, body }) => { const c = D.CASES.find((k) => k.appointments.some((a: any) => a.id === params.id)) || fail(404, 'APPOINTMENT_NOT_FOUND', 'Not found'); const a = c.appointments.find((k: any) => k.id === params.id); a.status = 'CANCELLED'; D.BOOKED.delete(a.slot_id); D.go(c, 'REFERRAL_ACCEPTED', 'APPOINTMENT_MISSED', 'Appointment cancelled', { ...actor(u), detail: body.reason, pv: true }); return D.detail(c, u); }),

  R('post', '/cases/:id/barriers/infer', ({ body }) => { const t = (body.free_text || '').toLowerCase(); const map: [string, string[]][] = [['WORK_TIMING', ['work', 'shift', 'wage', 'வேலை', 'काम']], ['DISTANCE', ['far', 'distance', 'தூரம்', 'दूर']], ['COST', ['money', 'cost', 'pay', 'செலவு', 'पैसे']], ['FEAR_STIGMA', ['afraid', 'fear', 'scared', 'பயம்', 'डर']], ['FORGOT', ['forgot', 'மறந்', 'भूल']]]; const hit = map.find(([, k]) => k.some((w) => t.includes(w)));
    return hit ? { category: hit[0], confidence: 0.82, matched_keywords: hit[1].filter((w) => t.includes(w)) } : { category: 'OTHER', confidence: 0.3, matched_keywords: [] }; }),
  R('post', '/cases/:id/barriers', ({ u, params, body }) => { const c = cs(params.id, u); const b = { id: uid('b'), category: body.category, free_text: body.free_text ?? null, reported_by: by(u), severity: body.severity ?? 2, reported_at: iso(nowMs()), resolved: false, inferred_confidence: null }; c.barriers.push(b);
    D.ev(c, 'BARRIER_REPORTED', `Barrier reported: ${body.category.replace(/_/g, ' ').toLowerCase()}`, { ...actor(u), detail: body.free_text, pv: true }); const rec = D.recommend(c, body.category); c.recommended = rec;
    c.interventions.push({ id: uid('iv'), barrier_report_id: b.id, type: rec.type, channel: rec.channel, status: 'PLANNED', planned_at: iso(nowMs()), executed_at: null, outcome_success: null, recommended_by: 'AI', rationale: { reasons: rec.reasons } }); D.ev(c, 'INTERVENTION_PLANNED', `Recovery suggested: ${rec.type.replace(/_/g, ' ').toLowerCase()}`, { type: 'AI' });
    if (['APPOINTMENT_MISSED', 'APPOINTMENT_BOOKED'].includes(c.status)) D.go(c, 'RECOVERY_IN_PROGRESS', 'INTERVENTION_PLANNED', 'Recovery in progress', { pv: true }); return { barrier: b, recommendation: rec, case: D.detail(c, u) }; }),
  R('post', '/cases/:id/interventions', ({ u, params, body }) => { roles(u, 'COORDINATOR', 'CLINICIAN'); const c = D.getCase(params.id); c.interventions.push({ id: uid('iv'), barrier_report_id: body.barrier_report_id ?? null, type: body.type, channel: body.channel, status: 'PLANNED', planned_at: iso(nowMs()), executed_at: null, outcome_success: null, recommended_by: body.accepted_recommendation ? 'AI' : 'HUMAN', rationale: { reasons: [body.accepted_recommendation ? 'AI suggestion accepted by a human' : 'Chosen by staff (AI suggestion overridden)', ...(body.note ? [body.note] : [])] } });
    D.ev(c, 'INTERVENTION_PLANNED', body.accepted_recommendation ? 'AI suggestion accepted' : 'AI suggestion overridden', { ...actor(u), detail: body.type }); c.recommended = null; return D.detail(c, u); }),
  R('post', '/interventions/:id/execute', ({ u, params, body }) => { roles(u, 'COORDINATOR', 'CLINICIAN'); const c = D.CASES.find((k) => k.interventions.some((i: any) => i.id === params.id)) || fail(404, 'INTERVENTION_NOT_FOUND', 'Not found'); const i = c.interventions.find((k: any) => k.id === params.id); i.status = 'EXECUTED'; i.executed_at = iso(nowMs());
    D.ev(c, 'INTERVENTION_EXECUTED', `Executed: ${i.type.replace(/_/g, ' ').toLowerCase()}`, { ...actor(u), detail: body.note }); if (i.type === 'EVENING_SLOT_OFFER' || i.type === 'SMS_REMINDER') D.notify(c, 'RECOVERY', i.type === 'EVENING_SLOT_OFFER' ? 'Evening slots are now available near you. Open the app to book.' : 'Reminder: please acknowledge your screening result.'); return i; }),
  R('post', '/interventions/:id/outcome', ({ u, params, body }) => { roles(u, 'COORDINATOR', 'CLINICIAN'); const c = D.CASES.find((k) => k.interventions.some((i: any) => i.id === params.id)) || fail(404, 'INTERVENTION_NOT_FOUND', 'Not found'); const i = c.interventions.find((k: any) => k.id === params.id); i.outcome_success = !!body.success; i.status = body.success ? 'SUCCEEDED' : 'FAILED'; return i; }),

  R('get', '/alerts', ({ u, q }) => { staff(u); const l = D.ALERTS.filter((a) => (!q.get('status') || a.status === q.get('status')) && (!q.get('severity') || a.severity === q.get('severity')) && (!q.get('alert_type') || a.alert_type === q.get('alert_type')) && (q.get('mine') !== 'true' || a.target_role === u.role || u.role === 'ADMIN')); return page(l, q); }),
  R('post', '/alerts/:id/acknowledge', ({ u, params }) => { staff(u); const a = D.ALERTS.find((x) => x.id === params.id) || fail(404, 'ALERT_NOT_FOUND', 'Not found'); a.status = 'ACKNOWLEDGED'; return a; }),
  R('post', '/alerts/:id/resolve', ({ u, params }) => { staff(u); const a = D.ALERTS.find((x) => x.id === params.id) || fail(404, 'ALERT_NOT_FOUND', 'Not found'); a.status = 'RESOLVED'; return a; }),

  R('get', '/analytics/summary', ({ u }) => { roles(u, 'ADMIN', 'COORDINATOR'); return analytics(); }),
  R('get', '/analytics/funnel', () => ({ stages: [['NOTIFIED', 'Notified', 1200, 0], ['ACK', 'Acknowledged', 1032, 14], ['CONSULTED', 'Consulted', 852, 17], ['REFERRED', 'Referred', 696, 18], ['BOOKED', 'Booked', 588, 16], ['ATTENDED', 'Attended', 492, 16], ['CLOSED', 'Closed', 396, 20]].map(([status_group, label, count, drop_pct]) => ({ status_group, label, count, drop_pct })) })),
  R('get', '/analytics/delays', () => ({ by_step: [['Notify', 2, 4, 6, 3], ['Acknowledge', 9, 30, 24, 12], ['Consult', 41, 96, 72, 18], ['Referral accept', 58, 140, 48, 44], ['Appointment', 210, 420, 168, 52]].map(([step, median_hours, p90_hours, sla_hours, breach_pct]) => ({ step, median_hours, p90_hours, sla_hours, breach_pct })) })),
  R('get', '/analytics/dropoff-reasons', () => ({ barriers: [['WORK_TIMING', 34, 68], ['DISTANCE', 22, 41], ['COST', 19, 54], ['FEAR_STIGMA', 15, 38], ['FAMILY_CARE_DUTY', 6, 45], ['FORGOT', 4, 80]].map(([category, pct, resolved_pct]) => ({ category, count: (pct as number) * 3, pct, resolved_pct })) })),
  R('get', '/analytics/bottlenecks', () => ({ providers: D.ORGS.filter((o) => o.id !== 'o_phc').map((o) => ({ org_id: o.id, org_name: o.name, service: o.services[0], pending_referrals: o.pending, avg_wait_days: o.wait, acceptance_rate: o.acc, severity: o.wait > 15 ? 'HIGH' : o.wait > 9 ? 'MEDIUM' : 'LOW' })), screening_centres: [{ org_id: 'o_phc', org_name: 'PHC Kolli Hills', median_result_notify_hours: 2.1, delayed_pct: 6 }, { org_id: 'o_lab', org_name: 'Kolli Lab', median_result_notify_hours: 19, delayed_pct: 41 }],
    insights: ['City Hospital A endocrinology holds 41 pending referrals with a 19-day wait and 52% acceptance. Re-routing to City Hospital B would cut median wait by about 13 days.', 'Kolli Lab notifies patients a median 19 h after results; 41% exceed the 6 h priority SLA.'] })),
  R('get', '/analytics/interventions', () => ({ by_type: [['EVENING_SLOT_OFFER', 64, 0.68], ['SMS_REMINDER', 210, 0.44], ['COORDINATOR_CALL', 88, 0.61], ['TELECONSULT_OFFER', 31, 0.52]].map(([type, executed, success_rate]) => ({ type, executed, success_rate })), by_channel: [['SMS', 240, 0.47], ['VOICE_CALL', 92, 0.55], ['COORDINATOR_CALL', 88, 0.61]].map(([channel, executed, success_rate]) => ({ channel, executed, success_rate })), before_after: {} })),
  R('get', '/analytics/fairness', () => ([{ dimension: 'language', groups: [['ta', 1.0, 92, 61, 190], ['hi', 0.9, 88, 58, 205], ['en', 1.1, 94, 66, 170]] }, { dimension: 'sex', groups: [['F', 1, 90, 62, 195], ['M', 1, 91, 63, 188]] }, { dimension: 'district', groups: [['Urban', 1, 91, 67, 160], ['Rural', 1, 79, 54, 240]] }, { dimension: 'age_band', groups: [['18-39', 1, 93, 64, 175], ['40-59', 1, 90, 62, 190], ['60+', 1, 84, 55, 225]] }].map((d) => ({ dimension: d.dimension, groups: d.groups.map(([key, , notified_in_sla_pct, closed_pct, median_time_to_care_hours]) => ({ key, cases: 300, notified_in_sla_pct, closed_pct, median_time_to_care_hours })) })))),
  R('get', '/analytics/evaluation', () => ({ simulated: true, n_cases: 1200, seed: 42, baseline: { closure_rate: 0.34, median_days_to_care: 38, appointment_completion: 0.46, notified_in_sla_pct: 52, unresolved_actionable_pct: 41 }, with_screen2care: { closure_rate: 0.65, median_days_to_care: 17, appointment_completion: 0.71, notified_in_sla_pct: 94, unresolved_actionable_pct: 18 } })),

  R('get', '/sim/state', () => ({ sim_now: iso(nowMs()), demo_mode: true })),
  R('post', '/sim/advance', ({ body }) => { S.hours += +body.hours || 0; const r = D.sweep(); return { sim_now: iso(nowMs()), ...r }; }),
  R('post', '/sim/reset', () => { D.seed(); return { ok: true }; }),
  R('post', '/sim/persona-login', ({ body }) => { const id = D.PERSONA_MAP[body.persona] || fail(404, 'USER_NOT_FOUND', 'Unknown persona'); return { access_token: `mock.${id}`, token_type: 'bearer', user: D.userMe(D.userById(id)) }; }, true),
  R('post', '/sim/patient-reply', ({ body }) => { const c = D.getCase(body.case_id); D.ev(c, 'NOTE_ADDED', 'Patient SMS reply', { actor: 'Patient', type: 'PATIENT', detail: body.text }); return { ok: true }; }),
  R('get', '/sim/outbox', ({ q }) => D.CASES.filter((c) => !q.get('patient_id') || c.patient_id === q.get('patient_id')).flatMap((c) => c.notifications).sort((a: any, b: any) => b.sent_at.localeCompare(a.sent_at))),
];
