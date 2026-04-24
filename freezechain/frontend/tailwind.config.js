/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          red:    '#E24B4A',
          amber:  '#EF9F27',
          teal:   '#1D9E75',
          blue:   '#378ADD',
          purple: '#7F77DD',
        }
      },
      animation: {
        'pulse-slow': 'pulse 2.5s cubic-bezier(0.4,0,0.6,1) infinite',
        'slide-in':   'slideIn 0.3s ease forwards',
        'glow':       'glow 1.8s ease-in-out infinite',
      },
      keyframes: {
        slideIn: { from: { opacity: 0, transform: 'translateX(-8px)' }, to: { opacity: 1, transform: 'translateX(0)' } },
        glow:    { '0%,100%': { opacity: 0.6 }, '50%': { opacity: 1 } },
      }
    }
  },
  plugins: [],
}
