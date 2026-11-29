// In-memory mock "backend" implementing contract v1.0 (doc 03). Deterministic; resets via /sim/reset.
import type * as T from '../api/types';

export const BASE = Date.UTC(2026, 10, 18, 9, 30);
export const S = { hours: 0, seq: 50, uid: 1 };
export const nowMs = () => BASE + S.hours * 36e5;
export const iso = (ms: number) => new Date(ms).toISOString().replace(/\.\d+Z$/, 'Z');
export const uid = (p = 'id') => `${p}_${(S.uid++).toString(36)}`;
export class MockErr extends Error { constructor(public status: number, public code: string, message: string, public details: any = {}) { super(message); } }
export const fail = (status: number, code: string, message: string, details?: any): never => { throw new MockErr(status, code, message, details); };

export const ORGS: any[] = [
  { id: 'o_phc', name: 'PHC Kolli Hills', org_type: 'PRIMARY_CARE', district: 'Namakkal', city: 'Kolli Hills', lat: 11.25, lng: 78.34, services: ['BP_CHECK', 'HBA1C'], languages_supported: ['en', 'ta'], cost_tier: 1, dist: 0, wait: 2, acc: 1, pending: 3 },
  { id: 'o_hA', name: 'City Hospital A', org_type: 'HOSPITAL', district: 'Namakkal', city: 'Namakkal', lat: 11.22, lng: 78.17, services: ['ENDOCRINOLOGY', 'CARDIOLOGY'], languages_supported: ['en', 'ta'], cost_tier: 1, dist: 9, wait: 19, acc: 0.52, pending: 41 },
  { id: 'o_hB', name: 'City Hospital B', org_type: 'HOSPITAL', district: 'Salem', city: 'Rasipuram', lat: 11.46, lng: 78.18, services: ['ENDOCRINOLOGY', 'CARDIOLOGY', 'GYNAECOLOGY_ONCOLOGY'], languages_supported: ['en', 'ta', 'hi'], cost_tier: 2, dist: 14, wait: 6, acc: 0.91, pending: 12 },
  { id: 'o_salem', name: 'GH Salem', org_type: 'SPECIALIST_CLINIC', district: 'Salem', city: 'Salem', lat: 11.66, lng: 78.14, services: ['GYNAECOLOGY_ONCOLOGY', 'COLPOSCOPY'], languages_supported: ['en', 'ta'], cost_tier: 1, dist: 38, wait: 11, acc: 0.74, pending: 22 },
];
const orgName = (id: string) => ORGS.find((o) => o.id === id)?.name ?? '—';

export const USERS: any[] = [
  { id: 'u_selvi', email: 'selvi@s2c.demo', full_name: 'Selvi', role: 'SCREENING_WORKER', org_id: 'o_phc', specialty: null, language: 'ta', patient_id: null },
  { id: 'u_arun', email: 'arun@s2c.demo', full_name: 'Dr Arun', role: 'CLINICIAN', org_id: 'o_phc', specialty: 'GENERAL_PRACTICE', language: 'en', patient_id: null },
  { id: 'u_kavya', email: 'kavya@s2c.demo', full_name: 'Dr Kavya', role: 'CLINICIAN', org_id: 'o_hB', specialty: 'ENDOCRINOLOGY', language: 'en', patient_id: null },
  { id: 'u_ramesh', email: 'ramesh@s2c.demo', full_name: 'Dr Ramesh', role: 'CLINICIAN', org_id: 'o_hA', specialty: 'ENDOCRINOLOGY', language: 'en', patient_id: null },
  { id: 'u_meena', email: 'meena@s2c.demo', full_name: 'Meena', role: 'COORDINATOR', org_id: 'o_phc', specialty: null, language: 'en', patient_id: null },
  { id: 'u_priya', email: 'priya@s2c.demo', full_name: 'Priya', role: 'ADMIN', org_id: null, specialty: null, language: 'en', patient_id: null },
  { id: 'u_ravi', email: 'ravi@s2c.demo', full_name: 'Ravi Kumar', role: 'PATIENT', org_id: null, specialty: null, language: 'ta', patient_id: 'p_ravi' },
  { id: 'u_lakshmi', email: 'lakshmi@s2c.demo', full_name: 'Lakshmi Devi', role: 'PATIENT', org_id: null, specialty: null, language: 'ta', patient_id: 'p_lakshmi' },
  { id: 'u_farid', email: 'farid@s2c.demo', full_name: 'Farid Ahmed', role: 'PATIENT', org_id: null, specialty: null, language: 'hi', patient_id: 'p_farid' },
];
export const PERSONA_MAP: Record<string, string> = { ravi: 'u_ravi', lakshmi: 'u_lakshmi', farid: 'u_farid', dr_arun: 'u_arun', coord_meena: 'u_meena', admin_priya: 'u_priya', worker_selvi: 'u_selvi', dr_kavya: 'u_kavya', dr_ramesh: 'u_ramesh' };
export const userById = (id: string | null) => USERS.find((u) => u.id === id);
export const userMe = (u: any): T.UserMe => ({ id: u.id, email: u.email, full_name: u.full_name, role: u.role, org_id: u.org_id, org_name: u.org_id ? orgName(u.org_id) : null, patient_id: u.patient_id, language: u.language });

