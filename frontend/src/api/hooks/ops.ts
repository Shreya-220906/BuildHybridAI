import { useQuery } from '@tanstack/react-query';
import { get, post } from '../client';
import { qk } from '../queryKeys';
import { useAct } from './util';
import { useAuthStore } from '../../store/authStore';
import type * as T from '../types';

export const useAlerts = (f: Record<string, any> = {}) => useQuery({ queryKey: qk.alerts(f), queryFn: () => get<T.Page<T.AlertOut>>('/alerts', { status: 'OPEN', page_size: 50, ...f }), refetchInterval: 15_000 });
export const useAckAlert = () => useAct((v: { id: string }) => post<T.AlertOut>(`/alerts/${v.id}/acknowledge`));
export const useResolveAlert = () => useAct((v: { id: string; note?: string }) => post<T.AlertOut>(`/alerts/${v.id}/resolve`, v));

const an = <R = any>(name: string) => (p?: Record<string, any>) => useQuery({ queryKey: qk.analytics(name, p), queryFn: () => get<R>(`/analytics/${name}`, p) });
export const useAnalyticsSummary = an('summary');
export const useAnalyticsFunnel = an<{ stages: { status_group: string; label: string; count: number; drop_pct: number }[] }>('funnel');
export const useAnalyticsDelays = an<{ by_step: { step: string; median_hours: number; p90_hours: number; sla_hours: number; breach_pct: number }[] }>('delays');
export const useAnalyticsDropoff = an<{ barriers: { category: string; count: number; pct: number; resolved_pct: number }[] }>('dropoff-reasons');
export const useAnalyticsBottlenecks = an('bottlenecks');
export const useAnalyticsInterventions = an('interventions');
export const useAnalyticsFairness = an('fairness');
export const useAnalyticsEvaluation = an('evaluation');

export const useSimState = () => useQuery({ queryKey: qk.sim, queryFn: () => get<{ sim_now: string; demo_mode: boolean }>('/sim/state'), refetchInterval: 10_000 });
export const useSimAdvance = () => useAct((v: { hours: number }) => post<{ sim_now: string; alerts_created: number; cases_touched: number }>('/sim/advance', v));
export const useSimReset = () => useAct((v: void) => post('/sim/reset'));
export const useSimPersonaLogin = () => {
  const set = useAuthStore((s) => s.setSession);
  return useAct((v: { persona: string }) => post<{ access_token: string; user: T.UserMe }>('/sim/persona-login', v).then((r) => { set(r.access_token, r.user); return r; }), { silent: true });
};
export const useSimPatientReply = () => useAct((v: { case_id: string; text: string; language: string }) => post('/sim/patient-reply', v));
