import { useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { dyn, enumLabel, langName, programText, roleText } from '../../lib/dyn';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useCases, useCreatePatient, useCreateScreening, usePatient, usePatients, useProgram, usePrograms, useScreeningPreview } from '../../api/hooks';
import { KpiTile } from '../../components/charts';
import { ActionabilityChip, Async, DataTable, EmptyState, ErrorState, PageHeader, StatusBadge, Tabs } from '../../components/common';
import { DynamicProgramForm, LivePreviewBanner } from '../../components/forms/ProgramForm';
import { PatientForm } from '../../components/forms/PatientForm';
import { CaseTable } from '../../components/cases/core';
import { useDebounced } from '../../lib/hooks';
import { fmtDateTime } from '../../lib/format';
import { cleanValues, describeSubmitError, newIdempotencyKey, validateValues } from '../../lib/screening';
import type { CaseSummary, ScreeningOut } from '../../api/types';

export function WorkerHomePage() {
  const { t } = useTranslation(); const nav = useNavigate(); const [q, setQ] = useState(''); const dq = useDebounced(q); const pts = usePatients(dq); const cases = useCases({ sort: 'opened' });
  const items = cases.data?.items ?? [];
  return <><PageHeader title={t('staff:nav.workerHome')} subtitle={t('staff:worker.sub')} actions={<Link to="/worker/patients/new" className="btn btn-primary">{t('staff:worker.registerNew')}</Link>} />
    <div className="grid gap-4 sm:grid-cols-3"><KpiTile label={t('staff:worker.kpiSite')} value={cases.data?.total ?? '–'} /><KpiTile label={t('staff:worker.kpiUrgent')} tone="urgent" value={items.filter((c) => c.is_urgent && !c.status.startsWith('CLOSED')).length} /><KpiTile label={t('staff:worker.kpiOwner')} tone="amber" value={items.filter((c) => !c.owner && !c.status.startsWith('CLOSED')).length} /></div>
    <h2 className="mb-3 mt-7 text-xl">{t('staff:worker.find')}</h2><input className="input max-w-md" placeholder={t('staff:worker.findPh')} value={q} onChange={(e) => setQ(e.target.value)} aria-label={t('staff:worker.find')} />
    <div className="mt-3"><Async q={pts} empty={(d) => !d.items.length}>{(d) => <DataTable rows={d.items} onRowClick={(p) => nav(`/worker/screen/${p.id}`)} columns={[{ key: 'n', header: t('staff:worker.colPatient'), render: (p) => <div><b>{p.full_name}</b><div className="text-xs text-mute">{p.mrn} · {p.village_or_area}</div></div> }, { key: 'a', header: t('staff:worker.colAgeSex'), render: (p) => `${p.age_years} ${enumLabel(p.sex)}` }, { key: 'l', header: t('staff:worker.colLang'), render: (p) => langName(p.preferred_language) }, { key: 'c', header: t('staff:worker.colPhone'), render: (p) => p.phone_masked }, { key: 'go', header: '', render: (p) => <Link to={`/worker/screen/${p.id}`} className="text-brand" onClick={(e) => e.stopPropagation()}>{t('staff:worker.enterResult')}</Link> }]} />}</Async></div>
    <h2 className="mb-3 mt-7 text-xl">{t('staff:worker.recent')}</h2><Async q={cases} empty={(d) => !d.items.length}>{(d) => <DataTable rows={d.items.slice(0, 5)} columns={[{ key: 'p', header: t('staff:worker.colPatient'), render: (c) => c.patient.full_name }, { key: 'g', header: t('staff:worker.colProgram'), render: (c) => programText(c.program_code, c.program_name) }, { key: 'l', header: t('staff:case.level'), render: (c) => <ActionabilityChip level={c.actionability} /> }, { key: 's', header: t('staff:case.status'), render: (c) => <StatusBadge status={c.status} label={c.status_label} /> }, { key: 'o', header: t('staff:worker.colOpened'), render: (c) => fmtDateTime(c.opened_at) }]} />}</Async></>;
}
export function RegisterPatientPage() {
  const { t } = useTranslation(); const nav = useNavigate(); const m = useCreatePatient();
  return <><PageHeader title={t('staff:nav.register')} subtitle={t('staff:worker.registerSub')} />
    <div className="card"><PatientForm busy={m.isPending} onSubmit={(v) => m.mutate({ ...v, consent_notifications: true }, { onSuccess: (p) => nav(`/worker/screen/${p.id}`) })} /></div></>;
}
export function ScreeningEntryPage() {
  const { t } = useTranslation(); const { patientId } = useParams(); const patient = usePatient(patientId); const programs = usePrograms(); const [code, setCode] = useState('DIABETES'); const program = useProgram(code);
  const [values, setValues] = useState<Record<string, any>>({}); const [attempted, setAttempted] = useState(false); const [submitError, setSubmitError] = useState<{ title: string; details: string[] } | null>(null);
  const [done, setDone] = useState<{ message: string; screening: ScreeningOut; case: CaseSummary | null } | null>(null); const create = useCreateScreening();
  const keyRef = useRef<{ sig: string; key: string } | null>(null); const alertRef = useRef<HTMLDivElement>(null);
  useEffect(() => { setValues(program.data?.input_fields.some((f) => f.key === 'test_type') ? { test_type: 'HBA1C' } : {}); setAttempted(false); setSubmitError(null); }, [code, program.data?.code]);
  const clean = useMemo(() => cleanValues(program.data, values), [program.data, values]);
  const errors = useMemo(() => (attempted && program.data ? validateValues(program.data, values) : {}), [attempted, program.data, values]);
  const hasInput = Object.keys(clean).filter((k) => k !== 'test_type' && k !== 'method').length > 0;
  const dk = useDebounced(JSON.stringify(clean), 300); const dv = useMemo(() => JSON.parse(dk) as Record<string, any>, [dk]);
  const preview = useScreeningPreview(code, hasInput ? dv : undefined);
  const focusAlert = () => requestAnimationFrame(() => alertRef.current?.focus());
  const submit = () => {
    if (!patientId || !program.data || create.isPending) return;
    setSubmitError(null); setAttempted(true);
    if (Object.keys(validateValues(program.data, values)).length) { focusAlert(); return; }
    const payload = { patient_id: patientId, program_code: code, raw_values: clean }; const sig = JSON.stringify(payload);
    if (keyRef.current?.sig !== sig) keyRef.current = { sig, key: newIdempotencyKey() };   // same data retried => same key => never a duplicate case
    create.mutate({ ...payload, idempotency_key: keyRef.current.key }, {
      onSuccess: (r) => { keyRef.current = null; setDone({ message: r.message, screening: r.screening, case: r.case }); },
      onError: (e) => { setSubmitError(describeSubmitError(e)); focusAlert(); },
    });
  };
  if (patient.error) return <><PageHeader title={t('staff:worker.enterTitle')} /><ErrorState error={patient.error} retry={patient.refetch} /></>;
  if (done) {
    const c = done.case; const normal = done.screening.actionability === 'NORMAL';
    return <><PageHeader title={t('staff:worker.resultSaved')} /><div className="card border-brand/50"><p className="text-xl">✅ {dyn(done.message)}</p>
      <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-3">
        <div><dt className="label">{t('staff:worker.interpretedAs')}</dt><dd className="mt-1 space-y-1"><ActionabilityChip level={done.screening.actionability} /><div className="text-mute">{done.screening.reasons.map(dyn).join(' · ')}</div></dd></div>
        <div><dt className="label">{t('staff:worker.caseNo')}</dt><dd className="mt-1">{c ? <><b>{c.case_number}</b><div className="mt-1"><StatusBadge status={c.status} label={c.status_label} /></div></> : '—'}</dd></div>
        <div><dt className="label">{t('staff:worker.ownerLbl')}</dt><dd className="mt-1">{c?.owner ? <><b>{c.owner.full_name}</b><div className="text-mute">{roleText(c.owner.role)}</div></> : <span className={normal ? 'text-mute' : 'text-priority'}>{normal ? t('staff:worker.noOwnerNormal') : t('staff:worker.ownerPending')}</span>}</dd></div>
      </dl>
      <div className="mt-4 flex gap-2"><button className="btn btn-primary" onClick={() => { setDone(null); setValues(program.data?.input_fields.some((f) => f.key === 'test_type') ? { test_type: 'HBA1C' } : {}); setAttempted(false); }}>{t('staff:worker.another')}</button><Link className="btn" to="/worker/cases">{t('staff:worker.viewStatus')}</Link></div></div></>;
  }
  const errCount = Object.keys(errors).length;
  return <><PageHeader title={t('staff:worker.enterTitle')} subtitle={patient.data && `${patient.data.full_name} · ${patient.data.mrn} · ${langName(patient.data.preferred_language)} · ${enumLabel(patient.data.preferred_channel)}`} />
    <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]"><div className="card"><Tabs value={code} onChange={setCode} tabs={(programs.data ?? []).filter((p) => p.code !== 'BREAST_CANCER').map((p) => ({ key: p.code, label: enumLabel(p.code) }))} />
      {program.data ? <DynamicProgramForm program={program.data} values={values} onChange={setValues} errors={errors} /> : program.error ? <ErrorState error={program.error} retry={program.refetch} /> : <p className="mt-4 text-mute">{t('staff:worker.loadingForm')}</p>}
      <LivePreviewBanner preview={hasInput ? preview.data : undefined} loading={preview.isFetching} />
      {(errCount > 0 || submitError) && <div ref={alertRef} tabIndex={-1} role="alert" className="mt-4 rounded-xl border border-urgent/60 bg-urgent/10 p-4 outline-none">
        <b className="text-urgent">{submitError ? t('staff:worker.saveFailed') : t('staff:worker.fixFields')}</b>
        {submitError && <p className="mt-1 text-sm">{submitError.title}</p>}{submitError?.details.map((d) => <p key={d} className="text-sm text-mute">• {d}</p>)}</div>}
      <button className="btn btn-primary mt-5" disabled={!program.data || create.isPending} onClick={submit}>{create.isPending ? t('staff:ui.saving') : t('staff:worker.saveOpen')}</button></div>
      <div className="card"><h3>{t('patient:whatNext')}</h3><ol className="mt-3 space-y-3 text-sm text-mute"><li><b className="text-ink">1. {t('staff:worker.step1')}</b><br />{t('staff:worker.step1b')}</li><li><b className="text-ink">2. {t('staff:worker.step2')}</b><br />{t('staff:worker.step2b')}</li><li><b className="text-ink">3. {t('staff:worker.step3')}</b><br />{t('staff:worker.step3b')}</li></ol><p className="mt-4 text-xs text-mute">{t('staff:worker.engine')}</p></div></div></>;
}
export function WorkerCasesPage() {
  const { t } = useTranslation(); const q = useCases({ sort: 'opened' });
  return <><PageHeader title={t('staff:nav.caseStatus')} subtitle={t('staff:worker.casesSub')} /><Async q={q} empty={(d) => !d.items.length}>{(d) => <CaseTable cases={d.items} onOpen={() => undefined} />}</Async></>;
}
void EmptyState;