const P = (id: string, n: number, name: string, sex: any, age: number, area: string, lang: T.Language, ch: T.Channel, smart: boolean, occ: string, phone: string): any => ({ id, mrn: `S2C-${String(n).padStart(6, '0')}`, full_name: name, sex, age_years: age, phone, village_or_area: area, district: 'Namakkal', preferred_language: lang, preferred_channel: ch, alt_channels: ['VOICE_CALL'], lat: 11.25, lng: 78.34, has_smartphone: smart, has_caregiver: false, caregiver_name: null, occupation_type: occ, literacy_level: 'LOW', consent_notifications: true, consent_share_across_providers: true, consent_analytics: true });
export let PATIENTS: any[] = [];
export const mask = (p: string) => p.slice(0, 2) + '••••••' + p.slice(-2);
export const patientSummary = (p: any): T.PatientSummary => ({ id: p.id, mrn: p.mrn, full_name: p.full_name, age_years: p.age_years, sex: p.sex, phone_masked: mask(p.phone), village_or_area: p.village_or_area, district: p.district, preferred_language: p.preferred_language, preferred_channel: p.preferred_channel });
export const patientDetail = (p: any): T.PatientDetail => { const { phone, ...rest } = p; return { ...rest, ...patientSummary(p) }; };

// ---------- Programs & rules (demo thresholds: configurable, to be validated by clinical governance) ----------
export const PROGRAMS: any[] = [
  { code: 'DIABETES', name: 'Diabetes screening', confirmatory_test_name: 'Fasting plasma glucose + HbA1c (lab)', specialty: 'ENDOCRINOLOGY', input_fields: [
    { key: 'test_type', label: 'Test type', type: 'select', options: ['HBA1C', 'RBS', 'FBS'], required: true },
    { key: 'hba1c', label: 'HbA1c (%)', type: 'number', min: 3, max: 18, step: 0.1, show_if: { test_type: 'HBA1C' } },
    { key: 'rbs', label: 'Random blood sugar (mg/dL)', type: 'number', min: 30, max: 700, show_if: { test_type: 'RBS' } },
    { key: 'fbs', label: 'Fasting blood sugar (mg/dL)', type: 'number', min: 30, max: 700, show_if: { test_type: 'FBS' } },
    { key: 'symptoms', label: 'Symptoms present', type: 'multiselect', options: ['EXCESS_THIRST', 'FREQUENT_URINATION', 'BLURRED_VISION', 'WEIGHT_LOSS', 'VOMITING', 'DROWSINESS'] } ] },
  { code: 'HYPERTENSION', name: 'Hypertension screening', confirmatory_test_name: 'Repeat BP on 2 separate days / ambulatory BP', specialty: 'CARDIOLOGY', input_fields: [
    { key: 'sbp', label: 'Systolic BP (mmHg)', type: 'number', min: 60, max: 280, required: true },
    { key: 'dbp', label: 'Diastolic BP (mmHg)', type: 'number', min: 30, max: 180, required: true },
    { key: 'symptoms', label: 'Symptoms present', type: 'multiselect', options: ['HEADACHE', 'CHEST_PAIN', 'BREATHLESSNESS', 'VISION_CHANGES'] } ] },
  { code: 'CERVICAL_CANCER', name: 'Cervical cancer screening', confirmatory_test_name: 'Colposcopy ± biopsy', specialty: 'GYNAECOLOGY_ONCOLOGY', input_fields: [
    { key: 'method', label: 'Screening method', type: 'select', options: ['VIA', 'PAP', 'HPV_DNA'], required: true },
    { key: 'result', label: 'Result', type: 'select', options: ['NEGATIVE', 'HPV_POSITIVE_NORMAL_CYTOLOGY', 'POSITIVE', 'ABNORMAL_CELLS', 'HIGH_GRADE'], required: true } ] },
];
const SLA: any = {
  URGENT: { notify: 1, ack: 4, consult: 24, confirm_test: 48, referral_accept: 12, appointment: 72, closure: 720 },
  PRIORITY: { notify: 6, ack: 24, consult: 72, confirm_test: 168, referral_accept: 48, appointment: 168, closure: 1080 },
  ROUTINE_FOLLOWUP: { notify: 24, ack: 72, consult: 168, confirm_test: 336, referral_accept: 72, appointment: 336, closure: 1080 },
};
export const programInfo = (code: string) => { const p = PROGRAMS.find((x) => x.code === code) || fail(404, 'PROGRAM_NOT_FOUND', 'Unknown program'); return { code, name: p.name, input_fields: p.input_fields, confirmatory_test_name: p.confirmatory_test_name, sla_hours: SLA, explainer_preview: {} }; };
const STEP: Record<string, string> = { RESULT_RECORDED: 'notify', PATIENT_NOTIFIED: 'ack', PATIENT_ACKNOWLEDGED: 'consult', CONSULTATION_PENDING: 'consult', CONSULTED: 'confirm_test', CONFIRMATORY_TEST_PENDING: 'confirm_test', CONFIRMATORY_TEST_DONE: 'referral_accept', REFERRAL_PENDING: 'referral_accept', REFERRAL_ACCEPTED: 'appointment', APPOINTMENT_BOOKED: 'appointment', APPOINTMENT_MISSED: 'appointment', RECOVERY_IN_PROGRESS: 'appointment' };

