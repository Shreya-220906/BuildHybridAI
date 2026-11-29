import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useTranslation } from 'react-i18next';
import { Field } from '../common';
import { enumLabel } from '../../lib/dyn';

const schema = z.object({
  full_name: z.string().min(2, 'staff:form.fullNameErr'), sex: z.enum(['M', 'F', 'O']), date_of_birth: z.string().min(1, 'staff:form.required'),
  phone: z.string().regex(/^\d{10}$/, 'staff:form.mobileErr'), village_or_area: z.string().min(2, 'staff:form.required'), district: z.string().min(2, 'staff:form.required'),
  preferred_language: z.enum(['en', 'ta', 'hi']), preferred_channel: z.enum(['SMS', 'VOICE_CALL', 'APP', 'WHATSAPP']), occupation_type: z.string().min(1),
  has_smartphone: z.boolean(), consent_notifications: z.literal(true, { errorMap: () => ({ message: 'staff:form.consentErr' }) }),
  consent_share_across_providers: z.boolean(), consent_analytics: z.boolean(),
});
export type PatientFormValues = z.infer<typeof schema>;
/** Consent is shown in the UI language first (bold), then the other two languages so it can be read to the patient in theirs. */
const LANGS = ['en', 'ta', 'hi'] as const;
export function PatientForm({ onSubmit, busy }: { onSubmit: (v: PatientFormValues) => void; busy?: boolean }) {
  const { t, i18n } = useTranslation(); const { register, handleSubmit, formState: { errors } } = useForm<PatientFormValues>({ resolver: zodResolver(schema), defaultValues: { sex: 'M', preferred_language: 'ta', preferred_channel: 'SMS', occupation_type: 'DAILY_WAGE', has_smartphone: false, consent_notifications: true as any, consent_share_across_providers: true, consent_analytics: false, district: 'Namakkal' } });
  const err = (k: keyof PatientFormValues) => errors[k] && <p className="mt-1 text-sm text-urgent">{t(errors[k]!.message as string)}</p>;
  return (
    <form onSubmit={handleSubmit(onSubmit)} className="grid gap-x-4 gap-y-1 md:grid-cols-2" noValidate>
      <div><Field label={t('staff:form.fullName')}><input className="input" {...register('full_name')} /></Field>{err('full_name')}</div>
      <div><Field label={t('staff:form.mobile')}><input className="input" inputMode="numeric" {...register('phone')} /></Field>{err('phone')}</div>
      <Field label={t('staff:form.sex')}><select className="input" {...register('sex')}>{['M', 'F', 'O'].map((x) => <option key={x} value={x}>{enumLabel(x)}</option>)}</select></Field>
      <div><Field label={t('staff:form.dob')}><input className="input" type="date" {...register('date_of_birth')} /></Field>{err('date_of_birth')}</div>
      <div><Field label={t('staff:form.village')}><input className="input" {...register('village_or_area')} /></Field>{err('village_or_area')}</div>
      <div><Field label={t('staff:form.district')}><input className="input" {...register('district')} /></Field>{err('district')}</div>
      <Field label={t('staff:form.prefLang')}><select className="input" {...register('preferred_language')}><option value="ta">தமிழ்</option><option value="hi">हिन्दी</option><option value="en">English</option></select></Field>
      <Field label={t('staff:form.prefChannel')}><select className="input" {...register('preferred_channel')}>{['SMS', 'VOICE_CALL', 'APP', 'WHATSAPP'].map((x) => <option key={x} value={x}>{enumLabel(x)}</option>)}</select></Field>
      <Field label={t('staff:form.occupation')}><select className="input" {...register('occupation_type')}>{['DAILY_WAGE', 'SALARIED', 'HOMEMAKER', 'FARMER', 'STUDENT', 'RETIRED', 'OTHER'].map((o) => <option key={o} value={o}>{enumLabel(o)}</option>)}</select></Field>
      <label className="mt-8 flex items-center gap-2 text-sm"><input type="checkbox" className="h-5 w-5 accent-teal-400" {...register('has_smartphone')} />{t('staff:form.smartphone')}</label>
      <fieldset className="card mt-4 md:col-span-2"><legend className="px-1 font-display text-lg">{t('staff:form.consentTitle')}</legend>
        {(['consent_notifications', 'consent_share_across_providers', 'consent_analytics'] as const).map((k, i) => (
          <label key={k} className="mt-3 flex items-start gap-3"><input type="checkbox" className="mt-1 h-5 w-5 accent-teal-400" {...register(k)} />
            <span><b className="text-sm">{t(`staff:form.consent${i}`)}</b><br /><span className="text-sm text-mute">{LANGS.filter((l) => l !== i18n.language).map((l) => <span key={l} className="block">{t(`staff:form.consent${i}`, { lng: l })}</span>)}</span></span></label>))}
        {err('consent_notifications')}</fieldset>
      <div className="md:col-span-2 mt-3"><button className="btn btn-primary" disabled={busy}>{busy ? t('staff:ui.saving') : t('staff:nav.register')}</button></div>
    </form>
  );
}
