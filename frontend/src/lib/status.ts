import type { ActionabilityLevel } from '../api/types';
import { isClosed } from './constants';
import { levelText } from './dyn';
export const statusTone = (s: string) => isClosed(s) ? 'ok' : ['APPOINTMENT_MISSED', 'RECOVERY_IN_PROGRESS'].includes(s) ? 'warn' : ['REFERRAL_PENDING', 'CONSULTATION_PENDING', 'CONFIRMATORY_TEST_PENDING'].includes(s) ? 'info' : 'brand';
export const levelLabel = (l: ActionabilityLevel) => levelText(l);
export const levelOrder: Record<ActionabilityLevel, number> = { URGENT: 0, PRIORITY: 1, ROUTINE_FOLLOWUP: 2, NORMAL: 3 };
