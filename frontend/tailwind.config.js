/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // 纸张暖白底色 + 墨色正文
        paper: {
          DEFAULT: '#f6f3ec',
          deep: '#efeae0',
          card: '#fffdf9',
        },
        ink: {
          DEFAULT: '#1f2933',
          soft: '#4a5560',
          faint: '#7b8794',
        },
        // 主色：图书馆墨绿；点缀：琥珀金
        brand: {
          50: '#eef7f4',
          100: '#d5ebe4',
          200: '#aad7ca',
          300: '#78bcab',
          400: '#4b9c8a',
          500: '#2f7e6d',
          600: '#1f6557',
          700: '#1a5046',
          800: '#163f38',
          900: '#12322d',
        },
        amber: {
          100: '#fdf1dc',
          200: '#f8dfb4',
          400: '#e0a44a',
          500: '#c9822f',
          600: '#a5651f',
        },
        danger: {
          50: '#fef2f2',
          100: '#fee2e2',
          500: '#dc2626',
          600: '#b91c1c',
        },
      },
      fontFamily: {
        sans: [
          '"PingFang SC"',
          '"Microsoft YaHei"',
          '"Noto Sans SC"',
          'system-ui',
          '-apple-system',
          'sans-serif',
        ],
        serif: ['"Songti SC"', '"Noto Serif SC"', 'Georgia', 'serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(31, 41, 51, 0.04), 0 8px 24px -12px rgba(31, 41, 51, 0.18)',
        lift: '0 2px 4px rgba(31, 41, 51, 0.06), 0 18px 40px -18px rgba(31, 41, 51, 0.32)',
        shelf: 'inset 0 -2px 0 rgba(31, 41, 51, 0.08)',
      },
      borderRadius: {
        xl2: '1.125rem',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'pop-in': {
          '0%': { opacity: '0', transform: 'scale(0.96) translateY(12px)' },
          '100%': { opacity: '1', transform: 'scale(1) translateY(0)' },
        },
        blink: {
          '0%, 80%, 100%': { opacity: '0.25' },
          '40%': { opacity: '1' },
        },
      },
      animation: {
        'fade-up': 'fade-up 0.35s ease-out both',
        'fade-in': 'fade-in 0.25s ease-out both',
        'pop-in': 'pop-in 0.22s cubic-bezier(0.22, 1, 0.36, 1) both',
        blink: 'blink 1.2s infinite ease-in-out',
      },
    },
  },
  plugins: [],
}
