// 读者数据始终请求同源 FastAPI，登录状态仅由服务端 Cookie 决定。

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
    credentials: 'same-origin',
    headers: { 'X-Shiye-Client': 'web', ...(body ? { 'Content-Type': 'application/json' } : {}) },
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
    if ([401, 403].includes(res.status) && !path.startsWith('/auth/')) {
      window.dispatchEvent(new Event('shiye:session-invalid'))
    }
    const detail = (data && (data.detail || data.message)) || `请求失败（HTTP ${res.status}）`
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    err.status = res.status
    throw err
  }
  if (!data) throw new Error("服务暂时不可用，请稍后再试")
  return data
}

export const getSession = () => http('/auth/me')
export const register = (body) => http('/auth/register', { method: 'POST', body })
export const login = (body) => http('/auth/login', { method: 'POST', body })
export const logout = () => http('/auth/logout', { method: 'POST' })
export const resetPassword = (body) => http('/auth/reset-password', { method: 'POST', body })

export function getHealth() {
  return http('/health')
}

// 4. 26 个主类目及书量
export function getCategories() {
  return http('/books/categories')
}

// 5. 首页三路融合推荐
export function getRecommendations({ user_id, limit = 12, exclude_ids } = {}) {
  const ex = Array.isArray(exclude_ids) ? exclude_ids.join(',') : exclude_ids
  return http('/books/recommendations', { query: { user_id, limit, exclude_ids: ex } })
}

// 6. 排行榜
export function getRankings({ type = 'weighted', category = null, limit = 20, user_id = null } = {}) {
  return http('/books/rankings', { query: { type, category, limit, user_id } })
}

// 7. PySpark 统计与 ALS 评估
export function getAnalytics() {
  return http('/books/analytics')
}

// 8. 混合检索
export function searchBooks({ q = '', category = null, min_rating = null, mode = 'hybrid', user_id = null, limit = 20 } = {}) {
  return http('/books/search', { query: { q, category, min_rating, mode, user_id, limit } })
}

// 9. 图书详情（含短评与 ALS 相似书）
export function getBookDetail(bookId, userId = null) {
  return http(`/books/${bookId}`, { query: { user_id: userId } })
}

// 10. 书架列表
export function getShelf(userId) {
  return http('/shelf', { query: { user_id: userId } })
}

// 11. 加入书架（幂等）
export function addToShelf({ user_id, book_id, source = 'manual' }) {
  return http('/shelf', { method: 'POST', body: { user_id, book_id, source } })
}

// 12. 移出书架
export function removeFromShelf(bookId, userId) {
  return http(`/shelf/${bookId}`, { method: 'DELETE', query: { user_id: userId } })
}

// 13. 对话历史
export function getChatHistory(userId, sessionId = null) {
  return http('/chat/history', { query: { user_id: userId, session_id: sessionId } })
}

// 14. 发送对话消息
export function sendChat(payload) {
  return http('/chat', { method: 'POST', body: payload })
}
