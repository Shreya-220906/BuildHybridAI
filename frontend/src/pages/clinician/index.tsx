
import { useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams, Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import * as H from '../../api/hooks';
import type { AllowedAction, CaseSummary } from '../../api/types';
import { ActionBar, CaseHeader, CaseProgressStepper, CaseTable, CaseTimeline } from '../../components/cases/core';
import { AiSuggestionCard, Async, ErrorState, FilterBar, LoadingSkeleton, PageHeader, RiskBadge, Tabs } from '../../components/common';
import { AddNoteModal, AssignOwnerModal, BookAppointmentModal, CloseCaseModal, CompleteConsultModal, CreateReferralModal, EscalateModal, RematchModal, OrderTestModal, RecordTestResultModal, RejectReferralModal, ReportBarrierModal, RequestConsultModal } from '../../components/cases/Modals';
import { AlertList, AlertList as _A, AppointmentPanel, BarrierPanel, ClosurePanel, ConsultationPanel, NotesPanel, NotificationList, ReferralPanel, ScreeningSummary, TestPanel } from '../../components/cases/panels';
import { ReferralInboxItem } from '../../components/referral';
import { FormModal } from '../../components/forms/FormModal';
import { casePath } from '../../layouts';
import { useAuthStore } from '../../store/authStore';
import { useUiStore } from '../../store/uiStore';
import { STATUS_LABELS } from '../../lib/constants';
import { dyn, enumLabel, nextAction, programText, statusLabel } from '../../lib/dyn';
import { levelOrder } from '../../lib/status';
import { generateScreen2CareExplanation } from '../../lib/firebase';

const AWAITING = [
  'PATIENT_ACKNOWLEDGED',
  'CONSULTATION_PENDING',
  'CONSULTED',
  'CONFIRMATORY_TEST_PENDING',
  'CONFIRMATORY_TEST_DONE',
  'REFERRAL_PENDING',
];

export function ClinicianWorklistPage() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const user = useAuthStore((s) => s.user)!;
  const [sp] = useSearchParams();
  const [tab, setTab] = useState('mine');
  const [f, setF] = useState<Record<string, string>>({});

  const params = {
    ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)),
    q: sp.get('q') || undefined,
  };

  const mine = H.useMyCases(params);
  const all = H.useCases({
    ...params,
    urgent: tab === 'urgent' || undefined,
    overdue: tab === 'overdue' || undefined,
  });
  const alerts = H.useAlerts({ mine: true });

  const q = tab === 'urgent' || tab === 'overdue' ? all : mine;

  const rows = useMemo(
    () =>
      (q.data?.items ?? [])
        .filter((c) => tab !== 'awaiting' || AWAITING.includes(c.status))
        .sort(
          (a, b) =>
            levelOrder[a.actionability] - levelOrder[b.actionability] ||
            (a.current_step_due_at ?? '9').localeCompare(
              b.current_step_due_at ?? '9'
            )
        ),
    [q.data, tab]
  );

  return (
    <>
      <PageHeader
        title={t('staff:nav.worklist')}
        subtitle={t('staff:clin.worklistSub')}
      />

      <div className="grid gap-5 xl:grid-cols-[1fr_320px]">
        <div className="space-y-4">
          <Tabs
            value={tab}
            onChange={setTab}
            tabs={[
              { key: 'mine', label: t('staff:clin.tabMine') },
              { key: 'urgent', label: t('staff:level.URGENT') },
              { key: 'overdue', label: t('staff:clin.tabOverdue') },
              { key: 'awaiting', label: t('staff:clin.tabAwaiting') },
            ]}
          />

          <FilterBar
            values={f}
            onChange={(k, v) => setF({ ...f, [k]: v })}
            filters={[
              {
                key: 'program_code',
                label: t('staff:panel.program'),
                options: ['DIABETES', 'HYPERTENSION', 'CERVICAL_CANCER'].map(
                  (value) => ({ value, label: enumLabel(value) })
                ),
              },
              {
                key: 'actionability',
                label: t('staff:case.level'),
                options: ['URGENT', 'PRIORITY', 'ROUTINE_FOLLOWUP'].map(
                  (v) => ({ value: v, label: t(`staff:level.${v}`) })
                ),
              },
              {
                key: 'status',
                label: t('staff:case.status'),
                options: Object.keys(STATUS_LABELS)
                  .filter((s) => !s.startsWith('CLOSED'))
                  .map((v) => ({ value: v, label: statusLabel(v) })),
              },
            ]}
          />

          <Async q={q} empty={() => !rows.length}>
            {() => (
              <CaseTable
                cases={rows}
                onOpen={(c) => nav(casePath(user.role, c.id))}
              />
            )}
          </Async>
        </div>

        <aside className="card h-fit">
          <h3>{t('staff:clin.alertsForYou')}</h3>
          <AlertList alerts={alerts.data?.items ?? []} />
        </aside>
      </div>
    </>
  );
}

