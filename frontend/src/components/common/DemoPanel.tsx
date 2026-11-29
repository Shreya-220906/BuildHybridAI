import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useHealth, useSimAdvance, useSimReset, useSimPersonaLogin, useSimState } from '../../api/hooks';
import { PERSONAS, ROLE_HOME } from '../../lib/constants';
import { useUiStore } from '../../store/uiStore';
import { fmtDateTime } from '../../lib/format';
import { useTranslation } from 'react-i18next';

/** Floating demo controls: persona switcher, time travel, reset. Visible only when /health.demo_mode. */
export default function DemoPanel() {
  const { t } = useTranslation(); const health = useHealth(); const sim = useSimState(); const adv = useSimAdvance(); const reset = useSimReset(); const login = useSimPersonaLogin();
  const [open, setOpen] = useState(false); const toast = useUiStore((s) => s.toast); const qc = useQueryClient(); const nav = useNavigate();
  if (!health.data?.demo_mode) return null;
  const go = (h: number) => adv.mutate({ hours: h }, { onSuccess: (r) => toast(t('staff:toast.clock', { h, a: r.alerts_created, c: r.cases_touched })) });
  return (
    <div className="fixed right-4 z-40 flex flex-col items-end gap-2" style={{ bottom: 'calc(16px + env(safe-area-inset-bottom, 0px))' }}>
      {open && <div className="card w-72 space-y-3 shadow-2xl">
        <div className="text-xs text-mute">{t('staff:demo.simTime')}<br /><b className="text-ink text-sm">{fmtDateTime(sim.data?.sim_now)}</b></div>
        <div className="flex flex-wrap gap-2">{[[1, '+1h'], [24, '+24h'], [72, '+3d']].map(([h, l]) => <button key={l} className="pill" disabled={adv.isPending} onClick={() => go(h as number)}>{l}</button>)}
          <button className="pill btn-danger" onClick={() => reset.mutate(undefined, { onSuccess: () => { qc.clear(); toast(t('staff:toast.demoReset')); } })}>{t('staff:demo.reset')}</button></div>
        <div><div className="text-xs text-mute mb-1">{t('staff:demo.switch')}</div><div className="flex flex-wrap gap-1.5">{PERSONAS.map((p) => <button key={p.key} className="pill" title={t(`staff:persona.${p.key}.role`)} onClick={() => login.mutate({ persona: p.key }, { onSuccess: (r) => { qc.clear(); nav(ROLE_HOME[r.user.role]); setOpen(false); } })}>{t(`staff:persona.${p.key}.name`)}</button>)}</div></div>
        <button className="btn w-full" onClick={() => { nav('/demo'); setOpen(false); }}>{t('staff:demo.openPage')}</button>
      </div>}
      <button className="btn btn-primary shadow-xl" onClick={() => setOpen(!open)} aria-expanded={open}>🧪 {t('staff:demo.btn')}</button>
    </div>
  );
}
