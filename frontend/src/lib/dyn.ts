import i18n from '../i18n';
import en from '../i18n/en.json';
import { human } from './constants';

/** Translation helpers for codes and backend-provided text (the API sends English; the UI localises what it can map). */
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 70);
const codeOf = (s: string) => s.trim().toUpperCase().replace(/[\s-]+/g, '_');
const has = (k: string) => i18n.exists(k);
const tr = (k: string, o?: Record<string, any>) => i18n.t(k, o) as string;

/** Enum code → localised label (falls back to a humanised English label). */
export const enumLabel = (code?: string | null): string => {
  if (code == null || code === '') return '—';
  for (const k of [`staff:enum.${code}`, `barriers:${code}`]) if (has(k)) return tr(k);
  return human(code);
};
/** Staff status label for a case status code. */
export const statusLabel = (code: string, fallback?: string) => has(`staff:st.${code}`) ? tr(`staff:st.${code}`) : fallback ?? human(code);
export const levelText = (level: string) => has(`staff:level.${level}`) ? tr(`staff:level.${level}`) : human(level);
export const roleText = (role: string) => has(`staff:role.${role}`) ? tr(`staff:role.${role}`) : human(role);
export const programText = (code: string, fallback?: string) => has(`staff:programName.${code}`) ? tr(`staff:programName.${code}`) : fallback ?? human(code);
export const fieldLabel = (key: string, fallback: string) => has(`staff:field.${key}`) ? tr(`staff:field.${key}`) : fallback;
export const langName = (l: string) => ({ en: 'English', ta: 'தமிழ்', hi: 'हिन्दी' } as Record<string, string>)[l] ?? l.toUpperCase();

const NEXT_REV: Record<string, string> = Object.fromEntries(Object.entries((en as any).staff.next).map(([k, v]) => [v as string, k]));
/** Next-step text for a case (staff voice or patient voice). */
export const nextAction = (status: string, fallback: string, patient = false) => {
  const ns = patient ? 'patient:pnext' : 'staff:next';
  if (has(`${ns}.${status}`)) return tr(`${ns}.${status}`);
  if (fallback === 'Nothing pending') return tr(`${ns}.NONE`);
  return fallback;
};

const PATTERNS: [RegExp, string, ((m: string[]) => Record<string, string>)][] = [
  [/^URGENT result: (.+)$/, 'urgentResult', (m) => ({ a: m[1] })],
  [/^Missed appointment: (.+)$/, 'missedAppt', (m) => ({ a: m[1] })],
  [/^Unassigned case (.+)$/, 'unassignedCase', (m) => ({ a: m[1] })],
  [/^Overdue: (.+)$/, 'overdue', (m) => ({ a: NEXT_REV[m[1]] ? tr(`staff:next.${NEXT_REV[m[1]]}`) : m[1] })],
  [/^Escalated: (.+)$/, 'escalatedCase', (m) => ({ a: m[1] })],
  [/^Referral rejected: (.+)$/, 'referralRejectedCase', (m) => ({ a: m[1] })],
  [/^Referral rejected by (.+)$/, 'referralRejectedBy', (m) => ({ a: m[1] })],
  [/^Owner assigned: (.+)$/, 'ownerAssigned', (m) => ({ a: m[1] })],
  [/^Notification sent via (\w+) \((\w+)\)$/, 'notifSent', (m) => ({ a: enumLabel(m[1]), b: langName(m[2]) })],
  [/^Barrier reported: (.+)$/, 'barrierReported', (m) => ({ a: enumLabel(codeOf(m[1])) })],
  [/^Executed: (.+)$/, 'executed', (m) => ({ a: enumLabel(codeOf(m[1])) })],
  [/^Recovery suggested: (.+)$/, 'recoverySuggested', (m) => ({ a: enumLabel(codeOf(m[1])) })],
  [/^Closure proposed: (.+)$/, 'closureProposed', (m) => ({ a: statusLabel(m[1], m[1]) })],
  [/^Test result: (.+)$/, 'testResult', (m) => ({ a: enumLabel(m[1]) })],
  [/^(.+) needs a call$/, 'needsCall', (m) => ({ a: m[1] })],
  [/^Step SLA breached for (.+)\.$/, 'slaBreached', (m) => ({ a: m[1] })],
  [/^(.+)\. Re-match options are ready\.$/, 'rejectedReMatch', (m) => ({ a: m[1] })],
  [/^(.+)\. Contact the patient today\. \(Rule-based; no AI involved\.\)$/, 'reasonContact', (m) => ({ a: dyn(m[1]) })],
  [/^([\d.]+) km from patient$/, 'kmFromPatient', (m) => ({ a: m[1] })],
  [/^~([\d.]+) days average wait, (\d+) referrals pending$/, 'avgWait', (m) => ({ a: m[1], b: m[2] })],
  [/^(\d+)% of referrals accepted$/, 'pctAccepted', (m) => ({ a: m[1] })],
  [/^(.+): ([\d.]+) km, ~([\d.]+) d wait, (\d+)% acceptance\.$/, 'providerSummary', (m) => ({ a: m[1], b: m[2], c: m[3], d: m[4] })],
  [/^Case (\S+) created, owner (.+), patient notified via (\w+) in (\w+)\.$/, 'caseOwnerLine', (m) => ({ a: m[1], b: m[2], c: enumLabel(m[3]), d: has(`staff:lang.${m[4]}`) ? tr(`staff:lang.${m[4]}`) : m[4] })],
];
/** Localise a backend-provided sentence when we recognise it; otherwise show it as sent. */
export function dyn(s?: string | null): string {
  if (!s) return s ?? '';
  const rule = s.match(/^(.*) \(rule ([A-Z0-9_]+)\)$/);
  if (rule) return `${dyn(rule[1])} ${tr('staff:dynp.ruleSuffix', { a: rule[2] })}`;
  const k = `staff:dyn.${slug(s)}`;
  if (has(k)) return tr(k);
  for (const [re, key, args] of PATTERNS) { const m = s.match(re); if (m) return tr(`staff:dynp.${key}`, args(m)); }
  if (s === 'Normal result. Case closed as not actionable; patient notified.') return tr('staff:worker.msgNormal');
  return s;
}
