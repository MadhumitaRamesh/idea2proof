/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        sand: 'var(--color-sand)',
        surface: 'var(--color-surface)',
        ink: 'var(--color-ink)',
        'soft-ink': 'var(--color-soft-ink)',
        clay: 'var(--color-clay)',
        cocoa: 'var(--color-cocoa)',
        night: '#0E0D0C',
        'dusk-start': '#DCD9F7',
        'dusk-end': '#F1F1D9',
        good: '#3F7D5B',
        warning: '#B98A2E',
        bad: '#A94B44',
        hairline: 'var(--color-hairline)',
      },
      fontFamily: {
        serif: ['"Instrument Serif"', 'Georgia', 'serif'],
        sans: ['Manrope', 'system-ui', '-apple-system', 'sans-serif'],
      },
      borderRadius: {
        card: '24px',
        'card-sm': '20px',
        'card-lg': '28px',
      },
      boxShadow: {
        soft: '0 8px 30px rgba(27, 26, 23, 0.05)',
        lifted: '0 16px 48px rgba(27, 26, 23, 0.08)',
      },
    },
  },
  plugins: [],
};
