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

// 去掉画像里的内部编号说明（如“（真实用户 #865）”），面向读者只展示描述本身
export function cleanPersona(text) {
  if (!text) return ''
  return String(text)
    .replace(/（真实用户\s*#\d+）/g, '')
    .replace(/\(真实用户\s*#\d+\)/g, '')
    .trim()
}

// 搜索命中高亮：把文本按查询词切段，返回 [{ text, hit }]
// 支持空格分隔的多词，以及查询中包含的类目词（由调用方合并进 query 传参）
export function highlightParts(text, query) {
  const src = String(text || '')
  const q = String(query || '').trim()
  if (!q) return [{ text: src, hit: false }]
  const rawTokens = [q, ...q.split(/[\s,，。、/]+/)]
  const tokens = [...new Set(rawTokens.filter((t) => t && t.length >= 2))].sort((a, b) => b.length - a.length)
  if (!tokens.length) return [{ text: src, hit: false }]
  const escaped = tokens.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const re = new RegExp(`(${escaped.join('|')})`, 'gi')
  const lower = tokens.map((t) => t.toLowerCase())
  return src
    .split(re)
    .filter((part) => part !== '')
    .map((part) => ({ text: part, hit: lower.includes(part.toLowerCase()) }))
}

// 面向读者的错误文案：原因 + 下一步（不直接甩技术细节）
export function friendlyError(err, action = '加载', suggestion = '请稍后重试') {
  const status = Number(err?.status)
  const raw = String(err?.message || '').trim()
  let reason = ''
  if (status === 404) reason = '没有找到对应的内容'
  else if (status === 400 || status === 422) reason = '提交的内容不符合要求'
  else if (status >= 500) reason = '服务暂时开小差了'
  else if (/Failed to fetch|NetworkError|Load failed|fetch/i.test(raw)) reason = '暂时连不上服务'
  else if (raw) reason = raw.replace(/[。.!！\s]+$/, '').slice(0, 60)
  else reason = '服务暂时开小差了'
  return `${action}没成功：${reason}，${suggestion}。`
}
