import type { Config } from 'tailwindcss';

/**
 * AETHER design tokens. The three approved identity colours are
 * bone, slateblue and brass. Do not add accent colours here.
 */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bone: { DEFAULT: '#E8E4DA', dim: '#BFBBB1' },
        slateblue: { DEFAULT: '#8FA3B8', dim: '#6B7D90' },
        brass: { DEFAULT: '#C9A86A', dim: '#9C8352' },
        ink: {
          950: '#07090D',
          900: '#0B0E13',
          850: '#10131A',
          800: '#151A22',
          700: '#1E242E',
          600: '#2C3440',
          500: '#4A5260',
          400: '#8D939E',
        },
        status: { ok: '#8DB596', warn: '#D08C5B', fail: '#C97070' },
      },
      fontFamily: {
        serif: ['Newsreader', 'Georgia', 'serif'],
        sans: ['"IBM Plex Sans"', 'system-ui', '-apple-system', '"Segoe UI"', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
        display: ['2.5rem', { lineHeight: '1.05', letterSpacing: '-0.01em' }],
      },
      borderRadius: { panel: '18px', card: '14px', control: '10px' },
      boxShadow: {
        glass: 'inset 0 1px 0 rgba(255,255,255,0.06), 0 24px 48px -28px rgba(0,0,0,0.75)',
        lift: 'inset 0 1px 0 rgba(255,255,255,0.08), 0 30px 60px -30px rgba(0,0,0,0.85)',
      },
      backdropBlur: { chrome: '22px', panel: '14px' },
      screens: { xs: '480px' },
    },
  },
  plugins: [],
} satisfies Config;
