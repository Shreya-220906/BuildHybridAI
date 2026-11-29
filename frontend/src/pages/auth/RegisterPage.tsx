import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useRegister } from '../../api/hooks';
import type { RegisterInput } from '../../api/types';
import { Ecg, LanguageSwitch, Logo } from '../../components/common';
import { ROLE_HOME } from '../../lib/constants';

type Form = { full_name: string; email: string; password: string; confirm: string; phone: string; sex: string; date_of_birth: string; village_or_area: string; district: string; preferred_language: string; preferred_channel: string; has_smartphone: boolean; consent_notifications: boolean };
const EMPTY: Form = { full_name: '', email: '', password: '', confirm: '', phone: '', sex: '', date_of_birth: '', village_or_area: '', district: '', preferred_language: 'en', preferred_channel: 'SMS', has_smartphone: false, consent_notifications: true };
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export default function RegisterPage() {
  const { t } = useTranslation(); const nav = useNavigate(); const reg = useRegister(); const [f, setF] = useState<Form>(EMPTY); const [errs, setErrs] = useState<Record<string, string>>({}); const [serverErr, setServerErr] = useState('');
  const set = (k: keyof Form, v: any) => { setF({ ...f, [k]: v }); if (errs[k]) setErrs({ ...errs, [k]: '' }); };
  const validate = () => {
    const e: Record<string, string> = {}; const need = (k: keyof Form, label: string) => { if (!String(f[k]).trim()) e[k] = t('staff:register.required', { label }); };
    need('full_name', t('staff:register.fullName')); need('email', t('staff:register.email')); need('password', t('staff:register.password')); need('phone', t('staff:register.phone')); need('sex', t('staff:register.sex')); need('date_of_birth', t('staff:register.dob'));
    if (!e.email && !EMAIL.test(f.email.trim())) e.email = t('staff:worker.vOption', { label: t('staff:register.email') });
    if (!e.password && (f.password.length < 8 || /^\d+$/.test(f.password) || /^[A-Za-z]+$/.test(f.password))) e.password = t('staff:register.passwordHint');
    if (!e.password && f.confirm !== f.password) e.confirm = t('staff:register.mismatch');
    if (!e.phone && !/^\+?\d{10,13}$/.test(f.phone.replace(/[\s-]/g, ''))) e.phone = t('staff:worker.vOption', { label: t('staff:register.phone') });
    if (!e.date_of_birth && (new Date(f.date_of_birth) > new Date() || Number.isNaN(Date.parse(f.date_of_birth)))) e.date_of_birth = t('staff:worker.vOption', { label: t('staff:register.dob') });
    return e;
  };
  const submit = (ev: React.FormEvent) => {
    ev.preventDefault(); setServerErr(''); const e = validate(); setErrs(e); if (Object.keys(e).length) return;
    const body: RegisterInput = { full_name: f.full_name.trim(), email: f.email.trim().toLowerCase(), password: f.password, phone: f.phone.trim(), sex: f.sex as any, date_of_birth: f.date_of_birth, village_or_area: f.village_or_area.trim(), district: f.district.trim(), preferred_language: f.preferred_language as any, preferred_channel: f.preferred_channel as any, has_smartphone: f.has_smartphone, consent_notifications: f.consent_notifications };
    reg.mutate(body, { onSuccess: (r) => nav(ROLE_HOME[r.user.role as keyof typeof ROLE_HOME], { replace: true }), onError: (x) => { const fe = (x.details as any)?.field as string | undefined; if (fe && fe in f) setErrs({ [fe]: x.message }); else setServerErr(x.message); } });
  };
  const field = (k: keyof Form, label: string, type = 'text', extra: any = {}) => <div><label className="label" htmlFor={`rg-${k}`}>{label} *</label><input id={`rg-${k}`} className={`input${errs[k] ? ' !border-urgent' : ''}`} type={type} value={f[k] as string} aria-invalid={!!errs[k]} onChange={(e) => set(k, e.target.value)} {...extra} />{errs[k] && <p className="mt-1 text-sm text-urgent" role="alert">{errs[k]}</p>}</div>;
  return <div className="relative mx-auto grid max-w-6xl gap-10 px-5 py-8 lg:grid-cols-[1fr_1.2fr] lg:items-start lg:py-[6vh]">
    <div className="lg:col-span-2 flex items-center justify-between"><Logo /><LanguageSwitch /></div>
    <section className="hero-glow rounded-3xl border border-line/80 p-6 sm:p-8"><Ecg /><h1 className="mt-4 text-4xl leading-[1.08] text-grad">{t('staff:register.title')}</h1><p className="mt-4 text-lg text-mute">{t('staff:register.sub')}</p><p className="mt-4 text-sm text-mute">{t('staff:register.staffNote')}</p></section>
    <section><form className="card-glow" onSubmit={submit} noValidate>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="sm:col-span-2">{field('full_name', t('staff:register.fullName'), 'text', { autoComplete: 'name' })}</div>
        {field('email', t('staff:register.email'), 'email', { autoComplete: 'email' })}{field('phone', t('staff:register.phone'), 'tel', { autoComplete: 'tel', inputMode: 'tel' })}
        {field('password', t('staff:register.password'), 'password', { autoComplete: 'new-password' })}{field('confirm', t('staff:register.confirm'), 'password', { autoComplete: 'new-password' })}
        <p className="sm:col-span-2 -mt-1 text-xs text-mute">{t('staff:register.passwordHint')}</p>
        <div><label className="label" htmlFor="rg-sex">{t('staff:register.sex')} *</label><select id="rg-sex" className={`input${errs.sex ? ' !border-urgent' : ''}`} value={f.sex} onChange={(e) => set('sex', e.target.value)}><option value="">{t('staff:ui.select')}</option>{[['M', 'sexM'], ['F', 'sexF'], ['O', 'sexO']].map(([v, k]) => <option key={v} value={v}>{t(`staff:register.${k}`)}</option>)}</select>{errs.sex && <p className="mt-1 text-sm text-urgent" role="alert">{errs.sex}</p>}</div>
        {field('date_of_birth', t('staff:register.dob'), 'date', { max: new Date().toISOString().slice(0, 10) })}
        <div><label className="label" htmlFor="rg-vil">{t('staff:register.village')}</label><input id="rg-vil" className="input" value={f.village_or_area} onChange={(e) => set('village_or_area', e.target.value)} /></div>
        <div><label className="label" htmlFor="rg-dist">{t('staff:register.district')}</label><input id="rg-dist" className="input" value={f.district} onChange={(e) => set('district', e.target.value)} /></div>
        <div><label className="label" htmlFor="rg-lang">{t('staff:register.language')}</label><select id="rg-lang" className="input" value={f.preferred_language} onChange={(e) => set('preferred_language', e.target.value)}><option value="en">English</option><option value="ta">தமிழ்</option><option value="hi">हिन्दी</option></select></div>
        <div><label className="label" htmlFor="rg-ch">{t('staff:register.channel')}</label><select id="rg-ch" className="input" value={f.preferred_channel} onChange={(e) => set('preferred_channel', e.target.value)}>{['SMS', 'VOICE_CALL', 'APP', 'WHATSAPP'].map((c) => <option key={c} value={c}>{c.replace('_', ' ')}</option>)}</select></div>
        <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" checked={f.has_smartphone} onChange={(e) => set('has_smartphone', e.target.checked)} /> {t('staff:register.smartphone')}</label>
        <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" checked={f.consent_notifications} onChange={(e) => set('consent_notifications', e.target.checked)} /> {t('staff:register.consentNotify')}</label>
      </div>
      {(serverErr || Object.values(errs).some(Boolean)) && <p className="mt-3 text-sm text-urgent" role="alert">{serverErr || t('staff:register.invalid')}</p>}
      <button className="btn btn-primary mt-5 w-full" disabled={reg.isPending}>{reg.isPending ? t('staff:register.creating') : t('staff:register.submit')}</button>
      <p className="mt-4 text-center text-sm text-mute">{t('staff:register.haveAccount')} <Link className="text-brand underline" to="/login">{t('staff:register.signIn')}</Link></p></form></section></div>;
}
