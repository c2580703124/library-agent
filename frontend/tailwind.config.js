/** @type {import('tailwindcss').Config} */
// 所有语义色走 CSS 变量（见 src/style.css 的 :root / :root.dark），
// 深色模式只需切换根节点 `.dark` 类，组件代码无需逐页写 dark: 变体。
const token = (name) => `rgb(var(--c-${name}) / <alpha-value>)`

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // 纸张表面：页面底 / 深一档 / 侧栏与内嵌块 / 卡片
        paper: {
          DEFAULT: token('paper'),
          deep: token('paper-deep'),
          muted: token('paper-muted'),
          soft: token('paper-soft'),
          card: token('paper-card'),
        },
        // 墨色文字
        ink: {
          DEFAULT: token('ink'),
          soft: token('ink-soft'),
          faint: token('ink-faint'),
          ghost: token('ink-ghost'),
        },
        // 主色：图书馆墨绿；点缀：琥珀金（只用于评分与少量强调）
        brand: {
          50: token('brand-50'),
          100: token('brand-100'),
          200: token('brand-200'),
          300: token('brand-300'),
          400: token('brand-400'),
          500: token('brand-500'),
          600: token('brand-600'),
          700: token('brand-700'),
          800: token('brand-800'),
          900: token('brand-900'),
        },
        amber: {
          100: token('amber-100'),
          200: token('amber-200'),
          400: token('amber-400'),
          500: token('amber-500'),
          600: token('amber-600'),
          900: token('amber-900'),
        },
        // 语义色：收敛掉 emerald / violet / teal / indigo 等模板杂色
        success: {
          50: token('success-50'),
          100: token('success-100'),
          200: token('success-200'),
          500: token('success-500'),
          600: token('success-600'),
          700: token('success-700'),
          800: token('success-800'),
        },
        warning: {
          50: token('warning-50'),
          100: token('warning-100'),
          200: token('warning-200'),
          500: token('warning-500'),
          600: token('warning-600'),
          700: token('warning-700'),
        },
        info: {
          50: token('info-50'),
          100: token('info-100'),
          200: token('info-200'),
          500: token('info-500'),
          600: token('info-600'),
          700: token('info-700'),
        },
        danger: {
          50: token('danger-50'),
          100: token('danger-100'),
          200: token('danger-200'),
          500: token('danger-500'),
          600: token('danger-600'),
          700: token('danger-700'),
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
