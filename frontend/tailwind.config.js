/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // 纸张暖白底色（分出页面底 / 卡片 / 侧栏与内嵌块 三档明度）
        paper: {
          DEFAULT: '#f3efe6',
          deep: '#eae4d7',
          muted: '#ece6da',
          soft: '#f6f2e9',
          card: '#fffefb',
        },
        // 墨色文字：faint 已提到 AA 对比（对 #f3efe6 约 4.7:1），ghost 仅装饰/占位
        ink: {
          DEFAULT: '#1f2933',
          soft: '#3d4853',
          faint: '#5f6c79',
          ghost: '#98a2ad',
        },
        // 主色：图书馆墨绿；点缀：琥珀金（只用于评分与少量强调）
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
          900: '#5c3a10',
        },
        // 语义色：收敛掉 emerald / violet / teal / indigo 等模板杂色
        success: {
          50: '#e9f5f0',
          100: '#cfe9df',
          200: '#a5d6c4',
          500: '#1e7a5a',
          600: '#18664b',
          700: '#145440',
          800: '#0f4132',
        },
        warning: {
          50: '#fdf5e6',
          100: '#f8e7c6',
          200: '#f0d296',
          500: '#b7791f',
          600: '#9a6516',
          700: '#7a4f11',
        },
        info: {
          50: '#eaf3f7',
          100: '#d3e6ee',
          200: '#a9cedd',
          500: '#2f6f8f',
          600: '#265b76',
          700: '#1e4a60',
        },
        danger: {
          50: '#fdf1ef',
          100: '#fadcd7',
          200: '#f3b8ae',
          500: '#c0392b',
          600: '#a13024',
          700: '#82261d',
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
      // 字阶 7 档：display 32 / h1 28 / h2 20 / h3 16 / body 14 / sub 13 / caption 12；micro 11 仅角标
      fontSize: {
        display: ['2rem', { lineHeight: '1.25', letterSpacing: '-0.01em' }],
        h1: ['1.75rem', { lineHeight: '1.3', letterSpacing: '-0.01em' }],
        h2: ['1.25rem', { lineHeight: '1.35' }],
        h3: ['1rem', { lineHeight: '1.4' }],
        body: ['0.875rem', { lineHeight: '1.65' }],
        sub: ['0.8125rem', { lineHeight: '1.6' }],
        caption: ['0.75rem', { lineHeight: '1.5' }],
        micro: ['0.6875rem', { lineHeight: '1.2' }],
      },
      boxShadow: {
        // 默认卡：极浅一级（配合纸底明度差），hover 才上 lift
        card: '0 1px 2px rgba(31, 41, 51, 0.03), 0 6px 18px -14px rgba(31, 41, 51, 0.16)',
        lift: '0 2px 6px rgba(31, 41, 51, 0.06), 0 18px 40px -20px rgba(31, 41, 51, 0.3)',
        modal: '0 24px 64px -24px rgba(31, 41, 51, 0.45), 0 4px 12px rgba(31, 41, 51, 0.08)',
      },
      borderRadius: {
        card: '1rem',
        panel: '1.5rem',
      },
      transitionTimingFunction: {
        smooth: 'cubic-bezier(0.22, 1, 0.36, 1)',
      },
      transitionDuration: {
        150: '150ms',
        220: '220ms',
        320: '320ms',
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
          '0%': { opacity: '0', transform: 'scale(0.97) translateY(6px)' },
          '100%': { opacity: '1', transform: 'scale(1) translateY(0)' },
        },
        'card-in': {
          '0%': { opacity: '0', transform: 'translateY(8px) scale(0.995)' },
          '100%': { opacity: '1', transform: 'translateY(0) scale(1)' },
        },
        'badge-pop': {
          '0%': { transform: 'scale(1)' },
          '45%': { transform: 'scale(1.28)' },
          '100%': { transform: 'scale(1)' },
        },
        blink: {
          '0%, 80%, 100%': { opacity: '0.25' },
          '40%': { opacity: '1' },
        },
      },
      animation: {
        'fade-up': 'fade-up 0.32s cubic-bezier(0.22, 1, 0.36, 1) both',
        'fade-in': 'fade-in 0.22s ease-out both',
        'pop-in': 'pop-in 0.18s cubic-bezier(0.22, 1, 0.36, 1) both',
        'card-in': 'card-in 0.34s cubic-bezier(0.22, 1, 0.36, 1) both',
        'badge-pop': 'badge-pop 0.22s cubic-bezier(0.22, 1, 0.36, 1)',
        blink: 'blink 1.2s infinite ease-in-out',
      },
    },
  },
  plugins: [],
}
