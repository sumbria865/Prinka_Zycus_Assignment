/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#152238',
        muted: '#64748B',
        line: '#E8ECF3',
        brand: {
          50: '#EEF2FF',
          100: '#E0E7FF',
          500: '#5B67E8',
          600: '#4C56D9',
          700: '#4048BB',
        },
      },
      boxShadow: {
        card: '0 12px 32px rgba(20, 33, 61, 0.06)',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'Segoe UI', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
