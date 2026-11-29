import { ReactNode, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Modal, Field } from '../common';
import { enumLabel } from '../../lib/dyn';

export interface FieldDef { name: string; label: string; type?: 'text' | 'textarea' | 'select' | 'number' | 'datetime-local'; options?: (string | { value: string; label: string })[]; required?: boolean; placeholder?: string; default?: any }
/** Generic form-in-a-modal used by every action modal (order test, escalate, reject referral …). */
export function FormModal({ open, onClose, title, fields, submitLabel, onSubmit, busy, children, error }:
  { open: boolean; onClose: () => void; title: string; fields: FieldDef[]; submitLabel?: string; onSubmit: (v: Record<string, any>) => void; busy?: boolean; children?: ReactNode; error?: ReactNode }) {
  const { t } = useTranslation();
  const init = () => Object.fromEntries(fields.map((f) => [f.name, f.default ?? '']));
  const [v, setV] = useState<Record<string, any>>(init);
  useEffect(() => { if (open) setV(init()); /* eslint-disable-next-line */ }, [open]);
  const ok = fields.every((f) => !f.required || String(v[f.name] ?? '').trim() !== '');
  return (
    <Modal open={open} onClose={onClose} title={title}>
      {children}
      <div onKeyDown={(e) => e.key === 'Enter' && (e.target as HTMLElement).tagName === 'INPUT' && ok && !busy && onSubmit(v)}>
        {fields.map((f) => <Field key={f.name} label={f.label + (f.required ? ' *' : '')}>
          {f.type === 'textarea' ? <textarea className="input py-2" rows={3} value={v[f.name]} placeholder={f.placeholder} onChange={(e) => setV({ ...v, [f.name]: e.target.value })} />
            : f.type === 'select' ? <select className="input" value={v[f.name]} onChange={(e) => setV({ ...v, [f.name]: e.target.value })}>{!f.default && <option value="">{t('staff:ui.select')}</option>}{f.options!.map((o) => { const x = typeof o === 'string' ? { value: o, label: enumLabel(o) } : o; return <option key={x.value} value={x.value}>{x.label}</option>; })}</select>
              : <input className="input" type={f.type || 'text'} value={v[f.name]} placeholder={f.placeholder} onChange={(e) => setV({ ...v, [f.name]: e.target.value })} />}
        </Field>)}
      </div>
      {error}
      <div className="mt-5 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button><button className="btn btn-primary" disabled={!ok || busy} onClick={() => onSubmit(v)}>{busy ? t('staff:ui.saving') : submitLabel ?? t('common:save')}</button></div>
    </Modal>
  );
}
