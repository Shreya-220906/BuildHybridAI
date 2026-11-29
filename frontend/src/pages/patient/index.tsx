import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import * as H from '../../api/hooks';
import type { CaseSummary, InterventionRecommendation } from '../../api/types';
import { Async, EmptyState, ErrorState, LanguageSwitch, LoadingSkeleton } from '../../components/common';
import { BarrierQuestion, ConsentToggles, NextStepCard, RecoveryOfferCard, ResultExplainerCard, UnderstandingCheck } from '../../components/patient';
import { CaseProgressStepper, CaseTimeline } from '../../components/cases/core';
import { SlotPicker } from '../../components/referral';
import { useAuthStore } from '../../store/authStore';
import { useUiStore } from '../../store/uiStore';
import { fmtDateTime } from '../../lib/format';
import { dyn, enumLabel, langName, programText } from '../../lib/dyn';
import { PROGRAM_SPECIALTY } from '../../lib/constants';

function useActive() { const q = H.useMyPatientCases(); const list = q.data ?? []; return { q, active: list.find((c) => !c.status.startsWith('CLOSED_')) ?? list[0] }; }

function CaseBlock({ id, full }: { id: string; full?: boolean }) {
  const { t } = useTranslation('patient'); const nav = useNavigate(); const lang = useUiStore((s) => s.language); const toast = useUiStore((s) => s.toast);
  const cq = H.useCase(id); const ex = H.useExplain(id, lang); const ack = H.useAcknowledge(); const consult = H.useRequestConsult();
  if (cq.isLoading || ex.isLoading) return <LoadingSkeleton rows={3} />; if (cq.error || !cq.data) return <ErrorState error={cq.error} retry={cq.refetch} />;
  const c = cq.data; const can = (a: string) => c.allowed_actions.includes(a as any); const note = [...c.notifications].reverse().find((n) => !n.acknowledged_at) ?? c.notifications[c.notifications.length - 1];
  const appt = c.appointments.find((a) => a.status === 'BOOKED');
  const cta = can('BOOK_APPOINTMENT') ? { label: t('book'), onClick: () => nav(`/patient/book/${c.id}`) } : can('REQUEST_CONSULT') ? { label: t('talkDoctor'), onClick: () => consult.mutate({ id: c.id, consult_type: 'PATIENT_CLINICIAN', mode: 'TELE', reason: 'Patient asked to talk about the screening result' }, { onSuccess: (r) => nav(`/patient/consult/${r.id}`) }) } : c.consultations[0] ? { label: t('talkDoctor'), onClick: () => nav(`/patient/consult/${c.consultations[0].id}`) } : undefined;
  return <div className="space-y-4"><div className="flex flex-wrap items-center gap-2 text-sm"><span className="chip text-brand border-brand/40 bg-brand/10">{t('forCondition')} {programText(c.program_code, c.program_name)}</span><span className="text-mute">{c.case_number}</span></div>{ex.data && <ResultExplainerCard explain={ex.data} level={c.actionability} />}
    {can('ACKNOWLEDGE') && note && <UnderstandingCheck busy={ack.isPending} onAnswer={(understood) => ack.mutate({ notificationId: note.id, understood }, { onSuccess: () => toast(t('thanks')) })} />}
    <NextStepCard c={c} primaryCta={cta} />
    {appt && <div className="card"><div className="text-sm text-mute">{t('upcoming')}</div><div className="font-display text-xl">{appt.org_name}</div><div>{fmtDateTime(appt.slot_start)} · {appt.mode === 'TELE' ? t('tele') : t('staff:ui.km', { n: appt.travel_distance_km })}</div></div>}
    {full && <div className="card"><CaseProgressStepper status={c.status} patient /><div className="mt-4"><CaseTimeline events={c.timeline} patientView /></div></div>}
    {!full && <div className="card"><CaseTimeline events={c.timeline.slice(0, 4)} patientView /></div>}
    {(can('REPORT_BARRIER')) && <button className="btn w-full !min-h-[52px]" onClick={() => nav(`/patient/help/${c.id}`)}>🤝 {t('havingTrouble')}</button>}</div>;
}
export function PatientHomePage() {
  const { t } = useTranslation('patient'); const nav = useNavigate(); const user = useAuthStore((s) => s.user)!; const { q, active } = useActive();
  return <><h1 className="mb-3 text-3xl">{t('hello', { name: user.full_name.split(' ')[0] })}</h1>
    {q.isLoading ? <LoadingSkeleton rows={3} /> : q.error ? <ErrorState error={q.error} retry={q.refetch} /> : active ? <><CaseBlock id={active.id} />{(q.data ?? []).filter((c) => c.id !== active.id).length > 0 && <div className="card mt-4"><h3 className="text-xl">{t('otherResults')}</h3><ul className="mt-2 divide-y divide-line">{(q.data ?? []).filter((c) => c.id !== active.id).map((c) => <li key={c.id} className="flex items-center justify-between gap-3 py-2"><span><b>{programText(c.program_code, c.program_name)}</b> <span className="text-sm text-mute">· {c.status_label}</span></span><button className="pill" onClick={() => nav(`/patient/cases/${c.id}`)}>{t('openResult')}</button></li>)}</ul></div>}</> : <EmptyState title={t('noCases')} />}</>;
}
export function PatientCasePage() {
  const { caseId } = useParams(); const nav = useNavigate(); const { t } = useTranslation('patient');
  return <><button className="pill mb-3" onClick={() => nav('/patient')}>← {t('home')}</button>{caseId && <CaseBlock id={caseId} full />}</>;
}
export function BookAppointmentPage() {
  const { caseId } = useParams(); const nav = useNavigate(); const { t } = useTranslation('patient'); const toast = useUiStore((s) => s.toast);
  const [f, setF] = useState({ evening: false, tele: false }); const [sel, setSel] = useState<string>(); const cq = H.useCase(caseId); const slots = H.useSlots(caseId, { evening_only: f.evening || undefined, tele_only: f.tele || undefined }); const bc = cq.data; const needSpec = bc ? (bc.referrals.find((r) => ['ACCEPTED', 'PENDING'].includes(r.status))?.specialty_required ?? PROGRAM_SPECIALTY[bc.program_code]) : undefined; const book = H.useBookAppointment(); const chosen = slots.data?.find((s) => s.id === sel);
  return <><button className="pill mb-3" onClick={() => history.back()}>← {t('home')}</button><h1 className="mb-3 text-3xl">{t('bookTitle')}</h1>{bc && <div className="card mb-3 text-base" data-testid="book-context"><div><span className="text-mute">{t('forCondition')}:</span> <b>{programText(bc.program_code, bc.program_name)}</b></div>{needSpec && <div><span className="text-mute">{t('seeingSpecialty')}:</span> <b>{enumLabel(needSpec)}</b></div>}</div>}
    <Async q={slots}>{(d) => <SlotPicker slots={d} selectedId={sel} onPick={(s) => setSel(s.id)} evening={f.evening} tele={f.tele} onFilters={setF} nearest />}</Async>
    {chosen && <div className="card mt-4 border-brand/50"><div className="font-display text-xl">{chosen.org_name}</div><div>{fmtDateTime(chosen.slot_start)} · {chosen.mode === 'TELE' ? t('tele') : '📍'}</div>
      <button className="btn btn-primary mt-3 w-full !min-h-[56px] text-lg" disabled={book.isPending} onClick={() => book.mutate({ id: caseId!, slot_id: chosen.id, appointment_type: 'SPECIALIST_CONSULT' }, { onSuccess: () => { toast(t('bookedOk')); nav(`/patient/cases/${caseId}`); }, onError: (e) => { toast(e.code === 'SLOT_TAKEN' ? t('slotTaken') : e.message, 'error'); slots.refetch(); setSel(undefined); } })}>{t('confirmBooking')}</button></div>}</>;
}
export function BarrierFlowPage() {
  const { caseId } = useParams(); const nav = useNavigate(); const { t } = useTranslation('patient'); const report = H.useReportBarrier(); const [rec, setRec] = useState<InterventionRecommendation | null>(null); const toast = useUiStore((s) => s.toast);
  if (!caseId) return null;
  if (rec) return <><h1 className="mb-3 text-3xl">{t('offerTitle')}</h1><RecoveryOfferCard rec={rec} onBook={() => nav(`/patient/book/${caseId}`)} onCall={() => { toast(t('thanks')); nav('/patient'); }} /></>;
  return <><h1 className="text-3xl">{t('whatStopped')}</h1><p className="mb-4 text-mute">{t('whatStoppedHint')}</p><BarrierQuestion onSelect={(category, free_text) => report.mutate({ id: caseId, category, free_text }, { onSuccess: (r) => setRec(r.recommendation) })} /></>;
}
export function PatientConsultPage() {
  const { consultId } = useParams(); const { t } = useTranslation('patient'); const q = H.useConsultation(consultId); const msg = H.usePostMessage(); const [txt, setTxt] = useState('');
  return <><h1 className="mb-3 text-3xl">{t('talkDoctor')}</h1><Async q={q}>{(c) => <div className="space-y-3">
    <div className="card"><div className="text-sm text-mute">{c.to_clinician}</div>{c.scheduled_at ? <div className="font-display text-xl">{fmtDateTime(c.scheduled_at)}</div> : <div className="text-mute">…</div>}{c.meeting_link && <a className="btn btn-primary mt-3 w-full" href={c.meeting_link} target="_blank" rel="noreferrer">📞 {t('joinCall')}</a>}{c.advice && <p className="mt-3 rounded-xl bg-s2/60 p-3 text-base">{c.advice}</p>}</div>
    <div className="space-y-2">{c.messages.map((m) => <div key={m.id} className={`max-w-[85%] rounded-2xl px-3 py-2 ${m.sender_is_patient ? 'ml-auto bg-brand/20' : 'bg-s2'}`}>{m.body}</div>)}</div>
    {c.status !== 'COMPLETED' && <div className="flex gap-2"><input className="input" placeholder={t('typeMsg')} value={txt} onChange={(e) => setTxt(e.target.value)} /><button className="btn btn-primary" disabled={!txt} onClick={() => { msg.mutate({ id: c.id, body: txt }); setTxt(''); }}>{t('send')}</button></div>}</div>}</Async></>;
}
export function PatientSettingsPage() {
  const { t, i18n } = useTranslation('patient'); const user = useAuthStore((s) => s.user)!; const q = H.usePatient(user.patient_id ?? undefined); const upd = H.useUpdatePreferences(); const setLang = useUiStore((s) => s.setLanguage);
  return <><h1 className="mb-3 text-3xl">{t('settings')}</h1><Async q={q}>{(p) => <div className="space-y-4">
    <div className="card"><div className="mb-2 text-mute">{i18n.t('common:language')}</div><LanguageSwitch /><button className="pill mt-3" onClick={() => { setLang(p.preferred_language); i18n.changeLanguage(p.preferred_language); }}>↺ {langName(p.preferred_language)}</button>
      <label className="label">{t('channel')}</label><select className="input" value={p.preferred_channel} onChange={(e) => upd.mutate({ id: p.id, preferred_channel: e.target.value as any })}>{['SMS', 'VOICE_CALL', 'APP', 'WHATSAPP'].map((c) => <option key={c} value={c}>{enumLabel(c)}</option>)}</select>
      <label className="label">{t('msgLang')}</label><select className="input" value={p.preferred_language} onChange={(e) => upd.mutate({ id: p.id, preferred_language: e.target.value as any })}><option value="en">English</option><option value="ta">தமிழ்</option><option value="hi">हिन्दी</option></select></div>
    <ConsentToggles values={p} onChange={(k, v) => upd.mutate({ id: p.id, [k]: v } as any)} /></div>}</Async></>;
}
export function PatientJourneyPage() {
  const { t } = useTranslation('patient'); const user = useAuthStore((s) => s.user)!; const q = H.usePatientJourney(user.patient_id ?? undefined);
  return <><h1 className="mb-3 text-3xl">{t('journey')}</h1><Async q={q}>{(j) => <div className="space-y-4">
    {!!j.gaps.length && <div className="card border-priority/50"><h3 className="text-xl">{t('missingItems')}</h3><ul className="mt-2 list-disc pl-5 text-base">{j.gaps.map((g, i) => <li key={i}>{dyn(g.description)}</li>)}</ul></div>}
    <div className="card"><CaseTimeline events={j.merged_timeline} patientView /></div></div>}</Async></>;
}
void ({} as CaseSummary); void EmptyState;
