import { useQuery } from '@tanstack/react-query';
import { newIdempotencyKey } from '../../lib/screening';
import { get, post, patch } from '../client';
import { qk } from '../queryKeys';
import { useAct } from './util';
import { useAuthStore } from '../../store/authStore';
import type * as T from '../types';

export const useRegister = () => {
  const set = useAuthStore((s) => s.setSession);
  return useAct((v: T.RegisterInput) => post<{ access_token: string; user: T.UserMe }>('/auth/register', v).then((r) => { set(r.access_token, r.user); return r; }), { silent: true });
};
export const useCreateStaff = () => useAct((v: T.StaffCreateInput) => post<T.UserMe & { specialty: string | null }>('/users', v), { silent: true, invalidate: ['users'] });
export const useLogin = () => {
  const set = useAuthStore((s) => s.setSession);
  return useAct((v: { email: string; password: string }) => post<{ access_token: string; user: T.UserMe }>('/auth/login', v).then((r) => { set(r.access_token, r.user); return r; }), { silent: true });
};
export const useMe = () => useQuery({ queryKey: qk.me, queryFn: () => get<T.UserMe>('/auth/me'), staleTime: 60_000 });
export const useHealth = () => useQuery({ queryKey: qk.health, queryFn: () => get<{ status: string; demo_mode: boolean; sim_now: string | null }>('/health'), refetchInterval: 30_000 });
export const usePrograms = () => useQuery({ queryKey: qk.programs, queryFn: () => get<{ code: T.ProgramCode; name: string; is_active: boolean }[]>('/programs'), staleTime: Infinity });
export const useProgram = (code?: string) => useQuery({ queryKey: qk.program(code || ''), queryFn: () => get<T.ProgramInfo>(`/programs/${code}`), enabled: !!code, staleTime: Infinity });
export const useOrganizations = (params?: any) => useQuery({ queryKey: qk.orgs(params), queryFn: () => get<any[]>('/organizations', params), staleTime: 300_000 });
export const useUsers = (params?: any) => useQuery({ queryKey: qk.users(params), queryFn: () => get<{ id: string; full_name: string; role: T.Role; org_name: string; specialty: string | null }[]>('/users', params) });
export const useEnums = () => useQuery({ queryKey: qk.enums, queryFn: () => get<T.EnumsOut>('/enums'), staleTime: Infinity });

export const usePatients = (q = '', page = 1) => useQuery({ queryKey: qk.patients(q, page), queryFn: () => get<T.Page<T.PatientSummary>>('/patients', { q, page }) });
export const usePatient = (id?: string) => useQuery({ queryKey: qk.patient(id || ''), queryFn: () => get<T.PatientDetail>(`/patients/${id}`), enabled: !!id });
export const useCreatePatient = () => useAct((v: any) => post<T.PatientDetail>('/patients', v));
export const useUpdatePreferences = () => useAct((v: { id: string } & Partial<T.PatientDetail>) => { const { id, ...b } = v; return patch<T.PatientDetail>(`/patients/${id}/preferences`, b); });
export const usePatientJourney = (id?: string) => useQuery({ queryKey: qk.journey(id || ''), queryFn: () => get<{ patient: T.PatientSummary; cases: T.CaseSummary[]; merged_timeline: T.CaseEvent[]; gaps: { kind: string; case_id: string; description: string }[] }>(`/patients/${id}/journey`), enabled: !!id });

/** Live interpretation while typing; callers pass already-debounced values (see useDebounced). */
export const useScreeningPreview = (code?: string, values?: Record<string, any>) => {
  const key = JSON.stringify(values || {});
  return useQuery({ queryKey: qk.preview(code, key), enabled: !!code && Object.keys(values || {}).length > 0, placeholderData: (p) => p,
    queryFn: () => get<T.Preview>('/screenings/preview', { program_code: code, raw_values: key }) });
};
export const useCreateScreening = () => useAct((v: { patient_id: string; program_code: string; raw_values: any; notes?: string; idempotency_key?: string }) => {
  const { idempotency_key, ...body } = v;
  return post<{ screening: T.ScreeningOut; case: T.CaseSummary | null; message: string }>('/screenings', body, { 'Idempotency-Key': idempotency_key || newIdempotencyKey() });
}, { silent: true });
