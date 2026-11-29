import type { AllowedAction, CaseStatus, Role } from '../api/types';

export const STATUS_LABELS: Record<string, string> = {
  RESULT_RECORDED: 'Result recorded', PATIENT_NOTIFIED: 'Patient informed', PATIENT_ACKNOWLEDGED: 'Patient acknowledged',
  CONSULTATION_PENDING: 'Consultation pending', CONSULTED: 'Consulted', CONFIRMATORY_TEST_PENDING: 'Confirmatory test pending',
  CONFIRMATORY_TEST_DONE: 'Confirmatory test done', REFERRAL_PENDING: 'Referral awaiting acceptance', REFERRAL_ACCEPTED: 'Referral accepted',
  APPOINTMENT_BOOKED: 'Appointment booked', APPOINTMENT_MISSED: 'Appointment missed', RECOVERY_IN_PROGRESS: 'Recovery in progress',
  APPOINTMENT_ATTENDED: 'Appointment attended', TREATMENT_OR_SURVEILLANCE_STARTED: 'Care started',
  CLOSED_COMPLETED: 'Closed – completed', CLOSED_NOT_ACTIONABLE: 'Closed – not actionable', CLOSED_PATIENT_DECLINED: 'Closed – patient declined',
  CLOSED_UNREACHABLE: 'Closed – unreachable', CLOSED_TRANSFERRED: 'Closed – transferred', CLOSED_OTHER: 'Closed – other',
};
export const STATUS_ORDER = Object.keys(STATUS_LABELS) as CaseStatus[];
export const isClosed = (s: string) => s.startsWith('CLOSED_');

/** 7-phase stepper (spec §6 CaseProgressStepper) */
export const PHASES = ['Notified', 'Acknowledged', 'Consulted', 'Referred', 'Booked', 'Attended', 'Closed'];
export const phaseOf = (s: string): number => {
  if (isClosed(s)) return 6;
  if (['TREATMENT_OR_SURVEILLANCE_STARTED', 'APPOINTMENT_ATTENDED'].includes(s)) return 5;
  if (['APPOINTMENT_BOOKED', 'APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(s)) return 4;
  if (['REFERRAL_PENDING', 'REFERRAL_ACCEPTED'].includes(s)) return 3;
  if (['CONSULTED', 'CONFIRMATORY_TEST_PENDING', 'CONFIRMATORY_TEST_DONE'].includes(s)) return 2;
  if (['PATIENT_ACKNOWLEDGED', 'CONSULTATION_PENDING'].includes(s)) return 1;
  return s === 'PATIENT_NOTIFIED' ? 0 : -1;
};

export const ACTION_LABELS: Record<AllowedAction, string> = {
  ACKNOWLEDGE: 'Acknowledge', REQUEST_CONSULT: 'Request consult', COMPLETE_CONSULT: 'Complete consult', ORDER_TEST: 'Order test',
  RECORD_TEST_RESULT: 'Record test result', CREATE_REFERRAL: 'Create referral', ACCEPT_REFERRAL: 'Accept referral', REJECT_REFERRAL: 'Reject referral',
  BOOK_APPOINTMENT: 'Book appointment', MARK_ATTENDED: 'Mark attended', MARK_MISSED: 'Mark missed', REPORT_BARRIER: 'Report barrier',
  EXECUTE_INTERVENTION: 'Execute intervention', REASSIGN_OWNER: 'Reassign owner', PROPOSE_CLOSURE: 'Propose closure', CLOSE_CASE: 'Close case',
  ADD_NOTE: 'Add note', ESCALATE: 'Escalate',
};
export const ROLE_HOME: Record<Role, string> = { SCREENING_WORKER: '/worker', CLINICIAN: '/clinician', COORDINATOR: '/coordinator', ADMIN: '/admin', PATIENT: '/patient' };
export const ROLE_LABEL: Record<Role, string> = { SCREENING_WORKER: 'Screening worker', CLINICIAN: 'Clinician', COORDINATOR: 'Coordinator', ADMIN: 'Admin', PATIENT: 'Patient' };
export const PERSONAS = [
  { key: 'worker_selvi', name: 'Selvi', role: 'Screening worker · PHC Kolli Hills' },
  { key: 'dr_arun', name: 'Dr Arun', role: 'Clinician · PHC' },
  { key: 'coord_meena', name: 'Meena', role: 'Coordinator' },
  { key: 'admin_priya', name: 'Priya', role: 'Admin' },
  { key: 'ravi', name: 'Ravi', role: 'Patient · Tamil, SMS, no smartphone' },
  { key: 'lakshmi', name: 'Lakshmi', role: 'Patient · cervical screening' },
  { key: 'farid', name: 'Farid', role: 'Patient · urgent hypertension' },
];
export const BARRIERS = ['WORK_TIMING', 'DISTANCE', 'COST', 'FEAR_STIGMA', 'FAMILY_CARE_DUTY', 'FORGOT'] as const;
export const BARRIER_ICON: Record<string, string> = { WORK_TIMING: '⏰', DISTANCE: '📍', COST: '₹', FEAR_STIGMA: '😟', FAMILY_CARE_DUTY: '👨‍👩‍👧', FORGOT: '💭', TRANSPORT: '🚌', LANGUAGE: '🗣️', NOT_UNDERSTOOD: '❓', PROVIDER_UNAVAILABLE: '🏥', OTHER: '…' };
export const CLOSURE_TYPES = ['CLOSED_COMPLETED', 'CLOSED_PATIENT_DECLINED', 'CLOSED_UNREACHABLE', 'CLOSED_TRANSFERRED', 'CLOSED_OTHER'];
export const EVIDENCE = ['PATIENT_ATTENDED_SPECIALIST', 'TREATMENT_STARTED', 'SURVEILLANCE_SCHEDULED', 'NORMAL_CONFIRMATORY_RESULT', 'PATIENT_DECLINED_DOCUMENTED', 'UNREACHABLE_AFTER_ATTEMPTS', 'TRANSFERRED_OUT', 'CLINICIAN_OVERRIDE'];
export const human = (s: string) => s.replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());

/** Speciality a program's positive result is referred to (mirrors the backend pathway config). */
export const PROGRAM_SPECIALTY: Record<string, string> = { DIABETES: 'ENDOCRINOLOGY', HYPERTENSION: 'CARDIOLOGY', CERVICAL_CANCER: 'GYNAECOLOGY_ONCOLOGY', BREAST_CANCER: 'BREAST_SURGERY' };
