/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Semantic tokens using RGB channel variables so Tailwind /opacity modifiers work in light & dark mode
        sand: 'rgb(var(--bg-rgb) / <alpha-value>)',
        bg: 'rgb(var(--bg-rgb) / <alpha-value>)',
        surface: 'rgb(var(--surface-rgb) / <alpha-value>)',
        'surface-2': 'rgb(var(--surface-2-rgb) / <alpha-value>)',
        ink: 'rgb(var(--text-rgb) / <alpha-value>)',
        text: 'rgb(var(--text-rgb) / <alpha-value>)',
        'soft-ink': 'rgb(var(--text-muted-rgb) / <alpha-value>)',
        'text-muted': 'rgb(var(--text-muted-rgb) / <alpha-value>)',
        hairline: 'var(--border)',
        border: 'var(--border)',
        clay: 'rgb(var(--accent-rgb) / <alpha-value>)',
        accent: 'rgb(var(--accent-rgb) / <alpha-value>)',
        'accent-contrast': 'rgb(var(--accent-contrast-rgb) / <alpha-value>)',
        cocoa: 'rgb(var(--cocoa-rgb) / <alpha-value>)',
        night: 'rgb(var(--night-bg-rgb) / <alpha-value>)',
        'night-text': 'rgb(var(--night-text-rgb) / <alpha-value>)',
        'night-muted': 'rgb(var(--night-muted-rgb) / <alpha-value>)',
        'night-accent': 'rgb(var(--night-accent-rgb) / <alpha-value>)',
        'night-border': 'var(--night-border)',
        good: 'rgb(var(--success-rgb) / <alpha-value>)',
        success: 'rgb(var(--success-rgb) / <alpha-value>)',
        warning: 'rgb(var(--warning-rgb) / <alpha-value>)',
        bad: 'rgb(var(--danger-rgb) / <alpha-value>)',
        danger: 'rgb(var(--danger-rgb) / <alpha-value>)',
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
        soft: '0 8px 30px rgba(27, 26, 23, 0.06)',
        lifted: '0 16px 48px rgba(27, 26, 23, 0.12)',
      },
    },
  },
  plugins: [],
};
