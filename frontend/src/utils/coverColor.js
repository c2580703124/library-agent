// 真实封面取主色（canvas 像素量化），失败或未加载时回落到类目色。
// 结果按 URL 缓存，避免同一本书在多处重复解码。

const cache = new Map()
const MAX_SIDE = 36

function toHex(r, g, b) {
  const h = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, '0')
  return `#${h(r)}${h(g)}${h(b)}`
}

function pickDominant(data, width, height) {
  const buckets = new Map()
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const i = (y * width + x) * 4
      const a = data[i + 3]
      if (a < 128) continue
      const r = data[i]
      const g = data[i + 1]
      const b = data[i + 2]
      const max = Math.max(r, g, b)
      const min = Math.min(r, g, b)
      const lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
      const sat = max === 0 ? 0 : (max - min) / max
      // 跳过纸白底与纯黑边，优先取有色彩倾向的主体色
      if (lum > 0.93 && sat < 0.18) continue
      if (lum < 0.06) continue
      const weight = 0.25 + sat * 1.2 + (1 - Math.abs(lum - 0.5)) * 0.35
      const key = `${r >> 5}|${g >> 5}|${b >> 5}`
      const cur = buckets.get(key) || { w: 0, r: 0, g: 0, b: 0 }
      cur.w += weight
      cur.r += r * weight
      cur.g += g * weight
      cur.b += b * weight
      buckets.set(key, cur)
    }
  }
  let best = null
  for (const bucket of buckets.values()) {
    if (!best || bucket.w > best.w) best = bucket
  }
  if (!best || best.w <= 0) return null
  return toHex(best.r / best.w, best.g / best.w, best.b / best.w)
}

export function extractCoverColor(url) {
  if (!url || typeof window === 'undefined' || typeof document === 'undefined') return Promise.resolve(null)
  if (cache.has(url)) return cache.get(url)
  const task = new Promise((resolve) => {
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.decoding = 'async'
    img.onload = () => {
      try {
        const ratio = img.naturalHeight / Math.max(1, img.naturalWidth)
        const w = MAX_SIDE
        const h = Math.max(8, Math.round(MAX_SIDE * ratio))
        const canvas = document.createElement('canvas')
        canvas.width = w
        canvas.height = h
        const ctx = canvas.getContext('2d', { willReadFrequently: true })
        if (!ctx) return resolve(null)
        ctx.drawImage(img, 0, 0, w, h)
        const { data } = ctx.getImageData(0, 0, w, h)
        resolve(pickDominant(data, w, h))
      } catch {
        // 跨域 / 画布被污染 / 解码失败 → 交给类目色兜底
        resolve(null)
      }
    }
    img.onerror = () => resolve(null)
    img.src = url
  })
  cache.set(url, task)
  return task
}

// 用封面主色（或兜底类目色）生成带透明度的 rgba，用于光晕/色晕
export function withAlpha(color, alpha = 1, fallback = 'rgba(31, 41, 51, 0.25)') {
  if (!color) return fallback
  let hex = color.trim()
  if (hex.startsWith('#')) hex = hex.slice(1)
  if (hex.length === 3) hex = hex.split('').map((c) => c + c).join('')
  if (!/^[0-9a-fA-F]{6}$/.test(hex)) return fallback
  const num = parseInt(hex, 16)
  const r = (num >> 16) & 255
  const g = (num >> 8) & 255
  const b = num & 255
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
