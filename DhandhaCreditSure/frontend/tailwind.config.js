/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#FFF7F5',
          100: '#FFEBE5',
          200: '#FFD4C7',
          300: '#FFB299',
          400: '#FF8A6B',
          500: '#FF6B3D',
          600: '#FF5722',
          700: '#E64A19',
          800: '#BF360C',
          900: '#8C2809',
        },
        coral: {
          light: '#FF914D',
          DEFAULT: '#FF6B3D',
          dark: '#E64A19',
        },
        neutral: {
          heading: '#111111',
          body: '#6F6F6F',
          light: '#9CA3AF',
          background: '#F7F7F8',
          card: '#FFFFFF',
        }
      },
      backgroundImage: {
        'gradient-coral': 'linear-gradient(135deg, #FF6B3D 0%, #FF914D 100%)',
        'gradient-coral-hover': 'linear-gradient(135deg, #E64A19 0%, #FF6B3D 100%)',
        'gradient-hero': 'linear-gradient(180deg, #FFF7F5 0%, #FFFFFF 100%)',
        'gradient-sidebar': 'linear-gradient(180deg, #FF6B3D 0%, #FF914D 100%)',
      },
      boxShadow: {
        'card': '0 1px 3px rgba(0, 0, 0, 0.08), 0 1px 2px rgba(0, 0, 0, 0.06)',
        'card-hover': '0 4px 12px rgba(0, 0, 0, 0.1), 0 2px 4px rgba(0, 0, 0, 0.06)',
        'button': '0 4px 14px rgba(255, 107, 61, 0.35)',
        'nav': '0 2px 8px rgba(0, 0, 0, 0.08)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      animation: {
        'fade-in': 'fadeIn 0.3s ease-out',
        'slide-up': 'slideUp 0.3s ease-out',
        'pulse-soft': 'pulseSoft 2s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        pulseSoft: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.7' },
        },
      },
    },
  },
  plugins: [],
}
