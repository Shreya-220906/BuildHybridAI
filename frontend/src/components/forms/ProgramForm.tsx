import clsx from 'clsx';
import type { InputField, ProgramInfo, Preview } from '../../api/types';
import { ActionabilityChip, Field } from '../common';
import { useTranslation } from 'react-i18next';
import { dyn, enumLabel, fieldLabel } from '../../lib/dyn';

const visible = (f: InputField, values: Record<string, any>) => !f.show_if || Object.entries(f.show_if).every(([k, v]) => values[k] === v);

/** Renders any program from its input_fields config (show_if supported) — this is what makes "one platform, many programs" real on the UI side. */
export function DynamicProgramForm({ program, values, onChange, errors = {} }: { program: ProgramInfo; values: Record<string, any>; onChange: (v: Record<string, any>) => void; errors?: Record<string, string> }) {
  const { t } = useTranslation(); const set = (k: string, v: any) => onChange({ ...values, [k]: v });
  return <div>{program.input_fields.filter((f) => visible(f, values)).map((f) => (
    <Field key={f.key} label={fieldLabel(f.key, f.label) + (f.required ? ' *' : '')}>
      {f.type === 'select' ? <select className={clsx('input', errors[f.key] && '!border-urgent')} aria-invalid={!!errors[f.key]} value={values[f.key] ?? ''} onChange={(e) => set(f.key, e.target.value)}><option value="">{t('staff:ui.select')}</option>{f.options!.map((o) => <option key={o} value={o}>{enumLabel(o)}</option>)}</select>
        : f.type === 'multiselect' ? <div className="flex flex-wrap gap-2">{f.options!.map((o) => { const on = (values[f.key] || []).includes(o); return <button type="button" key={o} className={clsx('pill', on && 'pill-on')} aria-pressed={on} onClick={() => set(f.key, on ? values[f.key].filter((x: string) => x !== o) : [...(values[f.key] || []), o])}>{enumLabel(o)}</button>; })}</div>
          : <input className={clsx('input', errors[f.key] && '!border-urgent')} aria-invalid={!!errors[f.key]} type={f.type === 'number' ? 'number' : 'text'} min={f.min} max={f.max} step={f.step} value={values[f.key] ?? ''} onChange={(e) => set(f.key, f.type === 'number' && e.target.value !== '' ? Number(e.target.value) : e.target.value)} />}
      {errors[f.key] && <span className="mt-1 block text-sm text-urgent" role="alert">{errors[f.key]}</span>}
    </Field>))}</div>;
}
export function LivePreviewBanner({ preview, loading }: { preview?: Preview; loading?: boolean }) {
  const { t } = useTranslation();
  if (!preview || preview.valid === false || !preview.actionability) return <div className="mt-4 rounded-xl border border-line p-4 text-mute">{t('staff:form.preview')}</div>;
  return <div className={clsx('mt-4 rounded-xl border p-4', preview.actionability === 'URGENT' ? 'border-urgent/60 bg-urgent/10' : 'border-line bg-s2/50', loading && 'opacity-60')} aria-live="polite">
    <div className="flex items-center gap-2"><span className="text-sm text-mute">{t('staff:form.resultLbl')}</span><ActionabilityChip level={preview.actionability} /></div>
    <p className="mt-1 text-sm">{preview.reasons.map(dyn).join(' · ')}</p>
    <p className="mt-2 text-xs text-mute">{t('staff:form.ruleBased')}</p></div>;
}
