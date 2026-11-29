
import { useState } from 'react';
import clsx from 'clsx';
import { useTranslation } from 'react-i18next';
import type {
  CaseDetail,
  CaseSummary,
  Explain,
  InterventionRecommendation,
} from '../../api/types';
import { SpeakButton, LanguageSwitch } from '../common';
import { BARRIERS, BARRIER_ICON } from '../../lib/constants';
import { fmtDateTime } from '../../lib/format';
import { nextAction } from '../../lib/dyn';

const BAND: Record<string, string> = {
  URGENT: 'from-urgent to-rose-400',
  PRIORITY: 'from-priority to-amber-400',
  ROUTINE_FOLLOWUP: 'from-routine to-sky-400',
  NORMAL: 'from-ok to-emerald-400',
};

export function ResultExplainerCard({
  explain,
  level,
}: {
  explain: Explain;
  level: string;
}) {
  const { t } = useTranslation('patient');
  const [aiText, setAiText] = useState('');
  const [source, setSource] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function explainWithFirebaseAI() {
    setBusy(true);
    setError('');
    setAiText('');
    setSource('');

    try {
      const { generateScreen2CareExplanation } = await import('../../lib/firebase');

      const result = await generateScreen2CareExplanation(
        `Rewrite the following existing patient explanation in simpler, clear language.
Do not add a diagnosis, treatment, medication, or new medical advice.
Do not change its meaning or urgency.
If something is unclear, say the patient should ask their healthcare professional.

Existing explanation:
${explain.text}`
      );

      setAiText(result.text);
      setSource(result.inferenceSource);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Firebase AI explanation failed.'
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <div
        className={clsx(
          'mb-3 h-1.5 rounded-full bg-gradient-to-r',
          BAND[level]
        )}
      />

      <p className="text-[20px] leading-relaxed">{explain.text}</p>
      <p className="mt-2 text-sm text-mute">{t('notDiagnosis')}</p>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <SpeakButton
          text={explain.text}
          lang={explain.language}
          audioUrl={explain.audio_url}
          label={t('readAloud')}
        />
        <LanguageSwitch />
      </div>

      <div className="mt-4 border-t border-line pt-3">
        <button
          type="button"
          className="btn btn-primary w-full"
          disabled={busy}
          onClick={explainWithFirebaseAI}
        >
          {busy ? 'Generating explanation…' : 'Simplify with Firebase AI'}
        </button>

        {error && (
          <p className="mt-2 text-sm text-red-600" role="alert">
            {error}
          </p>
        )}

        {aiText && (
          <div className="mt-3 rounded-xl bg-s2/60 p-3">
            <p className="text-base leading-relaxed">{aiText}</p>
            <p className="mt-2 text-xs text-mute">
              Firebase AI inference: {source}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

export function UnderstandingCheck({
  onAnswer,
  busy,
}: {
  onAnswer: (understood: boolean) => void;
  busy?: boolean;
}) {
  const { t } = useTranslation('patient');

  return (
    <div className="card">
      <h3 className="text-xl">{t('understandQ')}</h3>
      <div className="mt-3 grid gap-2">
        <button
          className="btn btn-primary !min-h-[56px] text-lg"
          disabled={busy}
          onClick={() => onAnswer(true)}
        >
          ✓ {t('yes')}
        </button>
        <button
          className="btn !min-h-[56px] text-lg"
          disabled={busy}
          onClick={() => onAnswer(false)}
        >
          ✕ {t('no')}
        </button>
      </div>
    </div>
  );
}

export function NextStepCard({
  c,
  primaryCta,
}: {
  c: CaseSummary | CaseDetail;
  primaryCta?: { label: string; onClick: () => void };
}) {
  const { t } = useTranslation('patient');

  return (
    <div className="card border-brand/50">
      <div className="text-sm text-mute">{t('nextStep')}</div>
      <div className="mt-1 font-display text-2xl">
        {nextAction(c.status, c.next_action, true)}
      </div>
      <div className="mt-2 text-sm text-mute">
        {c.owner && (
          <>
            {t('owner')}: <b className="text-ink">{c.owner.full_name}</b> ·{' '}
          </>
        )}
        {c.current_step_due_at && (
          <>
            {t('due')} {fmtDateTime(c.current_step_due_at)}
          </>
        )}
      </div>
      {primaryCta && (
        <button
          className="btn btn-primary mt-3 w-full !min-h-[52px] text-lg"
          onClick={primaryCta.onClick}
        >
          {primaryCta.label}
        </button>
      )}
    </div>
  );
}

export function BarrierQuestion({
  onSelect,
}: {
  onSelect: (category: string, text?: string) => void;
}) {
  const { t } = useTranslation('barriers');
  const [other, setOther] = useState(false);
  const [txt, setTxt] = useState('');

  return (
    <div>
      <div className="grid grid-cols-2 gap-3">
        {BARRIERS.map((b) => (
          <button
            key={b}
            className="card flex min-h-[96px] flex-col items-center justify-center gap-1 transition hover:border-brand"
            onClick={() => onSelect(b)}
          >
            <span className="text-3xl">{BARRIER_ICON[b]}</span>
            <span>{t(b)}</span>
          </button>
        ))}
        <button
          className="card min-h-[96px] hover:border-brand"
          onClick={() => setOther(true)}
        >
          <span className="text-3xl">…</span>
          <br />
          {t('OTHER')}
        </button>
      </div>
      {other && (
        <div className="mt-3 flex gap-2">
          <input
            className="input"
            value={txt}
            onChange={(e) => setTxt(e.target.value)}
            aria-label={t('OTHER')}
          />
          <button
            className="btn btn-primary"
            disabled={!txt}
            onClick={() => onSelect('OTHER', txt)}
          >
            {t('patient:ok')}
          </button>
        </div>
      )}
    </div>
  );
}

export function RecoveryOfferCard({
  rec,
  onBook,
  onCall,
}: {
  rec: InterventionRecommendation;
  onBook: () => void;
  onCall: () => void;
}) {
  const { t } = useTranslation('patient');
  const book = [
    'EVENING_SLOT_OFFER',
    'NEARER_PROVIDER_OFFER',
    'RESCHEDULE_OFFER',
    'TELECONSULT_OFFER',
  ].includes(rec.type);

  return (
    <div className="card border-brand/50">
      <div className="text-sm text-mute">{t('offerTitle')}</div>
      <div className="mt-1 font-display text-2xl">
        {t(`offer.${rec.type}`, { defaultValue: rec.type })}
      </div>
      <button
        className="btn btn-primary mt-3 w-full !min-h-[52px] text-lg"
        onClick={book ? onBook : onCall}
      >
        {book ? t('book') : t('ok')}
      </button>
    </div>
  );
}

export function ConsentToggles({
  values,
  onChange,
}: {
  values: {
    consent_notifications: boolean;
    consent_share_across_providers: boolean;
    consent_analytics: boolean;
  };
  onChange: (k: string, v: boolean) => void;
}) {
  const { t } = useTranslation('patient');

  return (
    <div className="card">
      <h3 className="mb-2 text-xl">{t('consents')}</h3>
      {(
        [
          ['consent_notifications', 'consentNotif'],
          ['consent_share_across_providers', 'consentShare'],
          ['consent_analytics', 'consentAnalytics'],
        ] as const
      ).map(([k, l]) => (
        <label
          key={k}
          className="flex items-center justify-between gap-3 border-t border-line py-3 first:border-0"
        >
          <span>{t(l)}</span>
          <input
            type="checkbox"
            className="h-6 w-6 accent-teal-400"
            checked={values[k]}
            onChange={(e) => onChange(k, e.target.checked)}
          />
        </label>
      ))}
    </div>
  );
}
