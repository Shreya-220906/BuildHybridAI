import axios from 'axios';
import { useAuthStore } from '../store/authStore';

export class ApiError extends Error {
  code: string; details: any; status?: number;
  constructor(code: string, message: string, details: any = {}, status?: number) { super(message); this.code = code; this.details = details; this.status = status; }
}
const BASE = (import.meta.env.VITE_API_BASE_URL || '') + '/api/v1';
export const api = axios.create({ baseURL: BASE });
// Backend requires an ADMIN token for /sim/reset and /sim/advance (destructive demo endpoints). Fetch one via persona-login and cache it.
let adminTok: string | null = null;
const isAdminSim = (u?: string) => /^\/sim\/(reset|advance)/.test(u || '');
async function adminToken() {
  if (!adminTok) adminTok = (await axios.post(BASE + '/sim/persona-login', { persona: 'admin_priya' })).data.access_token as string;
  return adminTok;
}
api.interceptors.request.use(async (cfg) => {
  if (isAdminSim(cfg.url)) { cfg.headers.Authorization = `Bearer ${await adminToken()}`; return cfg; }
  const t = useAuthStore.getState().token;
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});
api.interceptors.response.use((r) => r, (err) => {
  const s = err.response?.status; const e = err.response?.data?.error;
  if (isAdminSim(err.config?.url) && (s === 401 || s === 403)) adminTok = null;   // stale admin token: refetch next time, don't log the user out
  else if (s === 401 && !err.config?.url?.includes('/auth/login')) {
    useAuthStore.getState().logout();
    if (!location.pathname.startsWith('/login')) location.href = '/login';
  }
  return Promise.reject(new ApiError(e?.code || 'NETWORK_ERROR', e?.message || err.message, e?.details || {}, s));
});
export const get = <T>(url: string, params?: any) => api.get<T>(url, { params }).then((r) => r.data);
export const post = <T>(url: string, body?: any, headers?: Record<string, string>) => api.post<T>(url, body ?? {}, { headers }).then((r) => r.data);
export const patch = <T>(url: string, body?: any) => api.patch<T>(url, body ?? {}).then((r) => r.data);
