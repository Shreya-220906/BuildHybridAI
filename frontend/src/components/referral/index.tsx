import { useState } from 'react';
import clsx from 'clsx';
import { useTranslation } from 'react-i18next';
import type { ProviderOption, ReferralOut, SlotOut } from '../../api/types';
import { fmtDate, fmtDateTime, fmtTime, rupees } from '../../lib/format';
import { ActionabilityChip, EmptyState } from '../common';
import { dyn, enumLabel, langName, programText } from '../../lib/dyn';

export function ProviderMatchTable({ options, onSelect, selectedId }: { options: ProviderOption[]; onSelect: (o: ProviderOption) => void; selectedId?: string }) {
  const { t } = useTranslation(); const [why, setWhy] = useState<string | null>(null); const ctx = options[0];
  return <div className="space-y-3">{ctx?.condition && <div className="rounded-xl border border-brand/40 bg-brand/5 p-3 text-sm" data-testid="match-context"><div><b>{t('staff:referral.condition')}:</b> {programText(ctx.condition_code ?? '', ctx.condition)}{ctx.actionability && <> · <ActionabilityChip level={ctx.actionability} /></>}</div><div><b>{t('staff:referral.needs')}:</b> {enumLabel(ctx.specialty ?? '')}</div>{ctx.condition_detail && <div className="text-mute">{ctx.condition_detail.split('; ').map(dyn).join(' · ')}</div>}</div>}{options.map((o) => (
    <div key={o.org_id} className={clsx('card', selectedId === o.org_id && 'border-brand')}>
      <div className="flex flex-wrap items-center gap-3">
        <span className={clsx('grid h-9 w-9 place-items-center rounded-full font-bold', o.rank === 1 ? 'bg-brand text-[#032]' : 'bg-s2 text-mute')}>{o.rank}</span>
        <div className="min-w-[160px] flex-1"><div className="font-semibold">{o.org_name} {o.rank === 1 && <span className="chip text-brand border-brand/40 bg-brand/10 ml-1">{t('common:aiSuggestion')}</span>}</div>
          <div className="mt-1 flex flex-wrap gap-1.5 text-xs">{o.condition && <span className="chip text-brand border-brand/40 bg-brand/10">{programText(o.condition_code ?? '', o.condition)}</span>}{o.specialty && <span className="chip text-routine border-routine/40 bg-routine/10">{enumLabel(o.specialty)}</span>}</div><div className="text-sm text-mute">{t('staff:ui.km', { n: o.distance_km })} · {t('staff:ui.dWait', { n: o.est_wait_days })} · {'₹'.repeat(o.cost_tier)} {rupees(o.est_cost_inr)} · {o.languages.map(langName).join(' / ')}</div>
          <div className="text-xs text-mute">{t('staff:referral.nextSlot', { d: fmtDateTime(o.next_slot), p: Math.round(o.acceptance_rate * 100) })}</div></div>
        <button className="pill" onClick={() => setWhy(why === o.org_id ? null : o.org_id)} aria-expanded={why === o.org_id}>{t('staff:referral.why')}</button>
        <button className={clsx('btn', selectedId === o.org_id ? 'btn-primary' : '')} onClick={() => onSelect(o)}>{selectedId === o.org_id ? t('staff:referral.selected') : t('staff:referral.choose')}</button></div>
      {why === o.org_id && <div className="mt-3 rounded-xl bg-s2/60 p-3"><p className="text-sm">{dyn(o.explanation.summary)} · {t('staff:referral.score', { n: o.explanation.score })}</p>
        {o.explanation.components.map((c) => <div key={c.name} className="mt-2 flex items-center gap-3 text-sm"><span className="w-28 text-mute">{enumLabel(c.name)}</span><span className="h-2 flex-1 overflow-hidden rounded-full bg-s1"><i className="block h-full rounded-full bg-brand" style={{ width: `${c.value * 100}%` }} /></span><span className="w-12 text-right text-xs text-mute">{t('staff:referral.weight', { n: c.weight })}</span><span className="hidden flex-[2] text-xs text-mute md:block">{dyn(c.note)}</span></div>)}</div>}
    </div>))}</div>;
}
export function ReferralInboxItem({ referral, onAccept, onReject }: { referral: ReferralOut; onAccept: () => void; onReject: () => void }) {
  const { t } = useTranslation(); const c = referral.case;
  return <div className="card"><div className="flex flex-wrap items-start justify-between gap-3"><div>
    <div className="font-display text-lg">{c?.patient.full_name} <span className="text-sm text-mute">· {c?.case_number}</span></div>
    <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-mute">{c && <ActionabilityChip level={c.actionability} />}{referral.condition && <span>{t('staff:referral.condition')}: <b className="text-ink">{programText(referral.condition_code ?? '', referral.condition)}</b></span>}<span>{t('staff:referral.needs')}: <b className="text-ink">{enumLabel(referral.specialty_required)}</b></span><span>{t('staff:referral.from', { org: referral.from_org_name })}</span><span>{t('staff:panel.acceptBy', { d: fmtDateTime(referral.accept_by) })}</span></div></div>
    {referral.status === 'PENDING' && <div className="flex gap-2"><button className="btn btn-primary" onClick={onAccept}>{t('common:accept')}</button><button className="btn btn-danger" onClick={onReject}>{t('staff:modal.reject')}</button></div>}</div>
    <p className="mt-3 text-sm"><b>{t('staff:referral.reasonLbl')}:</b> {referral.reason}</p><p className="text-sm text-mute">{referral.clinical_summary}</p>
    {referral.match_explanation && <p className="mt-2 text-xs text-brand">{t('staff:panel.aiMatch', { s: dyn(referral.match_explanation.summary) })}</p>}</div>;
}
export function SlotPicker({ slots, onPick, selectedId, evening, tele, onFilters, nearest }: { slots: SlotOut[]; onPick: (s: SlotOut) => void; selectedId?: string; evening: boolean; tele: boolean; onFilters: (f: { evening: boolean; tele: boolean }) => void; nearest?: boolean }) {
  const { t } = useTranslation('patient');
  const groups = slots.reduce<Record<string, SlotOut[]>>((a, s) => { (a[fmtDate(s.slot_start)] ||= []).push(s); return a; }, {});
  return <div>
    <div className="mb-3 flex flex-wrap gap-2"><button className={clsx('pill', nearest && 'pill-on')} disabled>{t('nearest')}</button>
      <button className={clsx('pill', evening && 'pill-on')} aria-pressed={evening} onClick={() => onFilters({ evening: !evening, tele })}>🌙 {t('evening')}</button>
      <button className={clsx('pill', tele && 'pill-on')} aria-pressed={tele} onClick={() => onFilters({ evening, tele: !tele })}>📱 {t('tele')}</button></div>
    {slots.length === 0 ? <EmptyState title={t('noSlots')} /> : Object.entries(groups).slice(0, 7).map(([d, list]) => <div key={d} className="mb-3"><div className="mb-1.5 text-sm font-semibold text-mute">{d}</div>
      <div className="flex flex-wrap gap-2">{list.map((s) => <button key={s.id} onClick={() => onPick(s)} className={clsx('btn !min-h-[48px]', selectedId === s.id && 'btn-primary')}>{fmtTime(s.slot_start)}{s.mode === 'TELE' ? ' 📱' : ''}{s.is_evening ? ' 🌙' : ''}</button>)}</div></div>)}</div>;
}
