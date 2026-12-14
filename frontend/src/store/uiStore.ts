import { create } from 'zustand';

interface UiState {
  sidebarCollapsed: boolean;
  mobileNavOpen: boolean;
  toggleSidebar: () => void;
  setMobileNav: (open: boolean) => void;
}

const readCollapsed = (): boolean => {
  try {
    return window.localStorage.getItem('aether.sidebarCollapsed') === '1';
  } catch {
    return false;
  }
};

export const useUiStore = create<UiState>((set) => ({
  sidebarCollapsed: readCollapsed(),
  mobileNavOpen: false,
  toggleSidebar: () =>
    set((s) => {
      const next = !s.sidebarCollapsed;
      try {
        window.localStorage.setItem('aether.sidebarCollapsed', next ? '1' : '0');
      } catch {
        /* storage unavailable */
      }
      return { sidebarCollapsed: next };
    }),
  setMobileNav: (open) => set({ mobileNavOpen: open }),
}));
