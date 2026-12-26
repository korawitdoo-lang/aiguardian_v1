/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#10233F',
          light: '#1B3A66',
          dark: '#0B1424',
          surface: '#111F36',
          elevated: '#162844',
        },
        emeraldBrand: {
          DEFAULT: '#159D79',
          light: '#1CC196',
          dark: '#0F7C60',
        },
        cyanBrand: {
          DEFAULT: '#21C6D7',
          light: '#57DAE7',
          dark: '#1497A6',
        },
        bgLight: '#F4F7FA',
        dangerBrand: '#DC3545',
        warningBrand: '#F0A43A',
      },
      fontFamily: {
        sans: [
          '-apple-system',
          'BlinkMacSystemFont',
          '"SF Pro Text"',
          '"Inter"',
          '"Noto Sans Thai"',
          'system-ui',
          'sans-serif',
        ],
        mono: [
          '"JetBrains Mono"',
          'ui-monospace',
          '"SF Mono"',
          'Menlo',
          'monospace',
        ],
      },
      boxShadow: {
        card:
          '0 1px 2px rgba(16, 35, 63, 0.04), 0 6px 20px -8px rgba(16, 35, 63, 0.08), inset 0 1px 0 rgba(255, 255, 255, 0.85)',
        cardDark:
          '0 1px 2px rgba(0, 0, 0, 0.35), 0 12px 32px -12px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.06)',
        elevated:
          '0 20px 50px -15px rgba(16, 35, 63, 0.22), 0 4px 14px -4px rgba(16, 35, 63, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.75)',
        elevatedDark:
          '0 24px 60px -15px rgba(0, 0, 0, 0.7), 0 6px 18px -6px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08)',
        orb:
          '0 12px 32px -6px rgba(16, 35, 63, 0.36), 0 0 0 1px rgba(255, 255, 255, 0.18) inset',
      },
      borderRadius: {
        card: '18px',
        control: '10px',
      },
    },
  },
  plugins: [],
};
