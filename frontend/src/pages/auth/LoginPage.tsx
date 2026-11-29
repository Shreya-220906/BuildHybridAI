import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useLogin, useSimPersonaLogin } from '../../api/hooks';
import { Ecg, LanguageSwitch, Logo } from '../../components/common';
import { PERSONAS, ROLE_HOME } from '../../lib/constants';

const PERSONA_ICON: Record<string, string> = { worker_selvi: '🩺', dr_arun: '👨‍⚕️', coord_meena: '🧭', admin_priya: '📊', ravi: '🧑‍🌾', lakshmi: '👩', farid: '🧓' };

export default function LoginPage() {
  const { t } = useTranslation(); const nav = useNavigate(); const login = useLogin(); const persona = useSimPersonaLogin(); const [email, setEmail] = useState(''); const [password, setPassword] = useState(''); const [err, setErr] = useState('');
  const done = (r: any) => nav(ROLE_HOME[r.user.role as keyof typeof ROLE_HOME], { replace: true });
  return <div className="relative mx-auto grid max-w-6xl gap-10 px-5 py-8 lg:grid-cols-[1.1fr_1fr] lg:items-center lg:py-[8vh]">
    <div className="lg:col-span-2 flex items-center justify-between"><Logo /><LanguageSwitch /></div>
    <section>
      <div className="hero-glow rounded-3xl border border-line/80 p-6 sm:p-8">
        <Ecg />
        <h1 className="mt-4 text-4xl leading-[1.08] sm:text-5xl text-grad">{t('staff:login.title')}</h1>
        <p className="mt-4 text-lg text-mute">{t('staff:login.sub')}</p>
        <div className="mt-6 flex flex-wrap gap-2">{['pill1', 'pill2', 'pill3'].map((k, i) => <span key={k} className={`chip ${['text-brand border-brand/40 bg-brand/10', 'text-violet-300 border-violet-400/40 bg-violet-400/10', 'text-amber-300 border-amber-300/40 bg-amber-300/10'][i]}`}>{t(`staff:login.${k}`)}</span>)}</div>
      </div>
    </section>
    <section>
      <form className="card-glow" onSubmit={(e) => { e.preventDefault(); setErr(''); login.mutate({ email, password }, { onSuccess: done, onError: (x) => setErr(x.message) }); }}>
        <h3 className="text-xl">{t('staff:login.signIn')}</h3><label className="label" htmlFor="em">{t('staff:login.email')}</label><input id="em" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required />
        <label className="label" htmlFor="pw">{t('staff:login.password')}</label><input id="pw" className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
        {err && <p className="mt-2 text-sm text-urgent" role="alert">{err}</p>}<button className="btn btn-primary mt-5 w-full" disabled={login.isPending}>{t('staff:login.signIn')}</button>
        <p className="mt-4 text-center text-sm text-mute">{t('staff:login.noAccount')} <Link className="text-brand underline" to="/register">{t('staff:login.createAccount')}</Link></p></form>
      <div className="card mt-4"><h3 className="text-lg">{t('staff:login.demoTitle')}</h3><p className="mb-3 text-sm text-mute">{t('staff:login.demoHint')}</p>
        <div className="grid gap-2 sm:grid-cols-2">{PERSONAS.map((p) => <button key={p.key} className="btn persona-btn !justify-start gap-3 text-left" onClick={() => persona.mutate({ persona: p.key }, { onSuccess: done, onError: (x) => setErr(x.message) })}><span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand/15 text-lg">{PERSONA_ICON[p.key]}</span><span><b className="block leading-tight">{t(`staff:persona.${p.key}.name`)}</b><span className="text-xs text-mute">{t(`staff:persona.${p.key}.role`).split('·')[0]}</span></span></button>)}</div></div>
    </section>
    <p className="lg:col-span-2 text-center text-xs text-mute">{t('staff:login.foot')}</p></div>;
}
