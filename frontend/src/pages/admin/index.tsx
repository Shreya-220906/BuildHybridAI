import { useState } from 'react';
import type { Role } from '../../api/types';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { dyn, enumLabel } from '../../lib/dyn';
import * as H from '../../api/hooks';
import { Async, DataTable, FilterBar, PageHeader } from '../../components/common';
import { AlertList } from '../../components/cases/panels';
import { KpiTile, BeforeAfterBars, BottleneckHeatTable, DelayBarChart, DropoffPie, FairnessGroupedBars, FunnelChart } from '../../components/charts';
import { CaseTable } from '../../components/cases/core';
import { casePath } from '../../layouts';
import { useAuthStore } from '../../store/authStore';

export function AdminDashboardPage() {
  const { t } = useTranslation(); const [f, setF] = useState<Record<string, string>>({}); const p = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
  const s = H.useAnalyticsSummary(p); const fun = H.useAnalyticsFunnel(p); const del = H.useAnalyticsDelays(p); const dr = H.useAnalyticsDropoff(p); const al = H.useAlerts({ page_size: 6 });
  return <><PageHeader title={t('staff:admin.title')} subtitle={t('staff:admin.sub')} actions={<FilterBar values={f} onChange={(k, v) => setF({ ...f, [k]: v })} filters={[{ key: 'program_code', label: t('staff:panel.program'), options: ['DIABETES', 'HYPERTENSION', 'CERVICAL_CANCER'].map((value) => ({ value, label: enumLabel(value) })) }]} />} />
    <Async q={s}>{(d) => <div className="grid grid-cols-2 gap-4 lg:grid-cols-5"><KpiTile label={t('staff:admin.kOpen')} value={d.open_cases} /><KpiTile label={t('staff:worker.kpiUrgent')} tone="urgent" value={d.urgent_open} /><KpiTile label={t('staff:admin.kOverdue')} tone="amber" value={d.overdue_open} /><KpiTile label={t('staff:admin.kClosure')} value={`${Math.round(d.closure_rate * 100)}%`} /><KpiTile label={t('staff:admin.kMedian')} value={t('staff:ui.days', { n: Math.round(d.median_hours.to_appointment / 24) })} hint={t('staff:admin.kMedianHint')} /></div>}</Async>
    <div className="mt-5 grid gap-4 xl:grid-cols-[1.3fr_1fr]"><Async q={fun}>{(d) => <FunnelChart stages={d.stages} />}</Async><Async q={dr}>{(d) => <DropoffPie barriers={d.barriers} />}</Async></div>
    <div className="mt-4 grid gap-4 xl:grid-cols-[1.3fr_1fr]"><Async q={del}>{(d) => <DelayBarChart steps={d.by_step} />}</Async><div className="card"><h3>{t('staff:admin.alertsFeed')}</h3><AlertList alerts={al.data?.items ?? []} /></div></div></>;
}
export function BottlenecksPage() {
  const { t } = useTranslation(); const q = H.useAnalyticsBottlenecks();
  return <><PageHeader title={t('staff:nav.bottlenecks')} subtitle={t('staff:admin.btSub')} /><Async q={q}>{(d: any) => <div className="space-y-5"><BottleneckHeatTable providers={d.providers} />
    <div className="card"><h3>{t('staff:admin.centres')}</h3>{d.screening_centres.map((s: any) => <div key={s.org_id} className="flex justify-between border-t border-line py-2 text-sm first:border-0"><span>{s.org_name}</span><span className={s.delayed_pct > 20 ? 'text-priority' : 'text-mute'}>{t('staff:admin.centreLine', { h: s.median_result_notify_hours, p: s.delayed_pct })}</span></div>)}</div>
    <div className="space-y-2">{d.insights.map((i: string) => <div key={i} className="rounded-2xl border border-dashed border-brand/50 bg-brand/5 p-4 text-sm"><b className="text-brand">{t('staff:admin.insight')} · </b>{dyn(i)}</div>)}</div></div>}</Async></>;
}
export function FairnessPage() {
  const { t } = useTranslation(); const q = H.useAnalyticsFairness();
  return <><PageHeader title={t('staff:nav.fairness')} subtitle={t('staff:admin.fairSub')} /><Async q={q}>{(d: any[]) => <div className="grid gap-4 lg:grid-cols-2">{d.map((x) => <FairnessGroupedBars key={x.dimension} dimension={x.dimension} groups={x.groups} />)}</div>}</Async>
    <p className="mt-4 text-sm text-mute">{t('staff:admin.fairNote')}</p></>;
}
export function EvaluationPage() {
  const { t } = useTranslation(); const q = H.useAnalyticsEvaluation();
  return <><PageHeader title={t('staff:nav.evaluation')} subtitle={t('staff:admin.evalSub')} /><Async q={q}>{(d: any) => { const b = d.baseline, w = d.with_screen2care; const rows = [{ metric: t('staff:admin.mClosure'), baseline: b.closure_rate * 100, with: w.closure_rate * 100 }, { metric: t('staff:admin.mSla'), baseline: b.notified_in_sla_pct, with: w.notified_in_sla_pct }, { metric: t('staff:admin.mAppt'), baseline: b.appointment_completion * 100, with: w.appointment_completion * 100 }, { metric: t('staff:admin.mUnres'), baseline: b.unresolved_actionable_pct, with: w.unresolved_actionable_pct }, { metric: t('staff:admin.mDays'), baseline: b.median_days_to_care, with: w.median_days_to_care }];
    return <div className="space-y-4"><div className="rounded-2xl border border-priority/50 bg-priority/10 p-3 text-sm text-priority" role="note">{t('staff:admin.simNote', { n: d.n_cases, s: d.seed })}</div><BeforeAfterBars data={rows} /></div>; }}</Async></>;
}
export function AllCasesPage() {
  const { t } = useTranslation(); const [f, setF] = useState<Record<string, string>>({}); const [page, setPage] = useState(1); const q = H.useCases({ ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)), page, page_size: 20 }); const nav = useNavigate(); const user = useAuthStore((s) => s.user)!;
  return <><PageHeader title={t('staff:nav.allCases')} subtitle={t('staff:admin.allSub')} actions={<FilterBar values={f} onChange={(k, v) => { setF({ ...f, [k]: v }); setPage(1); }} filters={[{ key: 'program_code', label: t('staff:panel.program'), options: ['DIABETES', 'HYPERTENSION', 'CERVICAL_CANCER'].map((value) => ({ value, label: enumLabel(value) })) }, { key: 'actionability', label: t('staff:case.level'), options: ['URGENT', 'PRIORITY', 'ROUTINE_FOLLOWUP', 'NORMAL'].map((v) => ({ value: v, label: t(`staff:level.${v}`) })) }]} />} />
    <Async q={q} empty={(d) => !d.items.length}>{(d) => <><CaseTable cases={d.items} onOpen={(c) => nav(casePath(user.role, c.id))} /><div className="mt-3 flex items-center justify-between text-sm text-mute"><span>{t('staff:admin.casesCount', { n: d.total })}</span><span className="flex gap-2"><button className="pill" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t('staff:ui.prev')}</button><button className="pill" disabled={page * 20 >= d.total} onClick={() => setPage(page + 1)}>{t('staff:ui.next')}</button></span></div></>}</Async></>;
}
export function AccountsPage() {
  const { t } = useTranslation(); const orgs = H.useOrganizations(); const create = H.useCreateStaff(); const empty = { full_name: '', email: '', password: '', role: 'CLINICIAN', org_id: '', specialty: '', phone: '' };
  const [f, setF] = useState(empty); const [errs, setErrs] = useState<Record<string, string>>({}); const [ok, setOk] = useState(''); const [err, setErr] = useState('');
  const needOrg = f.role !== 'ADMIN'; const set = (k: string, v: string) => { setF({ ...f, [k]: v }); setOk(''); if (errs[k]) setErrs({ ...errs, [k]: '' }); };
  const submit = () => {
    const e: Record<string, string> = {}; const req = (k: keyof typeof f, label: string) => { if (!f[k].trim()) e[k] = t('staff:worker.vRequired', { label }); };
    req('full_name', t('staff:admin.accName')); req('email', t('staff:admin.accEmail')); req('password', t('staff:admin.accPassword')); if (needOrg) req('org_id', t('staff:admin.accOrg')); if (f.role === 'CLINICIAN') req('specialty', t('staff:admin.accSpecialty'));
    if (!e.password && (f.password.length < 8 || /^\d+$/.test(f.password) || /^[A-Za-z]+$/.test(f.password))) e.password = t('staff:register.passwordHint');
    setErrs(e); setErr(''); if (Object.keys(e).length) return;
    create.mutate({ full_name: f.full_name.trim(), email: f.email.trim().toLowerCase(), password: f.password, role: f.role as Role, org_id: needOrg ? f.org_id : null, specialty: f.role === 'CLINICIAN' ? f.specialty : null, phone: f.phone || null }, {
      onSuccess: (u) => { setOk(t('staff:admin.accCreated', { name: u.full_name, email: u.email })); setF(empty); },
      onError: (x) => { const fe = (x.details as any)?.field as string | undefined; if (fe) setErrs({ [fe]: x.message }); else setErr(x.message); } });
  };
  const Fld = ({ k, label, type = 'text', req = true }: { k: keyof typeof f; label: string; type?: string; req?: boolean }) => <div><label className="label" htmlFor={`ac-${k}`}>{label}{req ? ' *' : ''}</label><input id={`ac-${k}`} className={`input${errs[k] ? ' !border-urgent' : ''}`} type={type} value={f[k]} aria-invalid={!!errs[k]} onChange={(e) => set(k, e.target.value)} />{errs[k] && <p className="mt-1 text-sm text-urgent" role="alert">{errs[k]}</p>}</div>;
  return <><PageHeader title={t('staff:admin.accTitle')} subtitle={t('staff:admin.accSub')} /><div className="card max-w-2xl"><div className="grid gap-3 sm:grid-cols-2">
    <div className="sm:col-span-2">{Fld({ k: 'full_name', label: t('staff:admin.accName') })}</div>{Fld({ k: 'email', label: t('staff:admin.accEmail'), type: 'email' })}{Fld({ k: 'password', label: t('staff:admin.accPassword'), type: 'password' })}
    <div><label className="label" htmlFor="ac-role">{t('staff:admin.accRole')} *</label><select id="ac-role" className="input" value={f.role} onChange={(e) => set('role', e.target.value)}>{['CLINICIAN', 'COORDINATOR', 'SCREENING_WORKER', 'ADMIN'].map((r) => <option key={r} value={r}>{enumLabel(r)}</option>)}</select></div>
    {needOrg && <div><label className="label" htmlFor="ac-org">{t('staff:admin.accOrg')} *</label><select id="ac-org" className={`input${errs.org_id ? ' !border-urgent' : ''}`} value={f.org_id} onChange={(e) => set('org_id', e.target.value)}><option value="">{t('staff:ui.select')}</option>{(orgs.data ?? []).map((o: any) => <option key={o.id} value={o.id}>{o.name}</option>)}</select>{errs.org_id && <p className="mt-1 text-sm text-urgent" role="alert">{errs.org_id}</p>}</div>}
    {f.role === 'CLINICIAN' && <div><label className="label" htmlFor="ac-spec">{t('staff:admin.accSpecialty')} *</label><select id="ac-spec" className={`input${errs.specialty ? ' !border-urgent' : ''}`} value={f.specialty} onChange={(e) => set('specialty', e.target.value)}><option value="">{t('staff:ui.select')}</option>{['GENERAL_PHYSICIAN', 'ENDOCRINOLOGY', 'CARDIOLOGY', 'GYNAECOLOGY_ONCOLOGY'].map((s) => <option key={s} value={s}>{enumLabel(s)}</option>)}</select>{errs.specialty && <p className="mt-1 text-sm text-urgent" role="alert">{errs.specialty}</p>}</div>}
    {Fld({ k: 'phone', label: t('staff:admin.accPhone'), type: 'tel', req: false })}</div>
    {err && <p className="mt-3 text-sm text-urgent" role="alert">{err}</p>}{ok && <p className="mt-3 text-sm text-ok" role="status">✅ {ok}</p>}
    <button className="btn btn-primary mt-4" disabled={create.isPending} onClick={submit}>{create.isPending ? t('staff:ui.saving') : t('staff:admin.accCreate')}</button></div></>;
}
void DataTable;
