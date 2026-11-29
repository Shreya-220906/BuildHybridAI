import { useQuery } from '@tanstack/react-query';
import { get, post } from '../client';
import { qk } from '../queryKeys';
import { useAct } from './util';
import type * as T from '../types';

export const useCases = (f: Record<string, any> = {}) => useQuery({ queryKey: qk.cases(f), queryFn: () => get<T.Page<T.CaseSummary>>('/cases', { page_size: 100, ...f }) });
export const useMyCases = (f: Record<string, any> = {}) => useQuery({ queryKey: qk.myCases(f), queryFn: () => get<T.Page<T.CaseSummary>>('/cases/mine', { page_size: 100, ...f }) });
export const useMyPatientCases = () => useQuery({ queryKey: qk.myPatientCases, queryFn: () => get<T.CaseSummary[]>('/cases/my-patient-cases'), refetchInterval: 15_000 });
export const useCase = (id?: string) => useQuery({ queryKey: qk.case(id || ''), queryFn: () => get<T.CaseDetail>(`/cases/${id}`), enabled: !!id, refetchInterval: 15_000 });
export const useAssignCase = () => useAct((v: { id: string; owner_user_id: string; reason?: string }) => post<T.CaseDetail>(`/cases/${v.id}/assign`, v));
export const useAddNote = () => useAct((v: { id: string; body: string; visible_to_patient?: boolean }) => post<T.CaseDetail>(`/cases/${v.id}/notes`, v));
export const useEscalate = () => useAct((v: { id: string; reason: string }) => post<T.CaseDetail>(`/cases/${v.id}/escalate`, v));
export const useClosureCheck = (id?: string) => useQuery({ queryKey: qk.closure(id || ''), queryFn: () => get<T.ClosureCheck>(`/cases/${id}/closure-check`), enabled: !!id });
export const useProposeClosure = () => useAct((v: { id: string; closure_type: string; evidence: string[]; note: string }) => post<T.CaseDetail>(`/cases/${v.id}/propose-closure`, v));
// 409 CLOSURE_BLOCKED is handled by the caller (details.missing_evidence) → silent
export const useCloseCase = () => useAct((v: { id: string; closure_type: string; evidence: string[]; note: string }) => post<T.CaseDetail>(`/cases/${v.id}/close`, v), { silent: true });
