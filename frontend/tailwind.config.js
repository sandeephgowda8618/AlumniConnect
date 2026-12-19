/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Hanken Grotesk Variable"', 'system-ui', '-apple-system', '"Segoe UI"', 'sans-serif'],
      },
      colors: {
        // Pine leads, marigold marks ratings and the one thing that needs attention.
        pine: {
          50: '#eff6f3', 100: '#dcebe5', 200: '#b9d7cc', 300: '#8dbcab', 500: '#2c8a70',
          600: '#17705a', 700: '#0f5c4a', 800: '#0d4a3c', 900: '#0b3b31', 950: '#072720',
        },
        marigold: { 50: '#fff8e8', 100: '#fdeec9', 300: '#f7cd74', 400: '#f0b13a', 500: '#dd9a1c', 800: '#744a00' },
        ink: {
          50: '#f6f8f7', 100: '#edf1ef', 200: '#dfe5e2', 300: '#c5cfca', 400: '#8b9992',
          500: '#627069', 600: '#4b5952', 700: '#36423c', 800: '#232d28', 900: '#141c18',
        },
      },
      boxShadow: {
        card: '0 1px 2px rgb(20 28 24 / 0.05)',
        raised: '0 12px 32px -8px rgb(20 28 24 / 0.18)',
      },
    },
  },
  plugins: [],
};
