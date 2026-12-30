import { ref } from 'vue'

const KEY = 'library-agent.theme'
const media = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null

export const isDark = ref(false)
let followSystem = true

function apply(dark) {
  isDark.value = dark
  const el = document.documentElement
  el.classList.toggle('dark', dark)
  el.classList.toggle('light', !dark)
}

// 启动时：优先读用户手动选择，否则跟随系统 prefers-color-scheme
export function initTheme() {
  if (typeof window === 'undefined') return
  let saved = null
  try {
    saved = localStorage.getItem(KEY)
  } catch {
    saved = null
  }
  if (saved === 'dark' || saved === 'light') {
    followSystem = false
    apply(saved === 'dark')
  } else {
    followSystem = true
    apply(Boolean(media?.matches))
  }
  if (media?.addEventListener) {
    media.addEventListener('change', (e) => {
      if (followSystem) apply(Boolean(e.matches))
    })
  }
}

export function toggleTheme() {
  const next = !isDark.value
  followSystem = false
  apply(next)
  try {
    localStorage.setItem(KEY, next ? 'dark' : 'light')
  } catch {
    /* 无痕模式等不可写场景忽略 */
  }
}

// 回到跟随系统（供以后设置项使用）
export function useSystemTheme() {
  followSystem = true
  apply(Boolean(media?.matches))
  try {
    localStorage.removeItem(KEY)
  } catch {
    /* ignore */
  }
}
