import { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import clsx from 'clsx';
import { useTranslation } from 'react-i18next';
import { useAuthStore } from '../store/authStore';
import { useUiStore } from '../store/uiStore';
import { useAlerts, useAckAlert, useResolveAlert, useMyPatientCases } from '../api/hooks';
import { DemoPanel, LanguageSwitch, Logo } from '../components/common';
import { AlertList } from '../components/cases/panels';
import { roleText } from '../lib/dyn';
import type { Role } from '../api/types';

const NAV: Record<string, [string, string][]> = {
  SCREENING_WORKER: [['/worker', 'workerHome'], ['/worker/patients/new', 'register'], ['/worker/cases', 'caseStatus']],
  CLINICIAN: [['/clinician', 'worklist'], ['/clinician/consults', 'consults'], ['/clinician/referrals', 'referrals']],
  COORDINATOR: [['/coordinator', 'queue'], ['/coordinator/recovery', 'recovery']],
  ADMIN: [['/admin', 'dashboard'], ['/admin/bottlenecks', 'bottlenecks'], ['/admin/fairness', 'fairness'], ['/admin/evaluation', 'evaluation'], ['/admin/cases', 'allCases'], ['/admin/accounts', 'accounts']],
};
export const casePath = (role: Role, id: string) => `/${{ CLINICIAN: 'clinician', COORDINATOR: 'coordinator', ADMIN: 'admin', SCREENING_WORKER: 'worker', PATIENT: 'patient' }[role]}/cases/${id}`;

function AlertBell() {
  const { t } = useTranslation(); const [open, setOpen] = useState(false); const q = useAlerts({ mine: true }); const ack = useAckAlert(); const res = useResolveAlert(); const nav = useNavigate(); const user = useAuthStore((s) => s.user)!;
  const items = q.data?.items ?? [];
  return <div className="relative"><button className="pill relative" onClick={() => setOpen(!open)} aria-label={t('staff:layout.alertsAria', { n: q.data?.total ?? 0 })}>🔔{!!items.length && <span className="absolute -right-1.5 -top-1.5 rounded-full bg-urgent px-1.5 text-[11px] font-bold text-[#2a0710]">{q.data?.total}</span>}</button>
    {open && <div className="card absolute right-0 top-11 z-50 max-h-[70vh] w-[min(380px,92vw)] overflow-y-auto shadow-2xl"><h3 className="mb-2 text-base">{t('staff:layout.alerts')}</h3><AlertList alerts={items} onAck={(id) => ack.mutate({ id })} onResolve={(id) => res.mutate({ id })} />
      {items.filter((a) => a.case_id).slice(0, 3).map((a) => <button key={a.id} className="pill mt-2 mr-2" onClick={() => { setOpen(false); nav(casePath(user.role, a.case_id!)); }}>{t('staff:layout.openCase', { n: a.case_number })}</button>)}</div>}</div>;
}
export function StaffLayout() {
  const { user, logout } = useAuthStore(); const nav = useNavigate(); const { t } = useTranslation(); const [q, setQ] = useState('');
  if (!user) return null; const links = NAV[user.role] ?? [];
  return <div className="grid min-h-screen md:grid-cols-[220px_1fr]">
    <aside className="hidden border-r border-line bg-[#070e22cc] backdrop-blur-xl p-4 md:flex md:flex-col md:gap-1 md:sticky md:top-0 md:h-screen"><div className="mb-5 px-1"><Logo /></div>
      {links.map(([to, label]) => <NavLink key={to} to={to} end className={({ isActive }) => clsx('nav-link', isActive && 'nav-link-on')}>{t(`staff:nav.${label}`)}</NavLink>)}
      <div className="flex-1" /><div className="px-1 text-xs text-mute">{t('staff:layout.protoNote')}</div></aside>
    <div className="min-w-0">
      <header className="sticky top-0 z-30 flex flex-wrap items-center gap-3 bg-gradient-to-b from-bg/95 via-bg/80 to-transparent backdrop-blur-md px-4 py-3 md:px-7" style={{ paddingTop: 'calc(12px + env(safe-area-inset-top, 0px))' }}>
        <div className="md:hidden"><Logo small /></div>
        <form className="flex-1 min-w-[140px] max-w-md" onSubmit={(e) => { e.preventDefault(); nav(`${links[0][0]}?q=${encodeURIComponent(q)}`); }}><input className="input !min-h-[40px]" placeholder={t('staff:layout.searchPh')} aria-label={t('common:search')} value={q} onChange={(e) => setQ(e.target.value)} /></form>
        <div className="ml-auto flex items-center gap-3"><LanguageSwitch /><AlertBell />
          <div className="text-right text-xs leading-tight"><div className="font-semibold text-sm">{user.full_name}</div><div className="text-mute">{roleText(user.role)}{user.org_name ? ` · ${user.org_name}` : ''}</div></div>
          <button className="pill" onClick={() => { logout(); nav('/login'); }}>{t('signOut')}</button></div>
        <nav className="flex w-full gap-2 overflow-x-auto md:hidden">{links.map(([to, label]) => <NavLink key={to} to={to} end className={({ isActive }) => clsx('pill whitespace-nowrap', isActive && 'pill-on')}>{t(`staff:nav.${label}`)}</NavLink>)}</nav></header>
      <main className="px-4 pb-24 md:px-7"><Outlet /><p className="mt-10 text-center text-xs text-mute">{t('common:prototype')}</p></main></div>
    <DemoPanel /></div>;
}
export function PatientLayout() {
  const { user, logout } = useAuthStore(); const { t, i18n } = useTranslation(); const nav = useNavigate(); const cases = useMyPatientCases(); const lang = useUiStore((s) => s.language); const setLang = useUiStore((s) => s.setLanguage);
  useEffect(() => { if (!localStorage.getItem('s2c-lang') && user?.language) { setLang(user.language); i18n.changeLanguage(user.language); } /* eslint-disable-next-line */ }, []);
  useEffect(() => { i18n.changeLanguage(lang); }, [lang, i18n]);
  const active = (cases.data ?? []).find((c) => !c.status.startsWith('CLOSED_')) ?? cases.data?.[0];
  const items: [string, string, string][] = [['/patient', '🏠', t('patient:home')], [active ? `/patient/help/${active.id}` : '/patient', '🤝', t('patient:help')], ['/patient/journey', '🧭', t('patient:journey')], ['/patient/settings', '⚙️', t('patient:settings')]];
  return <div className="patient-ui mx-auto min-h-screen max-w-[480px] px-4 pb-28 pt-4">
    <header className="mb-4 flex items-center justify-between"><Logo /><button className="pill" onClick={() => { logout(); nav('/login'); }}>{t('signOut')}</button></header>
    <Outlet /><p className="mt-8 text-center text-xs text-mute">{t('prototype')}</p>
    <nav className="fixed bottom-0 left-1/2 z-30 flex w-full max-w-[480px] -translate-x-1/2 border-t border-line bg-[#0a1230e6] px-2 backdrop-blur-xl" style={{ paddingBottom: 'env(safe-area-inset-bottom, 0px)' }}>
      {items.map(([to, icon, label]) => <NavLink key={label} to={to} end={to === '/patient'} className={({ isActive }) => clsx('flex min-h-[56px] flex-1 flex-col items-center justify-center text-xs', isActive ? 'text-brand' : 'text-mute')}><span className="text-xl">{icon}</span>{label}</NavLink>)}</nav>
    <DemoPanel /></div>;
}
export function AuthLayout() { return <div className="min-h-screen"><Outlet /></div>; }
