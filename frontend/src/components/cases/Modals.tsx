import { useEffect, useState } from 'react';
import clsx from 'clsx';
import type { CaseDetail, ProviderOption, SlotOut } from '../../api/types';
import * as H from '../../api/hooks';
import { FormModal } from '../forms/FormModal';
import { Modal, Field } from '../common';
import { ProviderMatchTable, SlotPicker } from '../referral';
import { useTranslation } from 'react-i18next';
import { BARRIER_ICON, CLOSURE_TYPES, EVIDENCE } from '../../lib/constants';
import { enumLabel, statusLabel } from '../../lib/dyn';
import { useUiStore } from '../../store/uiStore';

interface P { open: boolean; onClose: () => void; c: CaseDetail }
const SPEC: Record<string, string> = { DIABETES: 'ENDOCRINOLOGY', HYPERTENSION: 'CARDIOLOGY', CERVICAL_CANCER: 'GYNAECOLOGY_ONCOLOGY', BREAST_CANCER: 'BREAST_SURGERY' };

export function AssignOwnerModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const users = H.useUsers(); const m = H.useAssignCase();
  const opts = (users.data ?? []).filter((u) => ['CLINICIAN', 'COORDINATOR'].includes(u.role)).map((u) => ({ value: u.id, label: `${u.full_name} · ${u.org_name}` }));
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.assignOwner')} busy={m.isPending} fields={[{ name: 'owner_user_id', label: t('staff:modal.newOwner'), type: 'select', options: opts, required: true }, { name: 'reason', label: t('staff:modal.reason'), type: 'text' }]}
    onSubmit={(v) => m.mutate({ id: c.id, ...v } as any, { onSuccess: onClose })} />;
}
export function EscalateModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useEscalate();
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.escalate')} submitLabel={t('staff:action.ESCALATE')} busy={m.isPending} fields={[{ name: 'reason', label: t('staff:modal.whyUrgent'), type: 'textarea', required: true }]} onSubmit={(v) => m.mutate({ id: c.id, reason: v.reason }, { onSuccess: onClose })} />;
}
export function AddNoteModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useAddNote();
  return <FormModal open={open} onClose={onClose} title={t('staff:action.ADD_NOTE')} busy={m.isPending} fields={[{ name: 'body', label: t('staff:modal.note'), type: 'textarea', required: true }, { name: 'visible', label: t('staff:modal.visibleQ'), type: 'select', default: 'no', options: [{ value: 'no', label: t('staff:modal.noInternal') }, { value: 'yes', label: t('staff:modal.yesShow') }] }]}
    onSubmit={(v) => m.mutate({ id: c.id, body: v.body, visible_to_patient: v.visible === 'yes' }, { onSuccess: onClose })} />;
}
export function RequestConsultModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useRequestConsult(); const users = H.useUsers({ role: 'CLINICIAN' });
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.requestConsult')} busy={m.isPending} fields={[
    { name: 'consult_type', label: t('staff:modal.type'), type: 'select', default: 'CLINICIAN_CLINICIAN', options: ['CLINICIAN_CLINICIAN', 'PATIENT_CLINICIAN'] },
    { name: 'to_clinician_id', label: t('staff:modal.clinician'), type: 'select', options: (users.data ?? []).map((u) => ({ value: u.id, label: `${u.full_name} (${u.specialty ?? u.org_name})` })) },
    { name: 'mode', label: t('staff:modal.mode'), type: 'select', default: 'TELE', options: ['TELE', 'IN_PERSON', 'ASYNC_MESSAGE'] }, { name: 'reason', label: t('staff:modal.reasonQuestion'), type: 'textarea', required: true }]}
    onSubmit={(v) => m.mutate({ id: c.id, ...v, to_clinician_id: v.to_clinician_id || undefined } as any, { onSuccess: onClose })} />;
}
export function CompleteConsultModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useCompleteConsult(); const pending = c.consultations.find((x) => x.status !== 'COMPLETED');
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.completeConsult')} submitLabel={t('staff:modal.complete')} busy={m.isPending} fields={[
    { name: 'summary', label: t('staff:modal.summary'), type: 'textarea', required: true }, { name: 'advice', label: t('staff:modal.adviceToPatient'), type: 'textarea', required: true },
    { name: 'outcome', label: t('staff:modal.outcome'), type: 'select', required: true, options: ['NEEDS_CONFIRMATORY_TEST', 'NEEDS_REFERRAL', 'REASSURE_AND_SURVEIL', 'TREAT_IN_PRIMARY_CARE', 'URGENT_ADMIT'] }]}
    onSubmit={(v) => pending && m.mutate({ id: pending.id, ...(v as any) }, { onSuccess: onClose })} />;
}
export function OrderTestModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useOrderTest(); const prog = H.useProgram(c.program_code);
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.orderTest')} busy={m.isPending} fields={[{ name: 'test_name', label: t('staff:modal.test'), type: 'text', default: prog.data?.confirmatory_test_name ?? '', required: true }]} onSubmit={(v) => m.mutate({ id: c.id, test_name: v.test_name }, { onSuccess: onClose })} />;
}
export function RecordTestResultModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useRecordTestResult(); const ord = c.tests.find((x) => x.status === 'ORDERED');
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.recordResult')} busy={m.isPending} fields={[{ name: 'value', label: t('staff:modal.resultValue'), type: 'text', required: true }, { name: 'interp', label: t('staff:modal.interpretation'), type: 'select', required: true, options: ['NORMAL', 'ABNORMAL', 'INCONCLUSIVE'] }]}
    onSubmit={(v) => ord && m.mutate({ id: ord.id, result_values: { note: v.value }, result_interpretation: v.interp }, { onSuccess: onClose })} />;
}
export function RejectReferralModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useRejectReferral(); const r = c.referrals.find((x) => x.status === 'PENDING');
  return <FormModal open={open} onClose={onClose} title={t('staff:modal.rejectReferral')} submitLabel={t('staff:modal.reject')} busy={m.isPending} fields={[{ name: 'reason_code', label: t('staff:modal.reason'), type: 'select', required: true, options: ['NO_CAPACITY', 'WRONG_SPECIALTY', 'INCOMPLETE_INFO', 'OTHER'] }, { name: 'reason_text', label: t('staff:modal.details'), type: 'textarea', required: true }]}
    onSubmit={(v) => r && m.mutate({ id: r.id, reason_code: v.reason_code, reason_text: v.reason_text }, { onSuccess: onClose })}>
    <p className="text-sm text-mute">{t('staff:modal.rejectNote')}</p></FormModal>;
}
export function CreateReferralModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const spec = SPEC[c.program_code]; const opts = H.useProviderOptions(c.id, { specialty: spec }, open); const m = H.useCreateReferral();
  const [sel, setSel] = useState<ProviderOption | null>(null); const [urgency, setUrgency] = useState(c.actionability === 'URGENT' ? 'URGENT' : 'PRIORITY'); const [reason, setReason] = useState(''); const [summ, setSumm] = useState('');
  const top = opts.data?.[0]; const aiPick = !!sel && sel.org_id === top?.org_id;
  return <Modal open={open} onClose={onClose} title={t('staff:modal.createReferral')} wide>
    <p className="mb-3 text-sm text-mute">{t('staff:modal.rankHint')}</p>
    {opts.isLoading ? <p className="text-mute">{t('staff:modal.ranking')}</p> : <ProviderMatchTable options={opts.data ?? []} selectedId={sel?.org_id} onSelect={setSel} />}
    <Field label={t('staff:modal.urgency')}><select className="input" value={urgency} onChange={(e) => setUrgency(e.target.value)}>{['ROUTINE', 'PRIORITY', 'URGENT'].map((u) => <option key={u} value={u}>{enumLabel(u)}</option>)}</select></Field>
    <Field label={t('staff:modal.reasonReq')}><input className="input" value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
    <Field label={t('staff:modal.clinSummary')}><textarea className="input py-2" rows={3} value={summ} onChange={(e) => setSumm(e.target.value)} /></Field>
    <div className="mt-4 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button>
      <button className="btn btn-primary" disabled={!sel || !reason || !summ || m.isPending} onClick={() => sel && m.mutate({ id: c.id, to_org_id: sel.org_id, specialty_required: spec, urgency, reason, clinical_summary: summ, matched_by_ai: aiPick }, { onSuccess: onClose })}>{aiPick ? t('staff:modal.acceptAiRefer') : t('staff:modal.refer')}</button></div></Modal>;
}
export function ReportBarrierModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const m = H.useReportBarrier(); const inf = H.useInferBarrier(); const [cat, setCat] = useState(''); const [text, setText] = useState('');
  const appt = c.appointments.find((a) => ['MISSED', 'BOOKED'].includes(a.status));
  return <Modal open={open} onClose={onClose} title={t('staff:modal.reportBarrier')}>
    <div className="grid grid-cols-3 gap-2">{Object.keys(BARRIER_ICON).filter((k) => !['TRANSPORT', 'LANGUAGE', 'NOT_UNDERSTOOD', 'PROVIDER_UNAVAILABLE'].includes(k)).map((k) => <button key={k} onClick={() => setCat(k)} className={clsx('card !p-3 text-center', cat === k && 'border-brand bg-brand/10')}><div className="text-2xl">{BARRIER_ICON[k]}</div><div className="text-xs">{enumLabel(k)}</div></button>)}</div>
    <Field label={t('staff:modal.patientSaid')}><input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={t('staff:modal.patientSaidPh')} /></Field>
    <button className="pill mt-2" disabled={!text} onClick={() => inf.mutate({ id: c.id, free_text: text, language: 'en' }, { onSuccess: (r) => setCat(r.category) })}>{t('staff:modal.infer')}</button>
    <div className="mt-4 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button><button className="btn btn-primary" disabled={!cat || m.isPending} onClick={() => m.mutate({ id: c.id, category: cat, free_text: text || undefined, appointment_id: appt?.id }, { onSuccess: onClose })}>{t('common:save')}</button></div></Modal>;
}
export function BookAppointmentModal({ open, onClose, c }: P) {
  const { t } = useTranslation(); const [f, setF] = useState({ evening: false, tele: false }); const [sel, setSel] = useState<SlotOut | null>(null); const toast = useUiStore((s) => s.toast);
  const slots = H.useSlots(c.id, { evening_only: f.evening || undefined, tele_only: f.tele || undefined }, open); const m = H.useBookAppointment(); const ref = c.referrals.find((r) => r.status === 'ACCEPTED');
  return <Modal open={open} onClose={onClose} title={t('staff:modal.bookAppt')} wide>{slots.isLoading ? <p className="text-mute">{t('staff:modal.loadingSlots')}</p> : <SlotPicker slots={slots.data ?? []} onPick={setSel} selectedId={sel?.id} evening={f.evening} tele={f.tele} onFilters={setF} />}
    <div className="mt-4 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button><button className="btn btn-primary" disabled={!sel || m.isPending} onClick={() => sel && m.mutate({ id: c.id, slot_id: sel.id, appointment_type: 'SPECIALIST_CONSULT', referral_id: ref?.id }, { onSuccess: onClose, onError: (e) => { toast(e.code === 'SLOT_TAKEN' ? t('staff:modal.slotTaken') : e.message, 'error'); slots.refetch(); setSel(null); } })}>{t('patient:confirmBooking')}</button></div></Modal>;
}
export function CloseCaseModal({ open, onClose, c, mode = 'close' }: P & { mode?: 'close' | 'propose' }) {
  const { t } = useTranslation(); const close = H.useCloseCase(); const propose = H.useProposeClosure(); const chk = H.useClosureCheck(c.id);
  const [type, setType] = useState('CLOSED_COMPLETED'); const [ev, setEv] = useState<string[]>([]); const [note, setNote] = useState(''); const [missing, setMissing] = useState<string[] | null>(null);
  const sat: string[] = chk.data?.satisfied ?? []; const evidence = [...new Set([...sat, ...ev])];
  const submit = () => { setMissing(null); (mode === 'close' ? close : propose).mutate({ id: c.id, closure_type: type, evidence, note }, { onSuccess: onClose, onError: (e) => { if (e.code === 'CLOSURE_BLOCKED') setMissing(e.details?.missing_evidence ?? []); } }); };
  return <Modal open={open} onClose={onClose} title={mode === 'close' ? t('staff:action.CLOSE_CASE') : t('staff:action.PROPOSE_CLOSURE')}>
    <p className="text-sm text-mute">{t('staff:modal.closeHint')}</p>
    <Field label={t('staff:modal.closureType')}><select className="input" value={type} onChange={(e) => setType(e.target.value)}>{CLOSURE_TYPES.map((x) => <option key={x} value={x}>{statusLabel(x)}</option>)}</select></Field>
    <div className="mt-3 text-sm text-mute">{t('staff:modal.evidence')}</div><div className="mt-1 flex flex-wrap gap-2">{EVIDENCE.map((e) => { const on = evidence.includes(e); return <button key={e} disabled={sat.includes(e)} className={clsx('pill', on && 'pill-on')} onClick={() => setEv(ev.includes(e) ? ev.filter((x) => x !== e) : [...ev, e])}>{enumLabel(e)}</button>; })}</div>
    <Field label={t('staff:modal.noteReq')}><textarea className="input py-2" rows={3} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
    {missing && <div className="mt-3 rounded-xl border border-urgent/50 bg-urgent/10 p-3 text-sm" role="alert"><b>{t('staff:modal.closureBlocked')}</b> {t('staff:modal.missingEvidence')}<ul className="mt-1 list-disc pl-5">{missing.map((m) => <li key={m}>{enumLabel(m)}</li>)}</ul></div>}
    <div className="mt-4 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button><button className="btn btn-primary" disabled={!note.trim()} onClick={submit}>{mode === 'close' ? t('staff:action.CLOSE_CASE') : t('staff:modal.propose')}</button></div></Modal>;
}

