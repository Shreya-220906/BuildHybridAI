import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { enumLabel, langName } from '../../lib/dyn';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useOutbox, useSimAdvance, useSimPersonaLogin, useSimReset, useSimState, usePatients } from '../../api/hooks';
import { PageHeader } from '../../components/common';
import { PERSONAS, ROLE_HOME } from '../../lib/constants';
import { fmtDateTime } from '../../lib/format';
import { useUiStore } from '../../store/uiStore';
import { useState } from 'react';

const SCRIPT = [1, 2, 3, 4, 5, 6, 7, 8];
export default function DemoControlPage() {
  const { t } = useTranslation(); const sim = useSimState(); const adv = useSimAdvance(); const reset = useSimReset(); const login = useSimPersonaLogin(); const qc = useQueryClient(); const nav = useNavigate(); const toast = useUiStore((s) => s.toast);
  const [pid, setPid] = useState(''); const pts = usePatients(''); const outbox = useOutbox(pid || undefined);
  return <div className="mx-auto max-w-5xl px-4 py-6"><PageHeader title={t('staff:demo.title')} subtitle={`${t('staff:demo.simTime')}: ${fmtDateTime(sim.data?.sim_now)}`} actions={<Link className="btn" to="/">{t('staff:demo.home')}</Link>} />
    <div className="grid gap-4 md:grid-cols-2"><div className="card"><h3>{t('staff:demo.personas')}</h3><div className="flex flex-wrap gap-2">{PERSONAS.map((p) => <button key={p.key} className="btn" onClick={() => login.mutate({ persona: p.key }, { onSuccess: (r) => { qc.clear(); nav(ROLE_HOME[r.user.role]); } })}>{t(`staff:persona.${p.key}.name`)}<span className="text-xs text-mute">{t(`staff:persona.${p.key}.role`).split('·')[0]}</span></button>)}</div></div>
      <div className="card"><h3>{t('staff:demo.timeReset')}</h3><div className="flex flex-wrap gap-2">{[1, 24, 72].map((h) => <button key={h} className="btn" onClick={() => adv.mutate({ hours: h }, { onSuccess: (r) => toast(t('staff:toast.plusAlerts', { h, a: r.alerts_created })) })}>+{h >= 24 ? `${h / 24}d` : `${h}h`}</button>)}<button className="btn btn-danger" onClick={() => reset.mutate(undefined, { onSuccess: () => { qc.clear(); toast(t('staff:toast.reset')); } })}>{t('staff:demo.resetData')}</button></div></div></div>
    <div className="card mt-4"><h3>{t('staff:demo.scenarios')}</h3><ol className="list-decimal space-y-1 pl-5 text-sm text-mute">{SCRIPT.map((n) => <li key={n}>{t(`staff:demo.s${n}`)}</li>)}</ol></div>
    <div className="card mt-4"><div className="flex items-center justify-between"><h3>{t('staff:demo.outbox')}</h3><select className="input !w-auto" value={pid} onChange={(e) => setPid(e.target.value)}><option value="">{t('staff:demo.allPatients')}</option>{pts.data?.items.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}</select></div>
      <div className="mt-3 max-h-96 space-y-2 overflow-y-auto">{(outbox.data ?? []).map((n) => <div key={n.id} className="max-w-md rounded-2xl rounded-bl-sm bg-s2 px-3 py-2"><div className="text-xs text-mute">{enumLabel(n.channel)} · {langName(n.language)} · {fmtDateTime(n.sent_at)}</div><p>{n.rendered_text}</p></div>)}{!outbox.data?.length && <p className="text-mute">{t('staff:demo.noMsgs')}</p>}</div></div></div>;
}
