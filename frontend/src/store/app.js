import { reactive } from 'vue'
import * as api from '@/api/client'

const LS_USER_KEY = 'library-agent.currentUserId'

// 只控制本浏览器的展示。搜索记录和推荐画像仍由后端维护。
const hiddenByUser = reactive(new Map())
const hiddenKey = (id) => `library-agent.hidden-searches.${api.USE_MOCK ? 'mock' : 'live'}.${id}`

function hiddenFor(id) {
  if (!hiddenByUser.has(id)) {
    let entries = []
    try {
      const saved = JSON.parse(localStorage.getItem(hiddenKey(id)) || '[]')
      if (Array.isArray(saved)) entries = saved.filter((q) => typeof q === 'string')
    } catch {
      // 浏览器禁用存储或数据损坏时，仍支持本次访问内隐藏。
    }
    hiddenByUser.set(id, new Set(entries))
  }
  return hiddenByUser.get(id)
}

export function visibleRecentQueries(id, queries) {
  const hidden = hiddenFor(id)
  return queries.filter((q) => !hidden.has(q.trim()))
}

export function setSearchHidden(id, query, hide) {
  const word = query.trim()
  if (!id || !word) return
  const hidden = hiddenFor(id)
  if (hide === hidden.has(word)) return
  if (hide) hidden.add(word)
  else hidden.delete(word)
  try {
    if (hidden.size) localStorage.setItem(hiddenKey(id), JSON.stringify([...hidden]))
    else localStorage.removeItem(hiddenKey(id))
  } catch {
    showToast('浏览器无法保存此次更改，仅本次访问生效', 'info')
    return
  }
  if (hide) showToast('已在本浏览器隐藏，推荐偏好保持不变', 'info')
}

export const store = reactive({
  ready: false,
  loading: false,
  error: '',
  users: [],
  currentUserId: null,
  shelfIds: [],
  shelfCount: 0,
  // 版本号：书架/用户变化时自增，页面 watch 它刷新数据
  shelfVersion: 0,
  recVersion: 0,
  // 全局图书详情弹层
  detailBookId: null,
  // 触发详情的封面位置（点击书卡时记录，供弹层做 FLIP 放大动画）
  detailOriginRect: null,
  toast: { visible: false, message: '', type: 'info', timer: null },
})

export function currentUser() {
  return store.users.find((u) => u.id === store.currentUserId) || null
}

export function isInShelf(bookId) {
  return store.shelfIds.includes(Number(bookId))
}

export async function initStore() {
  if (store.ready || store.loading) return
  store.loading = true
  store.error = ''
  try {
    const { users } = await api.getUsers()
    store.users = users || []
    const saved = Number(localStorage.getItem(LS_USER_KEY))
    const found = store.users.find((u) => u.id === saved)
    store.currentUserId = found ? found.id : (store.users[0]?.id ?? null)
    if (store.currentUserId) localStorage.setItem(LS_USER_KEY, String(store.currentUserId))
    await refreshShelf()
    store.ready = true
  } catch (err) {
    store.error = err?.message || '初始化失败，请检查后端服务是否已启动'
  } finally {
    store.loading = false
  }
}

export async function refreshShelf(targetUserId = store.currentUserId) {
  if (!targetUserId) return
  try {
    const data = await api.getShelf(targetUserId)
    const ids = (data.items || []).map((i) => Number(i.book_id))
    const total = data.total ?? ids.length
    if (targetUserId === store.currentUserId) {
      store.shelfIds = ids
      store.shelfCount = total
    }
    const u = store.users.find((x) => x.id === targetUserId)
    if (u) u.shelf_count = total
    return { ids, total }
  } catch {
    // 静默失败：保留上次状态，页面另有错误提示
    return null
  }
}

export async function switchUser(userId) {
  const nextId = Number(userId)
  if (!nextId || nextId === store.currentUserId) return
  localStorage.setItem(LS_USER_KEY, String(nextId))
  const shelf = await refreshShelf(nextId)
  // 同一 tick 更新 userId 与版本信号，避免 HomeView watcher 重复拉取推荐
  store.currentUserId = nextId
  if (shelf) {
    store.shelfIds = shelf.ids
    store.shelfCount = shelf.total
  }
  store.shelfVersion += 1
  store.recVersion += 1
}

export async function createAndSwitchUser(username, persona = '') {
  const { user, created } = await api.createUser({ username, persona })
  store.users = store.users.some((u) => u.id === user.id) ? store.users : [...store.users, user]
  await switchUser(user.id)
  return { user, created }
}

export async function reloadUsers() {
  const { users } = await api.getUsers()
  store.users = users || []
}

/** 书架发生变化（手动/AI 添加、移除）后调用：刷新角标 + 通知首页重算推荐 */
export async function notifyShelfChanged() {
  await refreshShelf()
  store.shelfVersion += 1
  store.recVersion += 1
}

export async function addBookToShelf(bookId, source = 'manual') {
  if (!store.currentUserId) return null
  const res = await api.addToShelf({ user_id: store.currentUserId, book_id: bookId, source })
  if (res.action === 'added') {
    await notifyShelfChanged()
    showToast(`已把《${res.title}》加入书架`, 'success')
  } else {
    showToast(`《${res.title}》已在书架中`, 'info')
  }
  return res
}

export async function removeBookFromShelf(bookId) {
  if (!store.currentUserId) return null
  const res = await api.removeFromShelf(bookId, store.currentUserId)
  await notifyShelfChanged()
  showToast('已从书架移除', 'info')
  return res
}

export function openBook(bookId, originRect = null) {
  store.detailOriginRect = originRect
    ? {
        left: originRect.left,
        top: originRect.top,
        width: originRect.width,
        height: originRect.height,
      }
    : null
  store.detailBookId = Number(bookId)
}

export function closeBook() {
  store.detailBookId = null
  store.detailOriginRect = null
}

export function showToast(message, type = 'info', duration = 2600) {
  if (store.toast.timer) clearTimeout(store.toast.timer)
  store.toast.message = message
  store.toast.type = type
  store.toast.visible = true
  store.toast.timer = setTimeout(() => {
    store.toast.visible = false
  }, duration)
}

export function hideToast() {
  if (store.toast.timer) clearTimeout(store.toast.timer)
  store.toast.visible = false
}
