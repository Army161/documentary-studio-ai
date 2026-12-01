import { create } from 'zustand';

export type NavId =
  | 'overview'
  | 'projects'
  | 'discover'
  | 'library'
  | 'rights'
  | 'restoration'
  | 'audio'
  | 'transcription'
  | 'scenes'
  | 'research'
  | 'scripts'
  | 'narration'
  | 'timeline'
  | 'graphics'
  | 'branding'
  | 'automation'
  | 'queue'
  | 'exports'
  | 'models'
  | 'health'
  | 'settings';

export interface ToastMessage {
  id: string;
  kind: 'success' | 'error' | 'info' | 'warning';
  text: string;
}

interface AppState {
  activeNav: NavId;
  activeProjectId: string | null;
  toasts: ToastMessage[];
  setActiveNav: (nav: NavId) => void;
  setActiveProjectId: (id: string | null) => void;
  pushToast: (kind: ToastMessage['kind'], text: string) => void;
  dismissToast: (id: string) => void;
}

export const useAppStore = create<AppState>((set) => ({
  activeNav: 'overview',
  activeProjectId: null,
  toasts: [],
  setActiveNav: (activeNav) => set({ activeNav }),
  setActiveProjectId: (activeProjectId) => set({ activeProjectId }),
  pushToast: (kind, text) => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    set((s) => ({ toasts: [...s.toasts.slice(-4), { id, kind, text }] }));
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }));
    }, 5000);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
