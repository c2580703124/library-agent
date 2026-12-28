// 通用格式化工具（全站 5 星制评分）

export function formatStar(score) {
  const n = Number(score)
  if (!Number.isFinite(n)) return '—'
  return n.toFixed(1)
}

export function formatScore(score) {
  const n = Number(score)
  if (!Number.isFinite(n)) return '—'
  return n.toFixed(2)
}

export function formatCount(n) {
  const num = Number(n)
  if (!Number.isFinite(num)) return '—'
  if (num >= 10000) return `${(num / 10000).toFixed(1)} 万`
  return num.toLocaleString('zh-CN')
}

export function formatYear(year) {
  return year ? String(year) : '年份不详'
}

// 将评分（0~5）拆成 5 颗星的填充比例，用于 StarRating
export function starFill(score) {
  const n = Math.max(0, Math.min(5, Number(score) || 0))
  return [0, 1, 2, 3, 4].map((i) => Math.max(0, Math.min(1, n - i)))
}

export function formatDateTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 16)
}

export function shortSummary(text, max = 76) {
  if (!text) return ''
  const s = String(text).replace(/\s+/g, ' ').trim()
  return s.length > max ? `${s.slice(0, max)}…` : s
}

export function buildCoverUrl(coverPath) {
  if (!coverPath) return null
  const p = String(coverPath)
  if (p.startsWith('/covers/') || p.startsWith('http')) return p
  const file = p.split('/').pop()
  return file ? `/covers/${file}` : null
}
