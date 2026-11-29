import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import * as H from '../../api/hooks';
import { programText } from '../../lib/dyn';
import type { CaseSummary } from '../../api/types';
import { CaseCard } from '../../components/cases/core';
import { BarrierPanel } from '../../components/cases/panels';
import { Async, EmptyState, ErrorState, LoadingSkeleton, PageHeader } from '../../components/common';
import { casePath } from '../../layouts';
import { useAuthStore } from '../../store/authStore';
import { useUiStore } from '../../store/uiStore';

const COLS: [string, string, (c: CaseSummary) => boolean][] = [
  ['colUnassigned', '⚠️', (c) => !c.owner], ['colPatient', '📱', (c) => ['PATIENT_NOTIFIED', 'PATIENT_ACKNOWLEDGED', 'CONSULTATION_PENDING'].includes(c.status)],
  ['colReferral', '🏥', (c) => ['CONSULTED', 'CONFIRMATORY_TEST_PENDING', 'CONFIRMATORY_TEST_DONE', 'REFERRAL_PENDING'].includes(c.status)], ['colOverdue', '⏰', (c) => c.is_overdue], ['colRecovery', '🔁', (c) => ['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(c.status)],
];
export function CoordinatorQueuePage() {
  const { t } = useTranslation(); const q = H.useCases({ sort: 'due' }); const nav = useNavigate(); const user = useAuthStore((s) => s.user)!;
  return <><PageHeader title={t('staff:coord.title')} subtitle={t('staff:coord.sub')} />
    <Async q={q}>{(d) => { const open = d.items.filter((c) => !c.status.startsWith('CLOSED_')); return <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">{COLS.map(([title, icon, fn]) => { const l = open.filter(fn); return <section key={title}><h2 className="mb-3 flex items-center justify-between text-base"><span>{icon} {t(`staff:coord.${title}`)}</span><span className="chip text-mute border-line">{l.length}</span></h2><div className="space-y-3">{l.map((c) => <CaseCard key={c.id} c={c} onOpen={() => nav(casePath(user.role, c.id))} />)}{!l.length && <p className="rounded-xl border border-dashed border-line p-4 text-center text-sm text-mute">{t('staff:coord.clear')}</p>}</div></section>; })}</div>; }}</Async></>;
}
function RecoveryCard({ c }: { c: CaseSummary }) {
  const { t } = useTranslation(); const q = H.useCase(c.id); const mk = H.useCreateIntervention(); const exec = H.useExecuteIntervention(); const out = H.useInterventionOutcome(); const nav = useNavigate(); const user = useAuthStore((s) => s.user)!; const toast = useUiStore((s) => s.toast);
  if (q.isLoading) return <LoadingSkeleton rows={1} />; if (q.error || !q.data) return <ErrorState error={q.error} />; const d = q.data; const rec = d.recommended_intervention;
  return <div className="card"><div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div><b className="text-lg">{d.patient.full_name}</b> <span className="text-sm text-mute">{d.case_number} · {programText(d.program_code, d.program_name)}</span></div><button className="pill" onClick={() => nav(casePath(user.role, d.id))}>{t('staff:clin.openCase')}</button></div>
    <BarrierPanel barriers={d.barriers} interventions={d.interventions} recommendation={rec} busy={mk.isPending} onAccept={() => rec && mk.mutate({ id: d.id, type: rec.type, channel: rec.channel, accepted_recommendation: true }, { onSuccess: () => toast(t('staff:toast.recoveryAccepted')) })} onOverride={() => nav(casePath(user.role, d.id))} onExecute={(id) => exec.mutate({ id })} onOutcome={(id, success) => out.mutate({ id, success })} />
    {!d.barriers.length && !rec && <p className="text-sm text-mute">{t('staff:coord.waiting')}</p>}</div>;
}
export function RecoveryBoardPage() {
  const { t } = useTranslation(); const q = H.useCases({ sort: 'risk' });
  return <><PageHeader title={t('staff:nav.recovery')} subtitle={t('staff:coord.recSub')} />
    <Async q={q}>{(d) => { const l = d.items.filter((c) => ['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(c.status) || (c.is_overdue && !c.status.startsWith('CLOSED_'))); return l.length ? <div className="grid gap-4 lg:grid-cols-2">{l.map((c) => <RecoveryCard key={c.id} c={c} />)}</div> : <EmptyState title={t('staff:coord.noMissed')} hint={t('staff:coord.noMissedHint')} />; }}</Async></>;
}