export function CaseWorkspacePage() {
  const { t } = useTranslation();
  const { caseId } = useParams();
  const user = useAuthStore((s) => s.user)!;
  const toast = useUiStore((s) => s.toast);

  const q = H.useCase(caseId);
  const check = H.useClosureCheck(caseId);

  const [tab, setTab] = useState('overview');
  const [m, setM] = useState<string | null>(null);

  // Firebase AI Logic state
  const [aiBusy, setAiBusy] = useState(false);
  const [aiText, setAiText] = useState('');
  const [aiSource, setAiSource] = useState('');
  const [aiError, setAiError] = useState('');

  const accept = H.useAcceptReferral();
  const attended = H.useMarkAttended();
  const missed = H.useMarkMissed();
  const ack = H.useAckAlert();
  const res = H.useResolveAlert();
  const msg = H.usePostMessage();
  const exec = H.useExecuteIntervention();
  const out = H.useInterventionOutcome();
  const mkInt = H.useCreateIntervention();

  const [sched, setSched] = useState<string | null>(null);
  const sch = H.useScheduleConsult();
  const [rematchId, setRematchId] = useState<string | null>(null);

  // Calls Firebase AI Logic. Uses the generic prompt without patient data.
  async function runFirebaseAI() {
    setAiBusy(true);
    setAiText('');
    setAiSource('');
    setAiError('');

    try {
      const result = await generateScreen2CareExplanation(
        'Explain in simple language why follow-up appointments are important for managing a chronic health condition. Give three short, supportive points. Do not diagnose or prescribe treatment.'
      );

      setAiText(result.text);
      setAiSource(result.inferenceSource);
    } catch (error) {
      setAiError(
        error instanceof Error
          ? error.message
          : 'Firebase AI request failed.'
      );
    } finally {
      setAiBusy(false);
    }
  }

  if (q.isLoading) return <LoadingSkeleton rows={6} />;
  if (q.error || !q.data) {
    return <ErrorState error={q.error} retry={q.refetch} />;
  }

  const c = q.data;
  const close = () => setM(null);

  const pendingRef = c.referrals.find((r) => r.status === 'PENDING');
  const booked = c.appointments.find((a) => a.status === 'BOOKED');
  const planned = c.interventions.find((i) => i.status === 'PLANNED');
  const rec = c.recommended_intervention;

  const handlers: Partial<Record<AllowedAction, () => void>> = {
    ADD_NOTE: () => setM('note'),
    ESCALATE: () => setM('escalate'),
    REASSIGN_OWNER: () => setM('assign'),
    REQUEST_CONSULT: () => setM('consult'),
    COMPLETE_CONSULT: () => setM('complete'),
    ORDER_TEST: () => setM('order'),
    RECORD_TEST_RESULT: () => setM('result'),
    CREATE_REFERRAL: () => setM('referral'),

    ACCEPT_REFERRAL: () =>
      pendingRef &&
      accept.mutate(
        { id: pendingRef.id },
        { onSuccess: () => toast(t('staff:toast.referralAccepted')) }
      ),

    REJECT_REFERRAL: () => setM('reject'),
    BOOK_APPOINTMENT: () => setM('book'),
    MARK_ATTENDED: () => booked && setM('attended'),
    MARK_MISSED: () => booked && missed.mutate({ id: booked.id }),
    REPORT_BARRIER: () => setM('barrier'),

    EXECUTE_INTERVENTION: () =>
      planned &&
      exec.mutate(
        { id: planned.id },
        { onSuccess: () => toast(t('staff:toast.interventionExecuted')) }
      ),

    PROPOSE_CLOSURE: () => setM('propose'),
    CLOSE_CASE: () => setM('close'),
  };

  const tabs = [
    'overview',
    'timeline',
    'consult',
    'tests',
    'referral',
    'appts',
    'barriers',
    'notes',
  ].map((key) => ({
    key,
    label: t(`staff:clin.${key}`),
  }));

  return (
    <div className="space-y-5">
      <Link
        to=".."
        relative="path"
        onClick={(e) => {
          e.preventDefault();
          history.back();
        }}
        className="pill inline-block"
      >
        ← {t('common:back')}
      </Link>

      <div className="card">
        <CaseHeader c={c} />
        <div className="mt-4">
          <CaseProgressStepper status={c.status} />
        </div>
        <div className="mt-4">
          <ActionBar allowed={c.allowed_actions} handlers={handlers} />
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_340px]">
        <div className="space-y-4">
          <Tabs value={tab} onChange={setTab} tabs={tabs} />

          {tab === 'overview' && (
            <div className="grid gap-4 lg:grid-cols-2">
              <ScreeningSummary s={c.screening} />
              <div>
                <h3 className="mb-2">{t('staff:clin.patientNotices')}</h3>
                <NotificationList items={c.notifications} />
              </div>
            </div>
          )}

          {tab === 'timeline' && (
            <div className="card">
              <CaseTimeline events={c.timeline} />
            </div>
          )}

          {tab === 'consult' && (
            <ConsultationPanel
              consults={c.consultations}
              onMessage={(id, body) => msg.mutate({ id, body })}
              onSchedule={user.role === 'CLINICIAN' ? setSched : undefined}
            />
          )}

          {tab === 'tests' && <TestPanel tests={c.tests} />}

          {tab === 'referral' && (
            <ReferralPanel
              referrals={c.referrals}
              onRematch={(id) => setRematchId(id)}
            />
          )}

          {tab === 'appts' && (
            <AppointmentPanel appts={c.appointments} />
          )}

          {tab === 'barriers' && (
            <BarrierPanel
              barriers={c.barriers}
              interventions={c.interventions}
              recommendation={rec}
              busy={mkInt.isPending}
              onAccept={() =>
                rec &&
                mkInt.mutate(
                  {
                    id: c.id,
                    type: rec.type,
                    channel: rec.channel,
                    accepted_recommendation: true,
                  },
                  {
                    onSuccess: () =>
                      toast(t('staff:toast.recoveryAccepted')),
                  }
                )
              }
              onOverride={() => setM('barrier')}
              onExecute={(id) => exec.mutate({ id })}
              onOutcome={(id, success) => out.mutate({ id, success })}
            />
          )}

          {tab === 'notes' && (
            <NotesPanel
              events={c.timeline}
              onAdd={() => setM('note')}
            />
          )}
        </div>

        <aside className="space-y-4">
          <div className="card">
            <h3>{t('staff:clin.dropRisk')}</h3>
            <RiskBadge
              band={c.risk.band}
              score={c.risk.score}
              factors={c.risk.top_factors}
            />
            <ul className="mt-3 space-y-1 text-sm text-mute">
              {c.risk.top_factors.map((f) => (
                <li key={f.factor}>
                  {f.direction === 'UP' ? '▲' : '▼'} {dyn(f.factor)}{' '}
                  <span className="opacity-60">
                    ({Math.round(f.contribution * 100)}%)
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-mute">
              {t('staff:clin.aiOnly')}
            </p>
          </div>

          {/* Firebase AI Logic integration */}
          <div className="card">
            <h3 className="mb-2">Screen2Care AI</h3>
            <p className="mb-3 text-sm text-mute">
              AI-generated follow-up guidance.
            </p>

            <button
              type="button"
              className="btn btn-primary w-full"
              disabled={aiBusy}
              onClick={runFirebaseAI}
            >
              {aiBusy ? 'Generating…' : 'Generate follow-up guidance'}
            </button>

            {aiError && (
              <p className="mt-3 text-sm text-red-600" role="alert">
                {aiError}
              </p>
            )}

            {aiText && (
              <div className="mt-3 rounded-lg bg-s2/60 p-3">
                <p className="text-sm leading-relaxed">{aiText}</p>
                <p className="mt-2 text-xs text-mute">
                  Inference source: {aiSource}
                </p>
              </div>
            )}
          </div>

          {rec && tab !== 'barriers' && (
            <AiSuggestionCard
              busy={mkInt.isPending}
              title={t('staff:clin.recovery', { t: enumLabel(rec.type) })}
              onAccept={() =>
                mkInt.mutate(
                  {
                    id: c.id,
                    type: rec.type,
                    channel: rec.channel,
                    accepted_recommendation: true,
                  },
                  {
                    onSuccess: () =>
                      toast(t('staff:toast.recoveryAccepted')),
                  }
                )
              }
              onOverride={() => setM('barrier')}
            >
              <p>{dyn(rec.reasons[0])}</p>
            </AiSuggestionCard>
          )}

          <ClosurePanel
            check={check.data}
            closed={!!c.closure || c.status.startsWith('CLOSED_')}
            canClose={c.allowed_actions.includes('CLOSE_CASE')}
            onClose={() => setM('close')}
            onPropose={
              c.allowed_actions.includes('PROPOSE_CLOSURE')
                ? () => setM('propose')
                : undefined
            }
          />

          <div className="card">
            <h3>{t('staff:layout.alerts')}</h3>
            <AlertList
              alerts={c.alerts}
              onAck={(id) => ack.mutate({ id })}
              onResolve={(id) => res.mutate({ id })}
            />
          </div>
        </aside>
      </div>

      <RematchModal
        open={!!rematchId}
        onClose={() => setRematchId(null)}
        c={c}
        referralId={rematchId}
      />

      <AssignOwnerModal
        open={m === 'assign'}
        onClose={close}
        c={c}
      />

      <EscalateModal
        open={m === 'escalate'}
        onClose={close}
        c={c}
      />

      <AddNoteModal
        open={m === 'note'}
        onClose={close}
        c={c}
      />

      <RequestConsultModal
        open={m === 'consult'}
        onClose={close}
        c={c}
      />

      <CompleteConsultModal
        open={m === 'complete'}
        onClose={close}
        c={c}
      />

      <OrderTestModal
        open={m === 'order'}
        onClose={close}
        c={c}
      />

      <RecordTestResultModal
        open={m === 'result'}
        onClose={close}
        c={c}
      />

      <CreateReferralModal
        open={m === 'referral'}
        onClose={close}
        c={c}
      />

      <RejectReferralModal
        open={m === 'reject'}
        onClose={close}
        c={c}
      />

      <ReportBarrierModal
        open={m === 'barrier'}
        onClose={close}
        c={c}
      />

      <BookAppointmentModal
        open={m === 'book'}
        onClose={close}
        c={c}
      />

      <CloseCaseModal
        open={m === 'close'}
        onClose={close}
        c={c}
      />

      <CloseCaseModal
        open={m === 'propose'}
        onClose={close}
        c={c}
        mode="propose"
      />

      <FormModal
        open={m === 'attended'}
        onClose={close}
        title={t('staff:modal.markAttended')}
        fields={[
          {
            name: 'treatment',
            label: t('staff:modal.treatmentQ'),
            type: 'select',
            default: 'no',
            options: [
              { value: 'no', label: t('staff:modal.noNotYet') },
              { value: 'yes', label: t('staff:modal.yesCare') },
            ],
          },
          {
            name: 'note',
            label: t('staff:modal.note'),
          },
        ]}
        onSubmit={(v) =>
          booked &&
          attended.mutate(
            {
              id: booked.id,
              note: v.note,
              treatment_started: v.treatment === 'yes',
            },
            { onSuccess: close }
          )
        }
      />

      <FormModal
        open={!!sched}
        onClose={() => setSched(null)}
        title={t('staff:modal.scheduleConsult')}
        fields={[
          {
            name: 'scheduled_at',
            label: t('staff:modal.when'),
            type: 'datetime-local',
            required: true,
          },
          {
            name: 'mode',
            label: t('staff:modal.mode'),
            type: 'select',
            default: 'TELE',
            options: ['TELE', 'IN_PERSON', 'ASYNC_MESSAGE'],
          },
        ]}
        onSubmit={(v) =>
          sched &&
          sch.mutate(
            {
              id: sched,
              scheduled_at: new Date(v.scheduled_at).toISOString(),
              mode: v.mode,
            },
            { onSuccess: () => setSched(null) }
          )
        }
      />
    </div>
  );
}

export function ConsultInboxPage() {
  const { t } = useTranslation();
  const q = H.useConsultInbox();
  const msg = H.usePostMessage();
  const [sched, setSched] = useState<string | null>(null);
  const sch = H.useScheduleConsult();
  const nav = useNavigate();
  const user = useAuthStore((s) => s.user)!;

  return (
    <>
      <PageHeader
        title={t('staff:clin.consultInbox')}
        subtitle={t('staff:clin.consultSub')}
      />

      <Async q={q} empty={(d) => !d.length}>
        {(d) => (
          <div className="space-y-4">
            {d.map((c) => (
              <div key={c.id}>
                <ConsultationPanel
                  consults={[c]}
                  onMessage={(id, body) => msg.mutate({ id, body })}
                  onSchedule={setSched}
                />
                {c.case_id && (
                  <button
                    className="pill mt-2"
                    onClick={() =>
                      nav(casePath(user.role, c.case_id!))
                    }
                  >
                    {t('staff:clin.openCase')}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </Async>

      <FormModal
        open={!!sched}
        onClose={() => setSched(null)}
        title={t('staff:modal.scheduleConsult')}
        fields={[
          {
            name: 'scheduled_at',
            label: t('staff:modal.when'),
            type: 'datetime-local',
            required: true,
          },
          {
            name: 'mode',
            label: t('staff:modal.mode'),
            type: 'select',
            default: 'TELE',
            options: ['TELE', 'IN_PERSON'],
          },
        ]}
        onSubmit={(v) =>
          sched &&
          sch.mutate(
            {
              id: sched,
              scheduled_at: new Date(v.scheduled_at).toISOString(),
              mode: v.mode,
            },
            { onSuccess: () => setSched(null) }
          )
        }
      />
    </>
  );
}

export function ReferralInboxPage() {
  const { t } = useTranslation();
  const [st, setSt] = useState('PENDING');
  const q = H.useReferralInbox(st);
  const accept = H.useAcceptReferral();
  const reject = H.useRejectReferral();
  const [rej, setRej] = useState<string | null>(null);
  const toast = useUiStore((s) => s.toast);

  return (
    <>
      <PageHeader
        title={t('staff:clin.refInbox')}
        subtitle={t('staff:clin.refSub')}
      />

      <div className="mb-4">
        <Tabs
          value={st}
          onChange={setSt}
          tabs={['PENDING', 'ACCEPTED', 'REJECTED'].map((k) => ({
            key: k,
            label: enumLabel(k),
          }))}
        />
      </div>

      <Async q={q} empty={(d) => !d.length}>
        {(d) => (
          <div className="space-y-3">
            {d.map((r) => (
              <ReferralInboxItem
                key={r.id}
                referral={r}
                onAccept={() =>
                  accept.mutate(
                    { id: r.id },
                    {
                      onSuccess: () =>
                        toast(t('staff:toast.referralAccepted2')),
                    }
                  )
                }
                onReject={() => setRej(r.id)}
              />
            ))}
          </div>
        )}
      </Async>

      <FormModal
        open={!!rej}
        onClose={() => setRej(null)}
        title={t('staff:modal.rejectReferral')}
        submitLabel={t('staff:modal.reject')}
        busy={reject.isPending}
        fields={[
          {
            name: 'reason_code',
            label: t('staff:modal.reason'),
            type: 'select',
            required: true,
            options: [
              'NO_CAPACITY',
              'WRONG_SPECIALTY',
              'INCOMPLETE_INFO',
              'OTHER',
            ],
          },
          {
            name: 'reason_text',
            label: t('staff:modal.details'),
            type: 'textarea',
            required: true,
          },
        ]}
        onSubmit={(v) =>
          rej &&
          reject.mutate(
            {
              id: rej,
              reason_code: v.reason_code,
              reason_text: v.reason_text,
            },
            {
              onSuccess: () => {
                setRej(null);
                toast(t('staff:toast.rejected'));
              },
            }
          )
        }
      />
    </>
  );
}

void _A;
void ({} as CaseSummary);
