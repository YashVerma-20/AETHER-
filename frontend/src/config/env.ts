const raw = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

export const env = {
  apiBaseUrl: raw.replace(/\/+$/, ''),
  /** When true, endpoints the backend does not provide fall back to labelled demo data. */
  useDemoData: (import.meta.env.VITE_USE_DEMO_DATA ?? 'true').toLowerCase() === 'true',
} as const;