/** Re-match a rejected/expired referral: ranked alternative hospitals (with the patient's condition and the speciality needed) + one-click re-referral. */
export function RematchModal({ open, onClose, c, referralId }: P & { referralId: string | null }) {
  const { t } = useTranslation(); const toast = useUiStore((s) => s.toast); const rem = H.useRematch(); const create = H.useCreateReferral();
  const [opts, setOpts] = useState<ProviderOption[] | null>(null); const [sel, setSel] = useState<ProviderOption | null>(null); const [err, setErr] = useState('');
  const prev = c.referrals.find((r) => r.id === referralId); const spec = prev?.specialty_required ?? SPEC[c.program_code]; const canRefer = c.allowed_actions.includes('CREATE_REFERRAL');
  const [reason, setReason] = useState(''); const [summ, setSumm] = useState('');
  useEffect(() => {
    if (!open || !referralId) return; setOpts(null); setSel(null); setErr(''); setReason(prev?.reason || t('staff:referral.rematchReason')); setSumm(prev?.clinical_summary || t('staff:referral.rematchSummary'));
    rem.mutate({ id: referralId }, { onSuccess: (r) => setOpts(r), onError: (e) => setErr(e.message) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, referralId]);
  const top = opts?.[0]; const aiPick = !!sel && sel.org_id === top?.org_id;
  const send = () => sel && create.mutate({ id: c.id, to_org_id: sel.org_id, specialty_required: spec, urgency: prev?.urgency ?? (c.actionability === 'URGENT' ? 'URGENT' : 'PRIORITY'), reason, clinical_summary: summ, matched_by_ai: aiPick },
    { onSuccess: () => { toast(t('staff:toast.referralSent', { org: sel.org_name })); onClose(); }, onError: (e) => setErr(e.message) });
  return <Modal open={open} onClose={onClose} title={t('staff:referral.rematchTitle')} wide>
    <p className="mb-3 text-sm text-mute">{t('staff:referral.rematchNote')}</p>
    {rem.isPending || (!opts && !err) ? <p className="text-mute">{t('staff:referral.rematchLoading')}</p> : opts && opts.length === 0 ? <p className="rounded-xl border border-dashed border-line p-4 text-sm text-mute">{t('staff:referral.rematchNone', { s: enumLabel(spec) })}</p> : opts && <ProviderMatchTable options={opts} selectedId={sel?.org_id} onSelect={setSel} />}
    {opts && opts.length > 0 && (canRefer ? <><Field label={t('staff:modal.reasonReq')}><input className="input" value={reason} onChange={(e) => setReason(e.target.value)} /></Field><Field label={t('staff:modal.clinSummary')}><textarea className="input py-2" rows={3} value={summ} onChange={(e) => setSumm(e.target.value)} /></Field></> : <p className="mt-3 rounded-xl border border-priority/40 bg-priority/5 p-3 text-sm">{t('staff:referral.rematchBlocked')}</p>)}
    {err && <p className="mt-3 text-sm text-urgent" role="alert">{err}</p>}
    <div className="mt-4 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button>{canRefer && <button className="btn btn-primary" disabled={!sel || !reason || !summ || create.isPending} onClick={send}>{create.isPending ? t('staff:ui.saving') : t('staff:referral.rematchRefer')}</button>}</div></Modal>;
}