export function interpret(code: string, v: any): { level: T.ActionabilityLevel; reasons: string[] } {
  const r = (level: T.ActionabilityLevel, reason: string) => ({ level, reasons: [reason] });
  if (code === 'DIABETES') {
    const h = +v.hba1c, rb = +v.rbs, f = +v.fbs, sy: string[] = v.symptoms || [];
    if (h >= 12 || rb >= 400 || (rb >= 300 && sy.includes('VOMITING'))) return r('URGENT', 'Very high glucose (rule D_URGENT_1)');
    if (h >= 9 || rb >= 300 || f >= 200) return r('PRIORITY', 'High glucose (rule D_PRIORITY_1)');
    if ((h >= 6.5 && h < 9) || (f >= 126 && f < 200) || (rb >= 200 && rb < 300)) return r('ROUTINE_FOLLOWUP', 'Elevated glucose (rule D_ROUTINE_1)');
    return r('NORMAL', 'Within normal range (rule D_NORMAL)');
  }
  if (code === 'HYPERTENSION') {
    const s = +v.sbp, d = +v.dbp;
    if (s >= 180 || d >= 120) return r('URGENT', 'Systolic ≥180 or diastolic ≥120 (rule H_URGENT_1)');
    if (s >= 160 || d >= 100) return r('PRIORITY', 'Reading ≥160/100 (rule H_PRIORITY_1)');
    if (s >= 140 || d >= 90) return r('ROUTINE_FOLLOWUP', 'Reading ≥140/90 (rule H_ROUTINE_1)');
    return r('NORMAL', 'Within normal range (rule H_NORMAL)');
  }
  if (v.result === 'HIGH_GRADE') return r('URGENT', 'High-grade finding (rule C_URGENT_1)');
  if (v.result === 'POSITIVE' || v.result === 'ABNORMAL_CELLS') return r('PRIORITY', 'Positive / abnormal cells (rule C_PRIORITY_1)');
  if (v.result === 'HPV_POSITIVE_NORMAL_CYTOLOGY') return r('ROUTINE_FOLLOWUP', 'HPV positive, normal cytology (rule C_ROUTINE_1)');
  return r('NORMAL', 'Negative (rule C_NORMAL)');
}

// ---------- Case store ----------
export let CASES: any[] = []; export let ALERTS: any[] = []; export let SLOTS: any[] = []; export const BOOKED = new Set<string>(); export const IDEM = new Map<string, any>();
export const getCase = (id: string) => CASES.find((c) => c.id === id) || fail(404, 'CASE_NOT_FOUND', 'Case not found');
const progName = (code: string) => PROGRAMS.find((p) => p.code === code)?.name.replace(' screening', '') ?? code;

