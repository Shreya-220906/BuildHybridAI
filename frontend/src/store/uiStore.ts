import { create } from 'zustand';
import type { Language } from '../api/types';
export interface ToastMsg { id: number; text: string; kind: 'ok' | 'error' | 'info' }
interface UiState { language: Language; setLanguage: (l: Language) => void; demoPanelOpen: boolean; toggleDemoPanel: () => void; toasts: ToastMsg[]; toast: (text: string, kind?: ToastMsg['kind']) => void; dismiss: (id: number) => void }
let n = 0;
export const useUiStore = create<UiState>((set, get) => ({
  language: (localStorage.getItem('s2c-lang') as Language) || 'en',
  setLanguage: (language) => { localStorage.setItem('s2c-lang', language); set({ language }); },
  demoPanelOpen: false, toggleDemoPanel: () => set((s) => ({ demoPanelOpen: !s.demoPanelOpen })),
  toasts: [],
  toast: (text, kind = 'ok') => { const id = ++n; set((s) => ({ toasts: [...s.toasts, { id, text, kind }] })); setTimeout(() => get().dismiss(id), 4500); },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
