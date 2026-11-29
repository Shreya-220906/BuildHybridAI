import { useQuery } from '@tanstack/react-query';
import { get, post } from '../client';
import { qk } from '../queryKeys';
import { useAct } from './util';
import type * as T from '../types';

export const useSendNotification = () => useAct((v: { id: string; purpose: string; channel?: string; language?: string; custom_text?: string }) => post<T.NotificationOut>(`/cases/${v.id}/notifications/send`, v));
export const useAcknowledge = () => useAct((v: { notificationId: string; understood: boolean; comprehension_answer?: string }) => post<T.CaseDetail>(`/notifications/${v.notificationId}/acknowledge`, v));
export const useExplain = (caseId?: string, lang = 'en') => useQuery({ queryKey: qk.explain(caseId || '', lang), queryFn: () => get<T.Explain>(`/cases/${caseId}/explain`, { language: lang }), enabled: !!caseId, staleTime: 60_000 });
export const useOutbox = (patientId?: string) => useQuery({ queryKey: qk.outbox(patientId), queryFn: () => get<T.NotificationOut[]>('/sim/outbox', { patient_id: patientId }), refetchInterval: 5000 });

export const useRequestConsult = () => useAct((v: { id: string; consult_type: string; mode: string; reason: string; to_clinician_id?: string; preferred_time?: string; question_for_specialist?: string }) => post<T.ConsultationOut>(`/cases/${v.id}/consultations`, v));
export const useConsultation = (id?: string) => useQuery({ queryKey: qk.consult(id || ''), queryFn: () => get<T.ConsultationOut>(`/consultations/${id}`), enabled: !!id, refetchInterval: 10_000 });
export const usePostMessage = () => useAct((v: { id: string; body: string }) => post<T.ConsultationOut>(`/consultations/${v.id}/messages`, v));
export const useScheduleConsult = () => useAct((v: { id: string; scheduled_at: string; mode: string; meeting_link?: string }) => post<T.ConsultationOut>(`/consultations/${v.id}/schedule`, v));
export const useCompleteConsult = () => useAct((v: { id: string; summary: string; advice: string; outcome: string }) => post<T.CaseDetail>(`/consultations/${v.id}/complete`, v));
export const useConsultInbox = (status?: string) => useQuery({ queryKey: qk.consultInbox(status), queryFn: () => get<T.ConsultationOut[]>('/consultations/inbox', { status }) });

export const useOrderTest = () => useAct((v: { id: string; test_name: string; due_by?: string; org_id?: string }) => post<T.CaseDetail>(`/cases/${v.id}/tests`, v));
export const useRecordTestResult = () => useAct((v: { id: string; result_values: any; result_interpretation: string; performed_at?: string }) => post<T.CaseDetail>(`/tests/${v.id}/result`, v));

export const useProviderOptions = (caseId?: string, params?: any, enabled = true) => useQuery({ queryKey: qk.providers(caseId || '', params), queryFn: () => get<T.ProviderOption[]>(`/cases/${caseId}/provider-options`, params), enabled: !!caseId && enabled });
export const useCreateReferral = () => useAct((v: { id: string; to_org_id: string; specialty_required: string; urgency: string; reason: string; clinical_summary: string; matched_by_ai: boolean; to_clinician_id?: string }) => post<T.CaseDetail>(`/cases/${v.id}/referrals`, v));
export const useReferralInbox = (status = 'PENDING') => useQuery({ queryKey: qk.referralInbox(status), queryFn: () => get<T.ReferralOut[]>('/referrals/inbox', { status }) });
export const useAcceptReferral = () => useAct((v: { id: string; note?: string; clinician_id?: string }) => post<T.CaseDetail>(`/referrals/${v.id}/accept`, v));
export const useRejectReferral = () => useAct((v: { id: string; reason_code: string; reason_text: string }) => post<T.CaseDetail>(`/referrals/${v.id}/reject`, v));
export const useRematch = () => useAct((v: { id: string; exclude_org_ids?: string[] }) => post<T.ProviderOption[]>(`/referrals/${v.id}/rematch`, v));

export const useSlots = (caseId?: string, params?: any, enabled = true) => useQuery({ queryKey: qk.slots(caseId || '', params), queryFn: () => get<T.SlotOut[]>(`/cases/${caseId}/slots`, params), enabled: !!caseId && enabled });
export const useBookAppointment = () => useAct((v: { id: string; slot_id: string; appointment_type: string; referral_id?: string }) => post<T.CaseDetail>(`/cases/${v.id}/appointments`, v), { silent: true });
export const useReschedule = () => useAct((v: { id: string; new_slot_id: string }) => post<T.CaseDetail>(`/appointments/${v.id}/reschedule`, v));
export const useMarkAttended = () => useAct((v: { id: string; note?: string; treatment_started?: boolean }) => post<T.CaseDetail>(`/appointments/${v.id}/attended`, v));
export const useMarkMissed = () => useAct((v: { id: string; note?: string }) => post<T.CaseDetail>(`/appointments/${v.id}/missed`, v));
export const useCancelAppointment = () => useAct((v: { id: string; reason: string }) => post<T.CaseDetail>(`/appointments/${v.id}/cancel`, v));

export const useReportBarrier = () => useAct((v: { id: string; category: string; free_text?: string; severity?: number; appointment_id?: string }) => post<{ barrier: T.BarrierOut; recommendation: T.InterventionRecommendation; case: T.CaseDetail }>(`/cases/${v.id}/barriers`, v));
export const useInferBarrier = () => useAct((v: { id: string; free_text: string; language: string }) => post<{ category: string; confidence: number; matched_keywords: string[] }>(`/cases/${v.id}/barriers/infer`, v), { silent: true });
export const useCreateIntervention = () => useAct((v: { id: string; type: string; channel: string; accepted_recommendation: boolean; barrier_report_id?: string; note?: string }) => post<T.CaseDetail>(`/cases/${v.id}/interventions`, v));
export const useExecuteIntervention = () => useAct((v: { id: string; note?: string }) => post<T.InterventionOut>(`/interventions/${v.id}/execute`, v));
export const useInterventionOutcome = () => useAct((v: { id: string; success: boolean; note?: string }) => post<T.InterventionOut>(`/interventions/${v.id}/outcome`, v));
