/**
 * API 客户端（docs/02-api-contract.md 的 14 个接口）
 * - VITE_USE_MOCK=true  → 全部走本地 Mock（src/api/mock），无需后端即可演示
 * - VITE_USE_MOCK=false → 走相对路径 /api，由 Vite 代理到 FastAPI
 * 说明：所有请求均为普通 JSON 同步响应，不做 SSE 流式输出。
 */
import mockApi from './mock/handlers'

const RAW_FLAG = import.meta.env.VITE_USE_MOCK
// 未配置时默认走 Mock，避免同学拉下代码 npm run dev 就直接 404（.env.example 中显式写了 true）
export const USE_MOCK = RAW_FLAG === undefined ? true : RAW_FLAG === 'true'

function buildQuery(query) {
  if (!query) return ''
  const parts = []
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null || v === '') continue
    parts.push(`${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
  }
  return parts.length ? `?${parts.join('&')}` : ''
}

async function http(path, { method = 'GET', query, body } = {}) {
  const res = await fetch(`/api${path}${buildQuery(query)}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  let data = null
  const text = await res.text()
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = null
  }
  if (!res.ok) {
    const detail = (data && (data.detail || data.message)) || `请求失败（HTTP ${res.status}）`
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    err.status = res.status
    throw err
  }
  return data
}

// ────────────── 14 个接口 ──────────────

// 1. 健康检查
export function getHealth() {
  return USE_MOCK ? mockApi.health() : http('/health')
}

// 2. 用户列表
export function getUsers() {
  return USE_MOCK ? mockApi.users() : http('/users')
}

// 3. 按昵称切换或新建用户（get-or-create）
export function createUser(payload) {
  return USE_MOCK ? mockApi.createUser(payload) : http('/users', { method: 'POST', body: payload })
}

// 4. 26 个主类目及书量
export function getCategories() {
  return USE_MOCK ? mockApi.categories() : http('/books/categories')
}

// 5. 首页三路融合推荐
export function getRecommendations({ user_id, limit = 12, exclude_ids } = {}) {
  const ex = Array.isArray(exclude_ids) ? exclude_ids.join(',') : exclude_ids
  return USE_MOCK
    ? mockApi.recommendations({ user_id, limit, exclude_ids: ex })
    : http('/books/recommendations', { query: { user_id, limit, exclude_ids: ex } })
}

// 6. 排行榜
export function getRankings({ type = 'weighted', category = null, limit = 20, user_id = null } = {}) {
  return USE_MOCK
    ? mockApi.rankings({ type, category, limit, user_id })
    : http('/books/rankings', { query: { type, category, limit, user_id } })
}

// 7. PySpark 统计与 ALS 评估
export function getAnalytics() {
  return USE_MOCK ? mockApi.analytics() : http('/books/analytics')
}

// 8. 混合检索
export function searchBooks({ q = '', category = null, min_rating = null, mode = 'hybrid', user_id = null, limit = 20 } = {}) {
  return USE_MOCK
    ? mockApi.search({ q, category, min_rating, mode, user_id, limit })
    : http('/books/search', { query: { q, category, min_rating, mode, user_id, limit } })
}

// 9. 图书详情（含短评与 ALS 相似书）
export function getBookDetail(bookId, userId = null) {
  return USE_MOCK ? mockApi.bookDetail(bookId, { user_id: userId }) : http(`/books/${bookId}`, { query: { user_id: userId } })
}

// 10. 书架列表
export function getShelf(userId) {
  return USE_MOCK ? mockApi.shelf({ user_id: userId }) : http('/shelf', { query: { user_id: userId } })
}

// 11. 加入书架（幂等）
export function addToShelf({ user_id, book_id, source = 'manual' }) {
  return USE_MOCK
    ? mockApi.addToShelf({ user_id, book_id, source })
    : http('/shelf', { method: 'POST', body: { user_id, book_id, source } })
}

// 12. 移出书架
export function removeFromShelf(bookId, userId) {
  return USE_MOCK
    ? mockApi.removeFromShelf(bookId, { user_id: userId })
    : http(`/shelf/${bookId}`, { method: 'DELETE', query: { user_id: userId } })
}

// 13. 对话历史
export function getChatHistory(userId, sessionId = null) {
  return USE_MOCK
    ? mockApi.chatHistory({ user_id: userId, session_id: sessionId })
    : http('/chat/history', { query: { user_id: userId, session_id: sessionId } })
}

// 14. 发送对话消息
export function sendChat(payload) {
  return USE_MOCK ? mockApi.chat(payload) : http('/chat', { method: 'POST', body: payload })
}
