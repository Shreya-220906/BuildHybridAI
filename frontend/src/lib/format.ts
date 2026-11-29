import i18n from '../i18n';
const TZ = 'Asia/Kolkata';
const loc = () => ({ en: 'en-IN', ta: 'ta-IN', hi: 'hi-IN' } as Record<string, string>)[i18n.language] ?? 'en-IN';
export const fmtDateTime = (iso?: string | null) => iso ? new Date(iso).toLocaleString(loc(), { timeZone: TZ, day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—';
export const fmtDate = (iso?: string | null) => iso ? new Date(iso).toLocaleDateString(loc(), { timeZone: TZ, weekday: 'short', day: '2-digit', month: 'short' }) : '—';
export const fmtTime = (iso?: string | null) => iso ? new Date(iso).toLocaleTimeString(loc(), { timeZone: TZ, hour: '2-digit', minute: '2-digit' }) : '—';
export const hoursUntil = (iso: string | null | undefined, now = Date.now()) => iso ? Math.round((new Date(iso).getTime() - now) / 36e5) : null;
export const pct = (n: number) => `${Math.round(n * 100)}%`;
export const rupees = (n: number) => (n === 0 ? ({ en: 'Free', ta: 'இலவசம்', hi: 'मुफ़्त' } as Record<string, string>)[i18n.language] ?? 'Free' : `₹${n}`);