export function ev(c: any, event_type: string, title: string, o: any = {}) {
  c.timeline.push({ id: uid('ev'), event_type, from_status: o.from ?? null, to_status: o.to ?? null, actor_name: o.actor ?? 'System', actor_type: o.type ?? 'SYSTEM', occurred_at: iso(nowMs()), title, detail: o.detail ?? null, payload: o.payload ?? {}, visible_to_patient: !!o.pv });
}
export function go(c: any, to: T.CaseStatus, event_type: string, title: string, o: any = {}) {
  const from = c.status; c.status = to; const k = STEP[to];
  c.due_at = k ? nowMs() + (SLA[c.actionability]?.[k] ?? 168) * 36e5 : null;
  ev(c, event_type, title, { ...o, from, to });
}
export function raise(c: any | null, alert_type: T.AlertType, severity: any, title: string, detail: string, target_role: T.Role = 'CLINICIAN') {
  ALERTS.unshift({ id: uid('al'), case_id: c?.id ?? null, case_number: c?.case_number ?? null, alert_type, severity, status: 'OPEN', title, detail, raised_at: iso(nowMs()), target_role });
  if (c) ev(c, 'ALERT_RAISED', title, { detail });
}
const L: any = {
  en: { URGENT: 'urgent follow-up', PRIORITY: 'a follow-up visit soon', ROUTINE_FOLLOWUP: 'a routine follow-up check', NORMAL: 'no further action' },
  ta: { URGENT: 'உடனடி பின்தொடர்வு', PRIORITY: 'விரைவில் மருத்துவ சந்திப்பு', ROUTINE_FOLLOWUP: 'வழக்கமான தொடர் பரிசோதனை', NORMAL: 'மேலதிக நடவடிக்கை' },
  hi: { URGENT: 'तुरंत अनुवर्ती कार्रवाई', PRIORITY: 'जल्द डॉक्टर से मुलाकात', ROUTINE_FOLLOWUP: 'नियमित अनुवर्ती जाँच', NORMAL: 'आगे कोई कार्रवाई' },
};
const PN: any = { DIABETES: { en: 'diabetes', ta: 'நீரிழிவு', hi: 'मधुमेह' }, HYPERTENSION: { en: 'blood pressure', ta: 'இரத்த அழுத்தம்', hi: 'रक्तचाप' }, CERVICAL_CANCER: { en: 'cervical', ta: 'கர்ப்பப்பை வாய்', hi: 'गर्भाशय ग्रीवा' } };
const NS: any = { talk: { en: 'talk to a doctor', ta: 'மருத்துவரிடம் பேசுங்கள்', hi: 'डॉक्टर से बात करें' }, book: { en: 'book or attend your appointment', ta: 'உங்கள் நேரத்தைப் பதிவு செய்யுங்கள் அல்லது வாருங்கள்', hi: 'अपना अपॉइंटमेंट बुक करें या उसमें जाएँ' }, follow: { en: 'follow your care team’s advice', ta: 'உங்கள் மருத்துவக் குழுவின் ஆலோசனையைப் பின்பற்றுங்கள்', hi: 'अपनी देखभाल टीम की सलाह मानें' } };
export function explain(c: any, lang: T.Language): T.Explain {
  const p = PATIENTS.find((x) => x.id === c.patient_id); const n = p.full_name.split(' ')[0]; const lv = L[lang][c.actionability]; const pr = PN[c.program_code][lang];
  const k = ['PATIENT_NOTIFIED', 'PATIENT_ACKNOWLEDGED', 'CONSULTATION_PENDING', 'RESULT_RECORDED'].includes(c.status) ? 'talk' : ['REFERRAL_PENDING', 'REFERRAL_ACCEPTED', 'APPOINTMENT_BOOKED', 'APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(c.status) ? 'book' : 'follow';
  const next = NS[k][lang]; const urgent = c.actionability === 'URGENT' ? { en: ' Please contact the clinic today.', ta: ' இன்றே மருத்துவமனையைத் தொடர்பு கொள்ளுங்கள்.', hi: ' कृपया आज ही क्लिनिक से संपर्क करें।' }[lang] : '';
  const text = { en: `${n}, your ${pr} screening result needs ${lv}. This is not a diagnosis. Next step: ${next}.${urgent}`, ta: `${n}, உங்கள் ${pr} பரிசோதனை முடிவுக்கு ${lv} தேவை. இது நோய் கண்டறிதல் அல்ல. அடுத்த படி: ${next}.${urgent}`, hi: `${n}, आपकी ${pr} जाँच के परिणाम के लिए ${lv} ज़रूरी है। यह निदान नहीं है। अगला कदम: ${next}।${urgent}` }[lang];
  return { language: lang, text, audio_url: null, reading_level: 'Grade 4', urgency_phrase: c.actionability === 'URGENT' ? urgent.trim() : '', next_step: next };
}
export function notify(c: any, purpose: string, custom?: string) {
  const p = PATIENTS.find((x) => x.id === c.patient_id);
  const n = { id: uid('nt'), case_id: c.id, patient_id: p.id, channel: p.preferred_channel, language: p.preferred_language, purpose, rendered_text: custom ?? explain(c, p.preferred_language).text, audio_url: null, status: 'DELIVERED', sent_at: iso(nowMs()), acknowledged_at: null, attempt_no: c.notifications.filter((x: any) => x.purpose === purpose).length + 1 };
  c.notifications.push(n); ev(c, 'NOTIFICATION_SENT', `Notification sent via ${p.preferred_channel} (${p.preferred_language})`, { detail: n.rendered_text, pv: true }); return n;
}
export function openCase(patient: any, program_code: string, raw: any, user: any, notes?: string) {
  const { level, reasons } = interpret(program_code, raw); const org = user?.org_id ?? 'o_phc';
  const num = `C-2026-${String(++S.seq).padStart(6, '0')}`;
  const c: any = { id: uid('case'), case_number: num, patient_id: patient.id, program_code, program_name: PROGRAMS.find((p) => p.code === program_code).name, status: 'RESULT_RECORDED', actionability: level, is_urgent: level === 'URGENT', is_escalated: false, owner_id: null, org_id: org, origin_org_id: org, due_at: null, opened_at: nowMs(),
    screening: { id: uid('sc'), program_code, performed_at: iso(nowMs()), org_name: orgName(org), raw_values: raw, actionability: level, reasons },
    risk: { score: 0, band: 'LOW', factors: [] }, notifications: [], consultations: [], tests: [], referrals: [], appointments: [], barriers: [], interventions: [], timeline: [], closure: null, recommended: null };
  ev(c, 'CASE_OPENED', 'Screening result recorded', { actor: user?.full_name, type: 'USER', detail: reasons[0] + (notes ? ` · ${notes}` : ''), pv: true });
  if (level === 'NORMAL') { go(c, 'CLOSED_NOT_ACTIONABLE', 'CASE_CLOSED', 'Closed – result normal, no action needed', { pv: true }); notify(c, 'RESULT_NOTICE'); c.due_at = null; }
  else {
    const arun = USERS.find((u) => u.id === 'u_arun'); c.owner_id = arun.id; ev(c, 'OWNER_ASSIGNED', `Owner assigned: ${arun.full_name}`, { detail: 'Auto-assigned by program pathway' });
    const hi = level === 'URGENT' || level === 'PRIORITY'; c.risk = { score: level === 'URGENT' ? 0.86 : hi ? 0.71 : 0.34, band: level === 'URGENT' ? 'HIGH' : hi ? 'HIGH' : 'MEDIUM', factors: [{ factor: 'Daily-wage work', contribution: 0.22, direction: 'UP' }, { factor: 'No smartphone', contribution: 0.14, direction: 'UP' }, { factor: 'Reachable by SMS in own language', contribution: 0.1, direction: 'DOWN' }] };
    go(c, 'PATIENT_NOTIFIED', 'NOTIFICATION_SENT', 'Patient informed', { pv: true }); notify(c, level === 'URGENT' ? 'URGENT' : 'RESULT_NOTICE');
    if (level === 'URGENT') raise(c, 'URGENT_RESULT', 'CRITICAL', `URGENT result: ${patient.full_name}`, `${reasons[0]}. Contact the patient today. (Rule-based; no AI involved.)`);
  }
  CASES.unshift(c); return c;
}

// ---------- Views ----------
export const NEXT: Record<string, string> = { RESULT_RECORDED: 'Notify the patient', PATIENT_NOTIFIED: 'Waiting for patient to acknowledge', PATIENT_ACKNOWLEDGED: 'Hold consultation', CONSULTATION_PENDING: 'Complete the consultation', CONSULTED: 'Order test or create referral', CONFIRMATORY_TEST_PENDING: 'Record test result', CONFIRMATORY_TEST_DONE: 'Create referral', REFERRAL_PENDING: 'Waiting for specialist to accept', REFERRAL_ACCEPTED: 'Book appointment', APPOINTMENT_BOOKED: 'Attend appointment', APPOINTMENT_MISSED: 'Find out what stopped the patient', RECOVERY_IN_PROGRESS: 'Recovery action in progress', APPOINTMENT_ATTENDED: 'Record treatment start', TREATMENT_OR_SURVEILLANCE_STARTED: 'Authorize closure' };
const PNEXT: Record<string, string> = { RESULT_RECORDED: 'We will tell you soon', PATIENT_NOTIFIED: 'Please confirm you understand', PATIENT_ACKNOWLEDGED: 'Talk to a doctor', CONSULTATION_PENDING: 'A doctor will contact you', CONSULTED: 'Your doctor is arranging the next step', CONFIRMATORY_TEST_PENDING: 'Go for your confirming test', CONFIRMATORY_TEST_DONE: 'Your doctor is choosing a specialist', REFERRAL_PENDING: 'Specialist is being arranged', REFERRAL_ACCEPTED: 'Book your appointment', APPOINTMENT_BOOKED: 'Attend your appointment', APPOINTMENT_MISSED: 'Tell us what stopped you', RECOVERY_IN_PROGRESS: 'Choose a new time', APPOINTMENT_ATTENDED: 'Your care is being set up', TREATMENT_OR_SURVEILLANCE_STARTED: 'Continue your care plan' };
export function summary(c: any, patientView = false): T.CaseSummary {
  const closed = c.status.startsWith('CLOSED_'); const od = !closed && c.due_at != null && c.due_at < nowMs(); const o = userById(c.owner_id);
  return { id: c.id, case_number: c.case_number, patient: patientSummary(PATIENTS.find((p) => p.id === c.patient_id)), program_code: c.program_code, program_name: c.program_name, status: c.status, status_label: STATUS_LABELS[c.status], actionability: c.actionability, is_urgent: c.is_urgent, is_escalated: c.is_escalated,
    owner: o ? { id: o.id, full_name: o.full_name, role: o.role } : null, current_org_name: orgName(c.org_id), current_step_due_at: c.due_at ? iso(c.due_at) : null, is_overdue: od, overdue_hours: od ? Math.round((nowMs() - c.due_at) / 36e5) : 0,
    risk_band: patientView ? null : c.risk.band, opened_at: iso(c.opened_at), days_open: Math.floor((nowMs() - c.opened_at) / 864e5), next_action: (patientView ? PNEXT : NEXT)[c.status] ?? 'Nothing pending' };
}
export const STATUS_LABELS: Record<string, string> = { RESULT_RECORDED: 'Result recorded', PATIENT_NOTIFIED: 'Patient informed', PATIENT_ACKNOWLEDGED: 'Patient acknowledged', CONSULTATION_PENDING: 'Consultation pending', CONSULTED: 'Consulted', CONFIRMATORY_TEST_PENDING: 'Confirmatory test pending', CONFIRMATORY_TEST_DONE: 'Confirmatory test done', REFERRAL_PENDING: 'Referral awaiting acceptance', REFERRAL_ACCEPTED: 'Referral accepted', APPOINTMENT_BOOKED: 'Appointment booked', APPOINTMENT_MISSED: 'Appointment missed', RECOVERY_IN_PROGRESS: 'Recovery in progress', APPOINTMENT_ATTENDED: 'Appointment attended', TREATMENT_OR_SURVEILLANCE_STARTED: 'Care started', CLOSED_COMPLETED: 'Closed – completed', CLOSED_NOT_ACTIONABLE: 'Closed – not actionable', CLOSED_PATIENT_DECLINED: 'Closed – patient declined', CLOSED_UNREACHABLE: 'Closed – unreachable', CLOSED_TRANSFERRED: 'Closed – transferred', CLOSED_OTHER: 'Closed – other' };
export const ANY_OF = ['PATIENT_ATTENDED_SPECIALIST', 'TREATMENT_STARTED', 'SURVEILLANCE_SCHEDULED', 'NORMAL_CONFIRMATORY_RESULT'];
export function closureCheck(c: any) {
  const sat: string[] = []; if (c.appointments.some((a: any) => a.status === 'ATTENDED')) sat.push('PATIENT_ATTENDED_SPECIALIST');
  if (['TREATMENT_OR_SURVEILLANCE_STARTED'].includes(c.status) || c.closure) sat.push('TREATMENT_STARTED'); if (c.tests.some((t: any) => t.result_interpretation === 'NORMAL')) sat.push('NORMAL_CONFIRMATORY_RESULT');
  return { can_close: sat.length > 0, satisfied: sat, missing: ANY_OF.filter((e) => !sat.includes(e)), suggested_closure_type: 'CLOSED_COMPLETED' };
}
export function allowed(c: any, u: any): T.AllowedAction[] {
  const a: T.AllowedAction[] = []; const closed = c.status.startsWith('CLOSED_'); const s = c.status; if (closed) return a;
  if (u.role === 'PATIENT') {
    if (s === 'PATIENT_NOTIFIED') a.push('ACKNOWLEDGE'); if (['PATIENT_NOTIFIED', 'PATIENT_ACKNOWLEDGED'].includes(s)) a.push('REQUEST_CONSULT');
    if (['REFERRAL_ACCEPTED', 'APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(s)) a.push('BOOK_APPOINTMENT'); if (['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS', 'REFERRAL_ACCEPTED', 'APPOINTMENT_BOOKED'].includes(s)) a.push('REPORT_BARRIER'); return a;
  }
  a.push('ADD_NOTE', 'ESCALATE'); const clin = u.role === 'CLINICIAN', coord = u.role === 'COORDINATOR' || u.role === 'ADMIN';
  if (coord || clin) a.push('REASSIGN_OWNER'); if (u.role === 'SCREENING_WORKER') return a.filter((x) => x === 'ADD_NOTE');
  if (['PATIENT_NOTIFIED', 'PATIENT_ACKNOWLEDGED'].includes(s)) a.push('REQUEST_CONSULT');
  if (clin) {
    if (c.consultations.some((x: any) => x.status !== 'COMPLETED' && x.consult_type === 'PATIENT_CLINICIAN')) a.push('COMPLETE_CONSULT');
    if (['CONSULTED'].includes(s)) a.push('ORDER_TEST'); if (['CONSULTED', 'CONFIRMATORY_TEST_DONE', 'REFERRAL_PENDING'].includes(s) && !c.referrals.some((r: any) => r.status === 'PENDING')) a.push('CREATE_REFERRAL');
    if (s === 'CONFIRMATORY_TEST_PENDING') a.push('RECORD_TEST_RESULT');
    if (s === 'REFERRAL_PENDING' && c.referrals.some((r: any) => r.status === 'PENDING' && r.to_org_id === u.org_id)) a.push('ACCEPT_REFERRAL', 'REJECT_REFERRAL');
    if (s === 'APPOINTMENT_BOOKED') a.push('MARK_ATTENDED', 'MARK_MISSED');
  }
  if ((coord || clin) && ['REFERRAL_ACCEPTED', 'APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(s)) a.push('BOOK_APPOINTMENT');
  if ((coord || clin) && ['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS', 'APPOINTMENT_BOOKED'].includes(s)) a.push('REPORT_BARRIER');
  if ((coord || clin) && c.interventions.some((i: any) => i.status === 'PLANNED')) a.push('EXECUTE_INTERVENTION');
  if (u.role !== 'ADMIN' && (clin || coord) && closureCheck(c).can_close) a.push('PROPOSE_CLOSURE'); if ((clin || u.role === 'ADMIN') && closureCheck(c).can_close) a.push('CLOSE_CASE');
  return a;
}
const out = (x: any, k: string, f: (v: any) => any) => (x[k] || []).map(f);
export function detail(c: any, u: any): T.CaseDetail {
  const pv = u.role === 'PATIENT'; const base = summary(c, pv);
  return { ...base,
    screening: c.screening, notifications: c.notifications.map((n: any) => ({ ...n })), tests: c.tests.map((t: any) => ({ ...t, org_name: t.org_id ? orgName(t.org_id) : null })),
    consultations: c.consultations.map((x: any) => ({ ...x, from_clinician: userById(x.from_id)?.full_name ?? null, to_clinician: userById(x.to_id)?.full_name ?? null })),
    referrals: c.referrals.map((r: any) => ({ ...r, from_org_name: orgName(r.from_org_id), to_org_name: orgName(r.to_org_id), to_clinician: userById(r.to_clinician_id)?.full_name ?? null })),
    appointments: c.appointments.map((a: any) => ({ ...a, org_name: orgName(a.org_id) })), barriers: c.barriers, interventions: pv ? [] : c.interventions,
    alerts: pv ? [] : ALERTS.filter((a) => a.case_id === c.id), timeline: c.timeline.filter((e: any) => !pv || e.visible_to_patient).slice().reverse(),
    allowed_actions: allowed(c, u), risk: pv ? { score: null, band: null, top_factors: [] } : { score: c.risk.score, band: c.risk.band, top_factors: c.risk.factors }, recommended_intervention: pv ? null : c.recommended,
    closure: c.closure } as any;
}

// ---------- Slots / providers ----------
export function buildSlots() {
  SLOTS = []; const day0 = Math.floor(BASE / 864e5) * 864e5;
  ORGS.forEach((o) => { for (let d = 1; d <= 21; d++) [[4.5, 'IN_PERSON', false], [7, 'IN_PERSON', false], [12.5, 'IN_PERSON', true], [14.5, 'TELE', true]].forEach(([h, mode, eve], k) => {
    const s = day0 + d * 864e5 + (h as number) * 36e5; const clin = USERS.find((u) => u.org_id === o.id && u.role === 'CLINICIAN');
    SLOTS.push({ id: `s_${o.id}_${d}_${k}`, org_id: o.id, org_name: o.name, clinician_name: clin?.full_name ?? null, slot_start: iso(s), slot_end: iso(s + 18e5), mode, is_evening: eve }); }); });
}
export function providerOptions(c: any, specialty?: string): T.ProviderOption[] {
  const spec = specialty || PROGRAMS.find((p) => p.code === c.program_code).specialty; const p = PATIENTS.find((x) => x.id === c.patient_id);
  const list = ORGS.filter((o) => o.services.includes(spec)).map((o) => {
    const comp = [
      { name: 'distance', value: Math.max(0, 1 - o.dist / 50), weight: 0.2, note: `${o.dist} km from patient` },
      { name: 'wait_time', value: Math.max(0, 1 - o.wait / 25), weight: 0.3, note: `~${o.wait} days average wait, ${o.pending} referrals pending` },
      { name: 'cost', value: 1 - (o.cost_tier - 1) / 2, weight: 0.1, note: ['Free / public', 'Subsidised', 'Private'][o.cost_tier - 1] },
      { name: 'language', value: o.languages_supported.includes(p.preferred_language) ? 1 : 0, weight: 0.15, note: o.languages_supported.includes(p.preferred_language) ? 'Speaks patient language' : 'Language mismatch' },
      { name: 'acceptance_rate', value: o.acc, weight: 0.2, note: `${Math.round(o.acc * 100)}% of referrals accepted` },
      { name: 'availability', value: Math.max(0, 1 - o.wait / 20), weight: 0.05, note: 'Next slot availability' }];
    const score = comp.reduce((s, x) => s + x.value * x.weight, 0); const ns = SLOTS.find((s) => s.org_id === o.id && !BOOKED.has(s.id) && Date.parse(s.slot_start) > nowMs());
    return { org_id: o.id, org_name: o.name, org_type: o.org_type, distance_km: o.dist, est_wait_days: o.wait, cost_tier: o.cost_tier, est_cost_inr: [0, 150, 600][o.cost_tier - 1], languages: o.languages_supported, next_slot: ns?.slot_start ?? null, acceptance_rate: o.acc, rank: 0,
      explanation: { score: +score.toFixed(2), components: comp, summary: `${o.name}: ${o.dist} km, ~${o.wait} d wait, ${Math.round(o.acc * 100)}% acceptance.` } } as T.ProviderOption; });
  const sc = c.screening; const detail = (sc?.reasons ?? []).join('; ');
  list.forEach((x) => Object.assign(x, { specialty: spec, condition: c.program_name, condition_code: c.program_code, condition_detail: detail, actionability: c.actionability }));
  list.sort((a, b) => b.explanation.score - a.explanation.score).forEach((x, i) => (x.rank = i + 1)); return list;
}

// ---------- Recovery ----------
const REC: any = { WORK_TIMING: ['EVENING_SLOT_OFFER', 'Evening slots fit shift workers: similar patients rebooked 68% of the time.'], DISTANCE: ['NEARER_PROVIDER_OFFER', 'A nearer provider reduces travel burden.'], COST: ['COST_SUPPORT_INFO', 'Cost support info resolved 54% of cost barriers.'], FEAR_STIGMA: ['COORDINATOR_CALL', 'A personal call from a coordinator helps with fear and stigma.'], FAMILY_CARE_DUTY: ['TELECONSULT_OFFER', 'Tele-consult avoids travel for carers.'], FORGOT: ['SMS_REMINDER', 'A reminder SMS resolves most missed visits caused by forgetting.'] };
export function recommend(c: any, category: string): T.InterventionRecommendation {
  const p = PATIENTS.find((x) => x.id === c.patient_id); const [type, why] = REC[category] ?? ['COORDINATOR_CALL', 'A coordinator call is the safe default.'];
  return { type, channel: type === 'EVENING_SLOT_OFFER' ? 'SMS' : p.preferred_channel, confidence: 0.78, reasons: [why, `Barrier reported: ${category.replace(/_/g, ' ').toLowerCase()}`, 'Thompson-sampling channel stats for this patient segment'], alternatives: [{ type: 'COORDINATOR_CALL', channel: 'COORDINATOR_CALL', confidence: 0.52 }, { type: 'TELECONSULT_OFFER', channel: 'APP', confidence: 0.41 }].filter((x) => x.type !== type) as any } as any;
}
export function sweep() {
  let alerts = 0, touched = 0;
  CASES.forEach((c) => {
    if (c.status.startsWith('CLOSED_')) return;
    const appt = c.appointments.find((a: any) => a.status === 'BOOKED');
    if (appt && Date.parse(appt.slot_end) < nowMs()) { appt.status = 'MISSED'; go(c, 'APPOINTMENT_MISSED', 'APPOINTMENT_MISSED', 'Appointment missed', { pv: true }); touched++; raise(c, 'PATIENT_UNREACHABLE', 'WARNING', `Missed appointment: ${PATIENTS.find((p) => p.id === c.patient_id).full_name}`, 'Ask the patient what stopped them and plan recovery.', 'COORDINATOR'); alerts++; }
    if (c.due_at && c.due_at < nowMs() && !ALERTS.some((a) => a.case_id === c.id && a.alert_type === 'OVERDUE_STEP' && a.status === 'OPEN')) {
      raise(c, 'OVERDUE_STEP', 'WARNING', `Overdue: ${NEXT[c.status] ?? c.status}`, `Step SLA breached for ${c.case_number}.`, 'COORDINATOR'); alerts++; touched++;
      if (c.status === 'PATIENT_NOTIFIED' && !c.interventions.length) { c.interventions.push({ id: uid('iv'), type: 'SMS_REMINDER', channel: 'SMS', status: 'PLANNED', planned_at: iso(nowMs()), executed_at: null, outcome_success: null, recommended_by: 'AI', rationale: { reasons: ['Patient has not acknowledged within SLA'] } }); ev(c, 'INTERVENTION_PLANNED', 'Reminder planned (AI suggestion)', { type: 'AI' }); }
    }
    if (!c.owner_id && !ALERTS.some((a) => a.case_id === c.id && a.alert_type === 'UNASSIGNED_CASE' && a.status === 'OPEN')) { raise(c, 'UNASSIGNED_CASE', 'WARNING', `Unassigned case ${c.case_number}`, 'No owner assigned.', 'COORDINATOR'); alerts++; }
  });
  return { alerts_created: alerts, cases_touched: touched };
}

// ---------- Seed ----------
export function seed() {
  S.hours = 0; S.seq = 50; S.uid = 1; BOOKED.clear(); IDEM.clear(); ALERTS = []; CASES = [];
  PATIENTS = [P('p_ravi', 123, 'Ravi Kumar', 'M', 52, 'Kolli Hills', 'ta', 'SMS', false, 'DAILY_WAGE', '9876543212'), P('p_lakshmi', 124, 'Lakshmi Devi', 'F', 44, 'Valavanthi', 'ta', 'VOICE_CALL', true, 'HOMEMAKER', '9840011122'), P('p_farid', 125, 'Farid Ahmed', 'M', 61, 'Rasipuram', 'hi', 'SMS', true, 'RETIRED', '9790055531'), P('p_geetha', 126, 'Geetha R', 'F', 57, 'Namakkal', 'ta', 'SMS', true, 'SALARIED', '9944433321'), P('p_murugan', 127, 'Murugan S', 'M', 48, 'Sendamangalam', 'ta', 'SMS', false, 'FARMER', '9600012345'), P('p_anbu', 128, 'Anbu Selvan', 'M', 39, 'Kolli Hills', 'ta', 'SMS', false, 'DAILY_WAGE', '9500044411')];
  buildSlots(); const selvi = userById('u_selvi'), arun = userById('u_arun'), kavya = userById('u_kavya'), meena = userById('u_meena');
  const pat = (id: string) => PATIENTS.find((p) => p.id === id);
  // Ravi – HbA1c 9.4, waiting for acknowledgement
  openCase(pat('p_ravi'), 'DIABETES', { test_type: 'HBA1C', hba1c: 9.4 }, selvi);
  // Lakshmi – cervical, referral awaiting acceptance at GH Salem (clinician needed: Kavya's org differs, so referral targets Hospital B)
  const l = openCase(pat('p_lakshmi'), 'CERVICAL_CANCER', { method: 'VIA', result: 'POSITIVE' }, selvi); l.notifications[0].acknowledged_at = iso(nowMs());
  go(l, 'PATIENT_ACKNOWLEDGED', 'PATIENT_ACKNOWLEDGED', 'Patient acknowledged', { type: 'PATIENT', actor: 'Lakshmi Devi', pv: true }); go(l, 'CONSULTED', 'CONSULT_COMPLETED', 'Consultation completed', { actor: 'Dr Arun', type: 'USER', pv: true }); l.owner_id = 'u_meena';
  const opts = providerOptions(l); l.referrals.push({ id: uid('rf'), status: 'PENDING', from_org_id: 'o_phc', to_org_id: 'o_hB', to_clinician_id: null, specialty_required: 'GYNAECOLOGY_ONCOLOGY', urgency: 'PRIORITY', reason: 'VIA positive: colposcopy needed', clinical_summary: 'VIA positive. Needs colposcopy ± biopsy.', created_at: iso(nowMs()), accept_by: iso(nowMs() + 48 * 36e5), responded_at: null, rejection_reason: null, matched_by_ai: true, match_explanation: opts[0].explanation });
  go(l, 'REFERRAL_PENDING', 'REFERRAL_CREATED', 'Referral sent to City Hospital B', { actor: 'Dr Arun', type: 'USER' });
  // Geetha – appointment booked tomorrow (goes MISSED after +3d)
  const g = openCase(pat('p_geetha'), 'HYPERTENSION', { sbp: 148, dbp: 92 }, selvi); g.owner_id = 'u_kavya'; g.org_id = 'o_hB'; go(g, 'REFERRAL_ACCEPTED', 'REFERRAL_ACCEPTED', 'Referral accepted by Dr Kavya', { actor: 'Dr Kavya', type: 'USER' });
  const sl = SLOTS.find((s) => s.org_id === 'o_hB' && s.id.endsWith('_1_0'))!; BOOKED.add(sl.id);
  g.appointments.push({ id: uid('ap'), slot_id: sl.id, status: 'BOOKED', appointment_type: 'SPECIALIST_CONSULT', org_id: 'o_hB', clinician_name: 'Dr Kavya', slot_start: sl.slot_start, slot_end: sl.slot_end, mode: 'IN_PERSON', travel_distance_km: 14, est_cost_inr: 150 });
  go(g, 'APPOINTMENT_BOOKED', 'APPOINTMENT_BOOKED', 'Appointment booked', { pv: true });
  // Murugan – consulted, waiting for referral
  const m = openCase(pat('p_murugan'), 'DIABETES', { test_type: 'HBA1C', hba1c: 9.0 }, selvi); go(m, 'PATIENT_ACKNOWLEDGED', 'PATIENT_ACKNOWLEDGED', 'Patient acknowledged', { type: 'PATIENT', actor: 'Murugan S', pv: true }); go(m, 'CONSULTED', 'CONSULT_COMPLETED', 'Consultation completed', { actor: 'Dr Arun', type: 'USER', pv: true });
  // Anbu – unassigned & already overdue
  const a = openCase(pat('p_anbu'), 'DIABETES', { test_type: 'HBA1C', hba1c: 7.1 }, selvi); a.owner_id = null; a.timeline = a.timeline.filter((e: any) => e.event_type !== 'OWNER_ASSIGNED'); a.due_at = nowMs() - 5 * 36e5;
  raise(a, 'UNASSIGNED_CASE', 'WARNING', `Unassigned case ${a.case_number}`, 'No owner assigned.', 'COORDINATOR'); void arun; void kavya; void meena;
}
seed();
