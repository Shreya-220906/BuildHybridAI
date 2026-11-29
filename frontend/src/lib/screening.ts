import i18n from '../i18n';
import type { InputField, ProgramInfo } from '../api/types';
import { fieldLabel } from './dyn';

type Values = Record<string, any>;
const blank = (v: any) => v === '' || v == null || (Array.isArray(v) && v.length === 0);
const t = (k: string, o?: Record<string, any>) => i18n.t(k, o) as string;

/** A field is shown when all of its show_if conditions hold (same rule the backend applies). */
export const isShown = (f: InputField, values: Values) => !f.show_if || Object.entries(f.show_if).every(([k, v]) => values[k] === v);

/** Exactly what is sent to the backend: only fields that exist for this program, are currently shown, and are not blank.
 *  A value left over from a hidden field (e.g. HbA1c after switching to RBS) is never submitted. */
export function cleanValues(program: ProgramInfo | undefined, values: Values): Values {
  const out: Values = {};
  if (!program) return out;
  for (const f of program.input_fields) {
    if (!isShown(f, values)) continue;
    const v = values[f.key];
    if (!blank(v)) out[f.key] = v;
  }
  return out;
}

/** Client-side mirror of the backend validation (required / number range / allowed options). Returns field key → message. */
export function validateValues(program: ProgramInfo, values: Values): Record<string, string> {
  const errs: Record<string, string> = {};
  for (const f of program.input_fields) {
    if (!isShown(f, values)) continue;
    const label = fieldLabel(f.key, f.label); const v = values[f.key];
    if (blank(v)) { if (f.required || f.show_if) errs[f.key] = t('staff:worker.vRequired', { label }); continue; }
    if (f.type === 'number') {
      const n = typeof v === 'number' ? v : Number(v);
      if (!Number.isFinite(n)) errs[f.key] = t('staff:worker.vNumber', { label });
      else if ((f.min != null && n < f.min) || (f.max != null && n > f.max)) errs[f.key] = t('staff:worker.vRange', { label, min: f.min, max: f.max });
    } else if (f.type === 'select' && !(f.options ?? []).includes(v)) errs[f.key] = t('staff:worker.vOption', { label });
  }
  return errs;
}

/** Turns an ApiError (or anything thrown) into a headline plus optional detail lines for the form's error banner. */
export function describeSubmitError(e: any): { title: string; details: string[] } {
  const status: number | undefined = e?.status; const raw = e?.details?.errors;
  const details: string[] = Array.isArray(raw) ? raw.map((x: any) => typeof x === 'string' ? x : x?.msg ? `${(x.loc ?? []).filter((l: string) => l !== 'body').join(' → ')}${x.loc?.length ? ': ' : ''}${x.msg}` : '').filter(Boolean) : [];
  if (status == null || e?.code === 'NETWORK_ERROR') return { title: t('staff:worker.errNetwork'), details: [] };
  if (status === 401 || status === 403) return { title: t('staff:worker.errForbidden'), details: [] };
  if (status >= 500) return { title: t('staff:worker.errServer'), details: [] };
  return { title: e?.message || t('staff:worker.saveFailed'), details: details.length > 1 || (details.length === 1 && details[0] !== e?.message) ? details : [] };
}

/** crypto.randomUUID() only exists in secure contexts (https / localhost); fall back so submit also works over plain http. */
export function newIdempotencyKey(): string {
  const c: Crypto | undefined = (globalThis as any).crypto;
  if (c && typeof c.randomUUID === 'function') return c.randomUUID();
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (ch) => { const r = (Math.random() * 16) | 0; return (ch === 'x' ? r : (r & 0x3) | 0x8).toString(16); });
}
