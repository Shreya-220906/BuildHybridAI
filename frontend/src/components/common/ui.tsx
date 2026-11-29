import { ReactNode, useEffect } from 'react';
import clsx from 'clsx';
import { useTranslation } from 'react-i18next';
import type { ActionabilityLevel, CaseStatus, Language } from '../../api/types';
import { STATUS_LABELS, isClosed } from '../../lib/constants';
import { statusTone, levelLabel } from '../../lib/status';
import { hoursUntil } from '../../lib/format';
import { useUiStore } from '../../store/uiStore';
import { speak, canSpeak } from '../../lib/speech';
import { dyn, enumLabel, statusLabel } from '../../lib/dyn';

const TONE: Record<string, string> = { brand: 'text-brand border-brand/40 bg-brand/10', ok: 'text-ok border-ok/40 bg-ok/10', warn: 'text-priority border-priority/40 bg-priority/10', info: 'text-routine border-routine/40 bg-routine/10', mute: 'text-mute border-line' };

export function StatusBadge({ status, label }: { status: CaseStatus | string; label?: string }) {
  useTranslation();
  return <span className={clsx('chip', TONE[statusTone(status)])}>{isClosed(status) && '✓ '}{statusLabel(status, label ?? STATUS_LABELS[status] ?? status)}</span>;
}
export function ActionabilityChip({ level }: { level: ActionabilityLevel }) {
  useTranslation();
  const c = { NORMAL: TONE.mute, ROUTINE_FOLLOWUP: TONE.info, PRIORITY: TONE.warn, URGENT: 'text-urgent border-urgent/50 bg-urgent/10' }[level];
  return <span className={clsx('chip', c)}>{level === 'URGENT' && <i className="pulse-dot inline-block h-2 w-2 rounded-full bg-urgent" />}{levelLabel(level)}</span>;
}
export function SlaTimer({ dueAt, isOverdue }: { dueAt: string | null; isOverdue: boolean }) {
  const { t } = useTranslation();
  if (!dueAt) return <span className="text-mute">—</span>;
  const h = hoursUntil(dueAt) ?? 0;
  if (isOverdue || h < 0) return <span className="text-urgent font-medium">{t('staff:ui.overdue', { h: Math.abs(h) })}</span>;
  return <span className={h <= 4 ? 'text-priority' : 'text-mute'}>{t('staff:ui.dueIn', { v: h >= 48 ? t('staff:ui.days', { n: Math.round(h / 24) }) : t('staff:ui.hours', { n: h }) })}</span>;
}
export function OwnerPill({ owner, onChange }: { owner: { full_name: string } | null; onChange?: () => void }) {
  const { t } = useTranslation();
  const inner = owner
    ? <><span className="grid h-6 w-6 place-items-center rounded-full bg-brand/20 text-xs font-semibold text-brand">{owner.full_name[0]}</span>{owner.full_name}</>
    : <span className="chip text-priority border-priority/40 bg-priority/10">⚠ {t('common:unassigned')}</span>;
  return onChange ? <button className="inline-flex items-center gap-2 rounded-full hover:bg-s2 pr-2" onClick={onChange}>{inner}</button> : <span className="inline-flex items-center gap-2">{inner}</span>;
}
export function RiskBadge({ band, score, factors }: { band: string | null; score?: number | null; factors?: { factor: string; contribution: number; direction: string }[] }) {
  const { t } = useTranslation();
  if (!band) return null;
  const c = band === 'HIGH' ? 'text-urgent border-urgent/40 bg-urgent/10' : band === 'MEDIUM' ? TONE.warn : TONE.ok;
  const tip = (factors || []).map((f) => `${f.direction === 'UP' ? '▲' : '▼'} ${dyn(f.factor)} (${Math.round(f.contribution * 100)}%)`).join('\n');
  return <span title={tip} className={clsx('chip cursor-help', c)}>{t('staff:ui.aiRisk', { band: enumLabel(band) })}{score != null && ` ${Math.round(score * 100)}%`}</span>;
}
export function AiSuggestionCard({ title, children, onAccept, onOverride, busy }: { title: string; children: ReactNode; onAccept?: () => void; onOverride?: () => void; busy?: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="rounded-2xl border border-dashed border-brand/50 bg-brand/5 p-4">
      <div className="text-xs font-semibold tracking-wide text-brand">{t('staff:ui.aiTag')}</div>
      <div className="mt-1 font-display text-lg">{title}</div>
      <div className="mt-2 text-sm text-ink/90">{children}</div>
      {(onAccept || onOverride) && <div className="mt-3 flex gap-2">
        {onAccept && <button className="btn btn-primary" disabled={busy} onClick={onAccept}>{t('common:accept')}</button>}
        {onOverride && <button className="btn" disabled={busy} onClick={onOverride}>{t('common:override')}</button>}</div>}
    </div>
  );
}
export function EmptyState({ title, hint, children }: { title?: string; hint?: string; children?: ReactNode }) {
  const { t } = useTranslation();
  return <div className="card text-center py-10"><div className="text-3xl">🩺</div><div className="mt-2 font-display text-lg">{title ?? t('common:noData')}</div>{hint && <p className="text-mute mt-1">{hint}</p>}{children}</div>;
}
export function ErrorState({ error, retry }: { error: any; retry?: () => void }) {
  const { t } = useTranslation();
  return <div className="card border-urgent/40 text-center py-8"><div className="text-urgent font-semibold">{t('common:error')}</div><p className="text-mute text-sm mt-1">{error?.message ?? t('staff:ui.unknownError')}</p>{retry && <button className="btn mt-3" onClick={retry}>{t('common:retry')}</button>}</div>;
}
export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return <div className="space-y-3" aria-busy="true">{Array.from({ length: rows }).map((_, i) => <div key={i} className="h-14 animate-pulse rounded-xl bg-white/5 border border-line" />)}</div>;
}
/** Wrap a query result: loading / error / empty / data */
export function Async<T>({ q, empty, children }: { q: { data?: T; isLoading: boolean; error: any; refetch: () => void }; empty?: (d: T) => boolean; children: (d: T) => ReactNode }) {
  if (q.isLoading) return <LoadingSkeleton />;
  if (q.error) return <ErrorState error={q.error} retry={q.refetch} />;
  if (q.data == null || (empty && empty(q.data))) return <EmptyState />;
  return <>{children(q.data)}</>;
}
export function ToastHost() {
  const { toasts, dismiss } = useUiStore();
  return <div className="fixed bottom-4 left-1/2 z-[60] flex -translate-x-1/2 flex-col gap-2 px-3" role="status" aria-live="polite">
    {toasts.map((t) => <button key={t.id} onClick={() => dismiss(t.id)} className={clsx('rounded-xl px-4 py-3 text-left font-medium shadow-xl', t.kind === 'error' ? 'bg-urgent text-[#2a0710]' : 'bg-brand text-[#032]')}>{t.text}</button>)}</div>;
}
export function Modal({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  const { t } = useTranslation();
  useEffect(() => { if (!open) return; const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h); }, [open, onClose]);
  if (!open) return null;
  return <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4 backdrop-blur-sm" onMouseDown={onClose}>
    <div role="dialog" aria-modal="true" aria-label={title} onMouseDown={(e) => e.stopPropagation()} className={clsx('card max-h-[90vh] w-full overflow-y-auto shadow-2xl', wide ? 'max-w-3xl' : 'max-w-lg')}>
      <div className="mb-2 flex items-start justify-between gap-4"><h3 className="text-xl">{title}</h3><button className="pill" onClick={onClose} aria-label={t('staff:ui.close')}>✕</button></div>{children}</div></div>;
}
export function ConfirmDialog({ open, onClose, onConfirm, title, message }: { open: boolean; onClose: () => void; onConfirm: () => void; title: string; message: string }) {
  const { t } = useTranslation();
  return <Modal open={open} onClose={onClose} title={title}><p className="text-mute">{message}</p><div className="mt-4 flex justify-end gap-2"><button className="btn" onClick={onClose}>{t('common:cancel')}</button><button className="btn btn-primary" onClick={() => { onConfirm(); onClose(); }}>{t('common:confirm')}</button></div></Modal>;
}
export function Tabs({ tabs, value, onChange }: { tabs: { key: string; label: string; count?: number }[]; value: string; onChange: (k: string) => void }) {
  return <div className="flex flex-wrap gap-2" role="tablist">{tabs.map((t) => <button key={t.key} role="tab" aria-selected={value === t.key} className={clsx('pill', value === t.key && 'pill-on')} onClick={() => onChange(t.key)}>{t.label}{t.count != null && <span className="ml-1.5 opacity-70">{t.count}</span>}</button>)}</div>;
}
export interface Col<T> { key: string; header: string; render: (r: T) => ReactNode; className?: string }
export function DataTable<T>({ columns, rows, onRowClick, pagination }: { columns: Col<T>[]; rows: T[]; onRowClick?: (r: T) => void; pagination?: { page: number; pageSize: number; total: number; onPage: (p: number) => void } }) {
  const { t } = useTranslation();
  return <div className="card !p-0 overflow-x-auto"><table className="w-full min-w-[640px]"><thead><tr>{columns.map((c) => <th key={c.key} className="th">{c.header}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i} className={clsx(onRowClick && 'cursor-pointer hover:bg-white/5')} onClick={() => onRowClick?.(r)} tabIndex={onRowClick ? 0 : undefined} onKeyDown={(e) => e.key === 'Enter' && onRowClick?.(r)}>{columns.map((c) => <td key={c.key} className={clsx('td', c.className)}>{c.render(r)}</td>)}</tr>)}</tbody></table>
    {pagination && <div className="flex items-center justify-between border-t border-line p-3 text-sm text-mute"><span>{t('staff:ui.total', { n: pagination.total })}</span><span className="flex gap-2"><button className="pill" disabled={pagination.page <= 1} onClick={() => pagination.onPage(pagination.page - 1)}>{t('staff:ui.prev')}</button><button className="pill" disabled={pagination.page * pagination.pageSize >= pagination.total} onClick={() => pagination.onPage(pagination.page + 1)}>{t('staff:ui.next')}</button></span></div>}</div>;
}
export function FilterBar({ filters, values, onChange }: { filters: { key: string; label: string; options: { value: string; label: string }[] }[]; values: Record<string, string>; onChange: (k: string, v: string) => void }) {
  const { t } = useTranslation();
  return <div className="flex flex-wrap gap-3">{filters.map((f) => <label key={f.key} className="text-sm text-mute"><span className="sr-only">{f.label}</span><select className="input !min-h-[40px] !w-auto" value={values[f.key] || ''} onChange={(e) => onChange(f.key, e.target.value)}><option value="">{t('staff:ui.allOf', { label: f.label })}</option>{f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>)}</div>;
}
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-3xl sm:text-4xl text-grad">{title}</h1>{subtitle && <p className="mt-1 text-mute">{subtitle}</p>}</div><div className="flex gap-2">{actions}</div></div>;
}
export function LanguageSwitch() {
  const { i18n } = useTranslation(); const { language, setLanguage } = useUiStore();
  const set = (l: Language) => { setLanguage(l); i18n.changeLanguage(l); };
  return <div className="flex gap-1.5" role="group" aria-label={i18n.t('common:language')}>{(['en', 'ta', 'hi'] as Language[]).map((l) => <button key={l} className={clsx('pill', language === l && 'pill-on')} onClick={() => set(l)}>{{ en: 'EN', ta: 'தமிழ்', hi: 'हिन्दी' }[l]}</button>)}</div>;
}
export function SpeakButton({ text, lang, audioUrl, label }: { text: string; lang: string; audioUrl?: string | null; label?: string }) {
  const { t } = useTranslation(); const toast = useUiStore((s) => s.toast); label = label ?? t('patient:readAloud');
  return <button className="btn" onClick={() => { if (!speak(text, lang, audioUrl)) toast(t('staff:ui.readAloudNA'), 'error'); }} disabled={!canSpeak() && !audioUrl} aria-label={label}>🔊 {label}</button>;
}
export const Logo = ({ small }: { small?: boolean }) => <div className="flex items-center gap-2.5 font-display font-bold"><span className="grid h-8 w-8 place-items-center rounded-[10px] bg-gradient-to-br from-brand via-sky-400 to-violet-400 text-[#04121f] shadow-[0_0_22px_#2ee6cf88]">+</span>{!small && <span className="text-xl text-grad">Screen2Care</span>}</div>;
export const Ecg = () => <svg className="ecg h-14 w-full" viewBox="0 0 600 60" aria-hidden><path d="M0 32H150l12-20 14 40 12-34 10 14H330l12-24 14 44 12-30 10 10H600" fill="none" stroke="#2ee6cf" strokeWidth="2.5" /></svg>;
export const Field = ({ label, children }: { label: string; children: ReactNode }) => <label className="block"><span className="label">{label}</span>{children}</label>;
