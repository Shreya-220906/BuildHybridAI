import { useState } from 'react';
import clsx from 'clsx';
import { useTranslation } from 'react-i18next';
import type { AllowedAction, CaseDetail, CaseEvent, CaseSummary } from '../../api/types';
import { ActionabilityChip, DataTable, OwnerPill, RiskBadge, SlaTimer, StatusBadge, Tabs } from '../common';
import { phaseOf, PHASES } from '../../lib/constants';
import { dyn, nextAction, programText } from '../../lib/dyn';
import { fmtDateTime } from '../../lib/format';
import { enumLabel } from '../../lib/dyn';

export function CaseTable({ cases, onOpen }: { cases: CaseSummary[]; onOpen: (c: CaseSummary) => void }) {
  const { t } = useTranslation();
  return <DataTable rows={cases} onRowClick={onOpen} columns={[
    { key: 'c', header: t('staff:case.patientCase'), render: (c) => <div><div className="font-semibold">{c.patient.full_name} {c.is_escalated && <span title={t('staff:case.escalated')}>🚩</span>}</div><div className="text-xs text-mute">{c.case_number} · {programText(c.program_code, c.program_name)} · {t('staff:ui.ageY', { n: c.patient.age_years })}</div></div> },
    { key: 'l', header: t('staff:case.level'), render: (c) => <ActionabilityChip level={c.actionability} /> },
    { key: 's', header: t('staff:case.status'), render: (c) => <StatusBadge status={c.status} label={c.status_label} /> },
    { key: 'o', header: t('staff:case.owner'), render: (c) => <OwnerPill owner={c.owner} /> },
    { key: 'r', header: t('staff:case.risk'), render: (c) => <RiskBadge band={c.risk_band} /> },
    { key: 'd', header: t('staff:case.sla'), render: (c) => <SlaTimer dueAt={c.current_step_due_at} isOverdue={c.is_overdue} /> },
  ]} />;
}
export function CaseCard({ c, onOpen }: { c: CaseSummary; onOpen: () => void }) {
  useTranslation();
  return <button onClick={onOpen} className="card w-full text-left transition hover:border-brand"><div className="flex items-center justify-between gap-2"><b>{c.patient.full_name}</b><ActionabilityChip level={c.actionability} /></div>
    <div className="mt-1 text-xs text-mute">{c.case_number} · {programText(c.program_code, c.program_name)}</div><div className="mt-2 text-sm">{nextAction(c.status, c.next_action)}</div><div className="mt-2 flex items-center justify-between text-xs"><OwnerPill owner={c.owner} /><SlaTimer dueAt={c.current_step_due_at} isOverdue={c.is_overdue} /></div></button>;
}
export function CaseHeader({ c }: { c: CaseDetail }) {
  const { t } = useTranslation();
  return <div><div className="flex flex-wrap items-start justify-between gap-3"><div><h1 className="text-3xl">{c.patient.full_name}</h1>
    <p className="text-mute">{c.case_number} · {programText(c.program_code, c.program_name)} · {t('staff:ui.ageY', { n: c.patient.age_years })} {enumLabel(c.patient.sex)} · {c.patient.village_or_area} · {c.patient.phone_masked}</p></div>
    <div className="flex flex-wrap items-center gap-2"><ActionabilityChip level={c.actionability} /><StatusBadge status={c.status} label={c.status_label} />{c.is_escalated && <span className="chip text-urgent border-urgent/40 bg-urgent/10">🚩 {t('staff:case.escalated')}</span>}</div></div>
    <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-1 text-sm"><span>{t('staff:case.owner')}: <OwnerPill owner={c.owner} /></span><span className="text-mute">{t('staff:case.at', { org: c.current_org_name })}</span><span>{t('staff:case.step')}: <SlaTimer dueAt={c.current_step_due_at} isOverdue={c.is_overdue} /></span><span className="text-mute">{t('staff:ui.dayN', { n: c.days_open })}</span></div></div>;
}
export function CaseProgressStepper({ status, patient }: { status: string; patient?: boolean }) {
  const { t } = useTranslation('status'); const cur = phaseOf(status); const warn = ['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(status);
  return <ol className="flex gap-1" aria-label={t('staff:ui.progress')}>{PHASES.map((p, i) => <li key={p} className="flex-1 text-center"><div className={clsx('h-1.5 rounded-full', i <= cur ? (warn && i === cur ? 'bg-priority' : 'bg-brand') : 'bg-s2')} />
    <div className={clsx('mt-1.5 text-[11px] leading-tight', i <= cur ? 'text-ink' : 'text-mute')}>{i < cur ? '✓ ' : ''}{patient ? '' : t(`staff:phase.${i}`)}</div></li>)}{patient && <span className="sr-only">{t(status)}</span>}</ol>;
}
const GROUP: Record<string, string> = { CONSULT: 'Clinical', TEST: 'Clinical', REFERRAL: 'Clinical', APPOINTMENT: 'Clinical', TREATMENT: 'Clinical', CASE_CLOSED: 'Clinical', NOTIFICATION: 'Comms', PATIENT: 'Comms', UNDERSTANDING: 'Comms', BARRIER: 'Comms', INTERVENTION: 'Comms' };
const group = (e: CaseEvent) => GROUP[e.event_type.split('_')[0]] ?? (e.event_type === 'CASE_CLOSED' ? 'Clinical' : 'System');
const ICON: Record<string, string> = { Clinical: '🩺', Comms: '💬', System: '⚙️' };
export function CaseTimeline({ events, patientView }: { events: CaseEvent[]; patientView?: boolean }) {
  const [f, setF] = useState('All'); const { t } = useTranslation();
  const list = patientView ? events : events.filter((e) => f === 'All' || group(e) === f);
  return <div>{!patientView && <div className="mb-4"><Tabs value={f} onChange={setF} tabs={['All', 'Clinical', 'Comms', 'System'].map((k) => ({ key: k, label: t(`staff:tl.${k}`) }))} /></div>}
    <ol className="ml-2 border-l-2 border-line pl-5">{list.map((e) => <li key={e.id} className="relative pb-5"><span className="absolute -left-[31px] grid h-6 w-6 place-items-center rounded-full bg-s1 text-xs ring-2 ring-line">{ICON[group(e)]}</span>
      <div className="font-medium">{patientView && e.to_status ? t(`status:${e.to_status}`) : dyn(e.title)}</div>{e.detail && !patientView && <p className="text-sm text-mute">{dyn(e.detail)}</p>}
      <div className="text-xs text-mute">{e.actor_name ?? t('staff:ui.system')}{e.actor_type === 'AI' ? ` · ${t('common:aiSuggestion')}` : ''} · {fmtDateTime(e.occurred_at)}</div></li>)}</ol></div>;
}
/** Renders ONLY server-provided allowed_actions (never hard-code role logic here). */
export function ActionBar({ allowed, handlers }: { allowed: AllowedAction[]; handlers: Partial<Record<AllowedAction, () => void>> }) {
  const { t } = useTranslation(); const acts = allowed.filter((a) => handlers[a]); const primary = acts.find((a) => !['ADD_NOTE', 'ESCALATE', 'REASSIGN_OWNER', 'PROPOSE_CLOSURE', 'CLOSE_CASE'].includes(a));
  return <div className="flex flex-wrap gap-2">{acts.map((a) => <button key={a} className={clsx('btn', a === primary && 'btn-primary', a === 'ESCALATE' && 'btn-danger')} onClick={handlers[a]}>{t(`staff:action.${a}`)}</button>)}{!acts.length && <span className="text-sm text-mute">{t('staff:case.noActions')}</span>}</div>;
}
