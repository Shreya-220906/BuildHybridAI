import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { AlertOut, AppointmentOut, BarrierOut, CaseEvent, ClosureCheck, ConfirmatoryTestOut, ConsultationOut, InterventionOut, InterventionRecommendation, NotificationOut, ReferralOut, ScreeningOut } from '../../api/types';
import { ActionabilityChip, AiSuggestionCard, EmptyState } from '../common';
import { fmtDateTime, rupees } from '../../lib/format';
import { BARRIER_ICON } from '../../lib/constants';
import { dyn, enumLabel, fieldLabel, langName, programText } from '../../lib/dyn';

const Row = ({ k, v }: { k: string; v: any }) => <div className="flex justify-between gap-4 border-t border-line py-2 text-sm first:border-0"><span className="text-mute">{k}</span><span className="text-right">{v}</span></div>;
export function ScreeningSummary({ s }: { s: ScreeningOut }) {
  const { t } = useTranslation();
  return <div className="card"><div className="mb-2 flex items-center justify-between"><h3>{t('staff:panel.screeningResult')}</h3><ActionabilityChip level={s.actionability} /></div>
    <Row k={t('staff:panel.program')} v={enumLabel(s.program_code)} /><Row k={t('staff:panel.performed')} v={`${fmtDateTime(s.performed_at)} · ${s.org_name}`} />
    {Object.entries(s.raw_values).map(([k, v]) => <Row key={k} k={fieldLabel(k, enumLabel(k))} v={Array.isArray(v) ? v.map(enumLabel).join(', ') || '—' : typeof v === 'string' ? enumLabel(v) : String(v)} />)}
    <p className="mt-2 text-sm text-mute">{s.reasons.map(dyn).join(' · ')}</p><p className="mt-1 text-xs text-mute">{t('staff:panel.needsConfirm')}</p></div>;
}
export function NotificationList({ items }: { items: NotificationOut[] }) {
  const { t } = useTranslation();
  if (!items.length) return <EmptyState title={t('staff:panel.noNotifs')} />;
  return <div className="space-y-2">{items.map((n) => <div key={n.id} className="card"><div className="flex flex-wrap justify-between gap-2 text-xs text-mute"><span>{enumLabel(n.purpose)} · {enumLabel(n.channel)} · {langName(n.language)} · {t('staff:panel.attempt', { n: n.attempt_no })}</span><span>{n.acknowledged_at ? t('staff:panel.acked') : enumLabel(n.status)} · {fmtDateTime(n.sent_at)}</span></div><p className="mt-1.5">{n.rendered_text}</p></div>)}</div>;
}
export function ConsultationPanel({ consults, onMessage, onSchedule }: { consults: ConsultationOut[]; onMessage?: (id: string, body: string) => void; onSchedule?: (id: string) => void }) {
  const { t } = useTranslation(); const [text, setText] = useState<Record<string, string>>({});
  if (!consults.length) return <EmptyState title={t('staff:panel.noConsults')} hint={t('staff:panel.requestHint')} />;
  return <div className="space-y-3">{consults.map((c) => <div key={c.id} className="card"><div className="flex flex-wrap items-center justify-between gap-2"><b>{enumLabel(c.consult_type)} · {enumLabel(c.mode)}</b><span className="chip text-routine border-routine/40 bg-routine/10">{enumLabel(c.status)}</span></div>
    <p className="text-sm text-mute">{c.from_clinician ?? t('staff:enum.PATIENT')} → {c.to_clinician ?? '—'} {c.scheduled_at && `· ${fmtDateTime(c.scheduled_at)}`}</p>
    {c.meeting_link && <p className="text-sm text-brand">{c.meeting_link}</p>}
    {c.advice && <div className="mt-2 rounded-xl bg-s2/60 p-3 text-sm"><b>{t('staff:panel.advice')}:</b> {c.advice}<br /><b>{t('staff:panel.outcome')}:</b> {enumLabel(c.outcome || '')}</div>}
    <div className="mt-3 space-y-1.5">{c.messages.map((m) => <div key={m.id} className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${m.sender_is_patient ? 'bg-s2' : 'ml-auto bg-brand/20'}`}><div className="text-xs text-mute">{m.sender_name} · {fmtDateTime(m.sent_at)}</div>{m.body}</div>)}</div>
    {c.status !== 'COMPLETED' && onMessage && <div className="mt-3 flex gap-2"><input className="input" placeholder={t('patient:typeMsg')} value={text[c.id] || ''} onChange={(e) => setText({ ...text, [c.id]: e.target.value })} /><button className="btn btn-primary" disabled={!text[c.id]} onClick={() => { onMessage(c.id, text[c.id]); setText({ ...text, [c.id]: '' }); }}>{t('patient:send')}</button>{onSchedule && c.status === 'REQUESTED' && <button className="btn" onClick={() => onSchedule(c.id)}>{t('staff:panel.schedule')}</button>}</div>}</div>)}</div>;
}
export function TestPanel({ tests }: { tests: ConfirmatoryTestOut[] }) {
  const { t } = useTranslation();
  if (!tests.length) return <EmptyState title={t('staff:panel.noTests')} />;
  return <div className="space-y-2">{tests.map((x) => <div key={x.id} className="card"><div className="flex justify-between"><b>{x.test_name}</b><span className="chip text-routine border-routine/40 bg-routine/10">{enumLabel(x.status)}</span></div><p className="text-sm text-mute">{t('staff:panel.ordered', { a: fmtDateTime(x.ordered_at), b: fmtDateTime(x.due_by) })}</p>{x.result_interpretation && <p className="mt-1 text-sm">{t('staff:panel.result')}: <b>{enumLabel(x.result_interpretation)}</b> {x.result_values && <span className="text-mute">{JSON.stringify(x.result_values)}</span>}</p>}</div>)}</div>;
}
export function ReferralPanel({ referrals, onRematch }: { referrals: ReferralOut[]; onRematch?: (id: string) => void }) {
  const { t } = useTranslation();
  if (!referrals.length) return <EmptyState title={t('staff:panel.noReferrals')} />;
  return <div className="space-y-2">{referrals.map((r) => <div key={r.id} className="card"><div className="flex flex-wrap justify-between gap-2"><b>{r.from_org_name} → {r.to_org_name}</b><span className={`chip ${r.status === 'REJECTED' ? 'text-urgent border-urgent/40 bg-urgent/10' : r.status === 'ACCEPTED' ? 'text-ok border-ok/40 bg-ok/10' : 'text-priority border-priority/40 bg-priority/10'}`}>{enumLabel(r.status)}</span></div>
    <p className="text-sm text-mute">{r.condition && <>{t('staff:referral.condition')}: <b className="text-ink">{programText(r.condition_code ?? '', r.condition)}</b> · </>}{t('staff:referral.needs')}: <b className="text-ink">{enumLabel(r.specialty_required)}</b> · {enumLabel(r.urgency)} · {t('staff:panel.acceptBy', { d: fmtDateTime(r.accept_by) })}</p><p className="mt-1 text-sm">{r.reason}</p>
    {r.rejection_reason && <p className="mt-1 text-sm text-urgent">{t('staff:panel.rejected', { r: r.rejection_reason })}</p>}{r.match_explanation && <p className="mt-1 text-xs text-brand">{t('staff:panel.aiMatch', { s: dyn(r.match_explanation.summary) })}</p>}
    {(r.status === 'REJECTED' || r.status === 'EXPIRED') && onRematch && <button className="btn mt-2" onClick={() => onRematch(r.id)}>{t('staff:panel.rematch')}</button>}</div>)}</div>;
}
export function AppointmentPanel({ appts }: { appts: AppointmentOut[] }) {
  const { t } = useTranslation();
  if (!appts.length) return <EmptyState title={t('staff:panel.noAppts')} />;
  return <div className="space-y-2">{appts.map((a) => <div key={a.id} className="card"><div className="flex justify-between"><b>{a.org_name}</b><span className={`chip ${a.status === 'MISSED' ? 'text-urgent border-urgent/40 bg-urgent/10' : 'text-brand border-brand/40 bg-brand/10'}`}>{enumLabel(a.status)}</span></div>
    <p className="text-sm text-mute">{fmtDateTime(a.slot_start)} · {enumLabel(a.appointment_type)} · {a.mode === 'TELE' ? t('staff:panel.tele') : t('staff:ui.km', { n: a.travel_distance_km })} · {rupees(a.est_cost_inr)}</p></div>)}</div>;
}
export function BarrierPanel({ barriers, interventions, recommendation, onAccept, onOverride, onExecute, onOutcome, busy }: { barriers: BarrierOut[]; interventions: InterventionOut[]; recommendation: InterventionRecommendation | null; busy?: boolean; onAccept?: () => void; onOverride?: () => void; onExecute?: (id: string) => void; onOutcome?: (id: string, ok: boolean) => void }) {
  const { t } = useTranslation();
  return <div className="space-y-3">{recommendation && <AiSuggestionCard title={t('staff:panel.suggested', { type: enumLabel(recommendation.type), channel: enumLabel(recommendation.channel) })} onAccept={onAccept} onOverride={onOverride} busy={busy}>
    <p>{t('staff:panel.confidence', { n: Math.round(recommendation.confidence * 100) })}</p><ul className="mt-1 list-disc pl-5 text-mute">{recommendation.reasons.map((r) => <li key={r}>{dyn(r)}</li>)}</ul></AiSuggestionCard>}
    {barriers.map((b) => <div key={b.id} className="card flex items-center gap-3"><span className="text-2xl">{BARRIER_ICON[b.category]}</span><div><b>{enumLabel(b.category)}</b> <span className="text-xs text-mute">{t('staff:panel.reportedBy', { who: enumLabel(b.reported_by.toUpperCase()) })} · {fmtDateTime(b.reported_at)}</span>{b.free_text && <p className="text-sm text-mute">{b.free_text}</p>}</div><span className="ml-auto text-xs">{b.resolved ? t('staff:panel.resolved') : t('staff:panel.open')}</span></div>)}
    {interventions.map((i) => <div key={i.id} className="card"><div className="flex flex-wrap items-center justify-between gap-2"><b>{enumLabel(i.type)} · {enumLabel(i.channel)}</b><span className="chip text-routine border-routine/40 bg-routine/10">{enumLabel(i.status)}</span></div><p className="text-xs text-mute">{t('staff:panel.recBy', { who: enumLabel(i.recommended_by) })}</p>
      <div className="mt-2 flex gap-2">{i.status === 'PLANNED' && onExecute && <button className="btn btn-primary" onClick={() => onExecute(i.id)}>{t('staff:panel.execute')}</button>}{i.status === 'EXECUTED' && onOutcome && <><button className="btn" onClick={() => onOutcome(i.id, true)}>{t('staff:panel.worked')}</button><button className="btn" onClick={() => onOutcome(i.id, false)}>{t('staff:panel.didNotWork')}</button></>}</div></div>)}
    {!barriers.length && !interventions.length && !recommendation && <EmptyState title={t('staff:panel.noBarriers')} />}</div>;
}
export function AlertList({ alerts, onAck, onResolve }: { alerts: AlertOut[]; onAck?: (id: string) => void; onResolve?: (id: string) => void }) {
  const { t } = useTranslation();
  if (!alerts.length) return <p className="text-sm text-mute">{t('staff:layout.noAlerts')}</p>;
  return <div className="space-y-2">{alerts.map((a) => <div key={a.id} className={`rounded-xl border p-3 ${a.status === 'RESOLVED' ? 'border-line bg-s2/30 opacity-70' : a.severity === 'CRITICAL' ? 'border-urgent/50 bg-urgent/10' : 'border-priority/40 bg-priority/5'}`}><div className="text-sm font-semibold">{a.status === 'RESOLVED' ? '✅' : a.severity === 'CRITICAL' ? '🚨' : '⚠️'} {dyn(a.title)}</div><p className="text-xs text-mute">{dyn(a.detail)}</p><div className="mt-1 flex items-center gap-2 text-xs text-mute">{fmtDateTime(a.raised_at)} · {enumLabel(a.status)}{onAck && a.status === 'OPEN' && <button className="pill" onClick={() => onAck(a.id)}>{t('staff:layout.ack')}</button>}{onResolve && a.status !== 'RESOLVED' && <button className="pill" onClick={() => onResolve(a.id)}>{t('staff:layout.resolve')}</button>}</div></div>)}</div>;
}
export function ClosurePanel({ check, closed, onClose, onPropose, canClose }: { check?: ClosureCheck; closed?: boolean; onClose: () => void; onPropose?: () => void; canClose: boolean }) {
  const { t } = useTranslation();
  return <div className="card"><h3>{t('staff:panel.closureGuard')}</h3><p className="mb-2 text-xs text-mute">{t('staff:panel.closureHint')}</p>
    {check?.satisfied.map((e) => <p key={e} className="text-sm text-ok">✔ {enumLabel(e)}</p>)}{check?.missing.slice(0, 4).map((e) => <p key={e} className="text-sm text-mute">○ {enumLabel(e)} {t('staff:panel.missing')}</p>)}
    {!closed && check && !check.can_close && <p className="mt-2 text-sm text-priority">{t('staff:panel.blocked')}</p>}
    <div className="mt-3 flex flex-wrap gap-2"><button className="btn btn-primary" disabled={!canClose || closed} onClick={onClose}>{closed ? t('staff:panel.caseClosed') : t('staff:action.CLOSE_CASE')}</button>{onPropose && !closed && <button className="btn" onClick={onPropose}>{t('staff:action.PROPOSE_CLOSURE')}</button>}</div></div>;
}
export function NotesPanel({ events, onAdd }: { events: CaseEvent[]; onAdd: () => void }) {
  const { t } = useTranslation(); const notes = events.filter((e) => e.event_type === 'NOTE_ADDED');
  return <div><button className="btn btn-primary mb-3" onClick={onAdd}>{t('staff:action.ADD_NOTE')}</button>{notes.length ? <div className="space-y-2">{notes.map((n) => <div key={n.id} className="card"><p>{n.detail}</p><p className="text-xs text-mute">{n.actor_name} · {fmtDateTime(n.occurred_at)}{n.visible_to_patient ? ` · ${t('staff:panel.visibleToPatient')}` : ''}</p></div>)}</div> : <EmptyState title={t('staff:panel.noNotes')} />}</div>;
}
