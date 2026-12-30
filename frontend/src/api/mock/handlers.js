/**
 * Mock 接口层：在浏览器内模拟 FastAPI 的全部 14 个接口（按 docs/02-api-contract.md）
 * 仅 VITE_USE_MOCK=true 时被 client.js 调用；切到真实后端后本文件不参与运行。
 */
import {
  MOCK_BOOKS,
  MOCK_USERS,
  MOCK_REVIEWS,
  MOCK_ANALYTICS,
  genericReviews,
  defaultSessionId,
} from './catalog'

// ────────────────────────── 内存状态 ──────────────────────────
const state = {
  users: MOCK_USERS.map((u) => ({
    id: u.id,
    dataset_user_id: u.dataset_user_id,
    username: u.username,
    persona: u.persona,
    liked_tags: u.liked_tags,
    created_at: u.created_at,
  })),
  shelves: {}, // userId -> [{book_id, source, added_at}]
  histories: {}, // userId -> [query]
  chats: {}, // sessionId -> [{id, role, content, metadata, created_at}]
  nextUserId: 4,
  nextMessageId: 1,
}

for (const u of MOCK_USERS) {
  state.shelves[u.id] = u.seedShelf.map((s) => ({ ...s }))
  state.histories[u.id] = [...u.seedQueries]
}

// 新用户种子书架为空
function ensureUserState(userId) {
  if (!state.shelves[userId]) state.shelves[userId] = []
  if (!state.histories[userId]) state.histories[userId] = []
}

// ────────────────────────── 本地持久化（刷新页面 / 重启 dev server 不丢演示数据） ──────────────────────────
const STORAGE_KEY = 'library-agent.mock-state-v2'

function persist() {
  try {
    if (typeof localStorage === 'undefined') return
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        v: 2,
        users: state.users,
        shelves: state.shelves,
        histories: state.histories,
        chats: state.chats,
        nextUserId: state.nextUserId,
        nextMessageId: state.nextMessageId,
      }),
    )
  } catch {
    /* 隐私模式 / 配额满：忽略，仅失去刷新保留能力 */
  }
}

function restore() {
  try {
    if (typeof localStorage === 'undefined') return
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return
    const data = JSON.parse(raw)
    if (!data || data.v !== 2 || !Array.isArray(data.users) || !data.users.length) return
    state.users = data.users
    state.shelves = data.shelves || {}
    state.histories = data.histories || {}
    state.chats = data.chats || {}
    state.nextUserId = Number(data.nextUserId) || data.users.length + 1
    state.nextMessageId = Number(data.nextMessageId) || 1
    for (const u of state.users) ensureUserState(u.id)
  } catch {
    /* 数据损坏时退回初始种子数据 */
  }
}

restore()

// ────────────────────────── 小工具 ──────────────────────────
const wait = (ms = 160) => new Promise((resolve) => setTimeout(resolve, ms + Math.random() * 160))

function httpError(status, detail) {
  const err = new Error(detail)
  err.status = status
  return err
}

function nowStr() {
  const d = new Date()
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

function clone(v) {
  return JSON.parse(JSON.stringify(v))
}

const BOOK_BY_ID = new Map(MOCK_BOOKS.map((b) => [b.id, b]))

function shelfOf(userId) {
  ensureUserState(userId)
  return state.shelves[userId]
}

function shelfIdSet(userId) {
  return new Set(shelfOf(userId).map((s) => s.book_id))
}

// 对外 BookCard：严格 02 契约字段
function toCard(book, extra = {}) {
  return {
    id: book.id,
    title: book.title,
    author: book.author,
    publisher: book.publisher,
    publish_year: book.publish_year,
    isbn: book.isbn,
    rating: book.rating,
    rating_count: book.rating_count,
    weighted_score: book.weighted_score,
    category: book.category,
    summary: book.summary,
    cover_url: book.cover_url,
    source_url: book.source_url,
    in_shelf: extra.in_shelf ?? false,
    match_score: extra.match_score ?? null,
    reason: extra.reason ?? null,
  }
}

function reviewsOf(bookId) {
  const list = MOCK_REVIEWS[bookId] || genericReviews(BOOK_BY_ID.get(bookId))
  return [...list].sort((a, b) => b.vote_count - a.vote_count)
}

function userInfo(user) {
  const u = state.users.find((x) => x.id === user.id)
  return {
    ...u,
    shelf_count: shelfOf(u.id).length,
  }
}

function parseExclude(excludeIds) {
  if (!excludeIds) return new Set()
  const arr = Array.isArray(excludeIds) ? excludeIds : String(excludeIds).split(',')
  return new Set(arr.map((v) => Number(v)).filter((n) => Number.isFinite(n) && n > 0))
}

// ────────────────────────── 检索辅助（Mock 语义） ──────────────────────────
// 类目同义提示：把口语化需求映射到 26 个主类目，模拟「语义检索」效果
const CATEGORY_HINTS = [
  { re: /推理|侦探|破案|烧脑|密室|反转|凶手|命案|悬疑小说/, category: '推理' },
  { re: /编程|代码|程序员|python|java|算法|开发|计算机|前端|后端/i, category: '编程' },
  { re: /投资|理财|股票|基金|财富|赚钱|金融|经济/, category: '投资' },
  { re: /中国文学|现当代|乡土|余华|路遥|莫言|纯文学/, category: '中国文学' },
  { re: /经典|名著|世界文学|传世/, category: '经典名著' },
  { re: /绘本|漫画|图画书|几米|治愈画/, category: '绘本漫画' },
  { re: /设计|交互|体验|产品|ui|ux/i, category: '用户体验设计' },
  { re: /武侠|江湖|金庸|古龙|侠客/, category: '武侠小说' },
  { re: /散文|随笔|杂文/, category: '散文随笔' },
  { re: /外国文学|译作|欧美|日本文学|村上/, category: '外国文学' },
  { re: /传记|回忆录|人物|自传|乔布斯/, category: '传记回忆录' },
  { re: /历史|明朝|万历|人类简史|古代/, category: '历史文化' },
  { re: /心理|情绪|焦虑|孤独|自卑|卡尼曼/, category: '心理学' },
  { re: /哲学|美学|苏菲|存在主义/, category: '哲学美学' },
  { re: /沟通|说话|人际|聊天|关系/, category: '人际沟通' },
  { re: /科普|宇宙|时间简史|物理|科学/, category: '科普' },
  { re: /诗歌|诗|泰戈尔|飞鸟集/, category: '诗歌' },
  { re: /电影|音乐|影视|镜头|表演/, category: '影视音乐' },
  { re: /惊悚|恐怖|吓人|怪谈/, category: '悬疑惊悚' },
  { re: /社会|文化|乡土中国|娱乐至死/, category: '社会文化' },
  { re: /育儿|孩子|家庭|管教|教育/, category: '家庭教育' },
  { re: /经济学|曼昆|宏观|微观/, category: '经济学' },
  { re: /青春|校园|暗恋|成长|少年/, category: '青春文学' },
  { re: /生活|收纳|断舍离|极简/, category: '生活方式' },
  { re: /旅行|游记|沙漠|三毛|行走/, category: '旅行纪实' },
  { re: /文学评论|文学史|木心/, category: '文学评论' },
]

const CATEGORY_NAMES = [...new Set(MOCK_BOOKS.map((b) => b.category))]

function detectCategories(text) {
  const s = String(text || '')
  const found = new Set()
  for (const name of CATEGORY_NAMES) {
    if (s.includes(name)) found.add(name)
  }
  for (const h of CATEGORY_HINTS) {
    if (h.re.test(s)) found.add(h.category)
  }
  return [...found]
}

function detectAuthor(text) {
  const s = String(text || '')
  const hit = MOCK_BOOKS.find((b) => s.includes(b.author) || (b.author.length > 4 && s.includes(b.author.slice(0, 4))))
  return hit ? hit.author : null
}

function tokenize(text) {
  const s = String(text || '').toLowerCase()
  const out = new Set()
  for (const m of s.matchAll(/[a-z0-9+#.]{2,}/g)) out.add(m[0])
  const zh = s.replace(/[^\u4e00-\u9fa5]+/g, ' ').trim()
  for (const seg of zh.split(/\s+/)) {
    if (seg.length === 1) out.add(seg)
    for (let i = 0; i < seg.length - 1; i++) out.add(seg.slice(i, i + 2))
  }
  return out
}

// 关键词命中分（0~1）：title 权重 1.0，author/category 0.7，summary 0.4
function keywordScore(book, tokens) {
  if (!tokens.size) return 0
  const title = book.title.toLowerCase()
  const author = book.author.toLowerCase()
  const category = book.category
  const summary = book.summary.toLowerCase()
  let hit = 0
  for (const t of tokens) {
    if (title.includes(t)) hit += 1.0
    else if (author.includes(t) || category.includes(t)) hit += 0.7
    else if (summary.includes(t)) hit += 0.4
  }
  return Math.min(1, hit / tokens.size)
}

// Mock 向量相似度（0~1）：类目命中 + token 覆盖，近似语义检索结果
function vectorScore(book, tokens, hintedCategories, hintedAuthor) {
  let score = 0
  if (hintedCategories.includes(book.category)) score += 0.55
  if (hintedAuthor && book.author === hintedAuthor) score += 0.45
  if (tokens.size) {
    const text = `${book.title} ${book.author} ${book.category} ${book.summary}`.toLowerCase()
    let hit = 0
    for (const t of tokens) if (text.includes(t)) hit += 1
    score += Math.min(0.45, (hit / Math.min(tokens.size, 4)) * 0.45)
  }
  return Math.min(1, score)
}

// Mock 检索也能感知二三级标签：按需懒加载标签快照，避免首屏加载 300KB JSON
let mockTopics = null
let mockTopicsPromise = null
let mockTopicTitleIndex = null

async function ensureMockTopics() {
  if (mockTopics) return mockTopics
  if (!mockTopicsPromise) {
    mockTopicsPromise = import('../../data/bookTopics.json')
      .then((m) => (mockTopics = m.default || m))
      .catch(() => (mockTopics = {}))
  }
  return mockTopicsPromise
}

function tagSetOf(book, topics) {
  if (!topics) return []
  let entry = topics[String(book.id)]
  if (entry && entry.title && entry.title !== book.title) entry = null
  if (!entry) {
    if (!mockTopicTitleIndex) {
      mockTopicTitleIndex = new Map()
      for (const [key, v] of Object.entries(topics)) {
        if (v?.title && !mockTopicTitleIndex.has(v.title)) mockTopicTitleIndex.set(v.title, key)
      }
    }
    const key = mockTopicTitleIndex.get(book.title)
    entry = key ? topics[key] : null
  }
  if (!entry) return []
  return [...new Set([...(entry.s || []), ...(entry.t || [])])]
}

// 0~1：整词/短语命中标签记 1，按 token 部分命中最高 0.85
function topicMatch(book, query, tokens, topics) {
  const tags = tagSetOf(book, topics)
  if (!tags.length) return 0
  const q = String(query || '').toLowerCase()
  let best = 0
  for (const tag of tags) {
    const tg = String(tag).toLowerCase()
    if (!tg) continue
    if (q && (q.includes(tg) || tg.includes(q))) return 1
    let c = 0
    for (const t of tokens) {
      if (t.length >= 2 && (tg.includes(t) || t.includes(tg))) c += 1
    }
    if (c) best = Math.max(best, Math.min(0.85, 0.35 + c * 0.2))
  }
  return best
}

// ────────────────────────── 推荐辅助 ──────────────────────────
function hashJitter(seed) {
  let h = 2166136261
  const s = String(seed)
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return (h >>> 0) % 1000 / 1000
}

function topCategoriesOf(userId, limit = 5) {
  const counts = new Map()
  for (const item of shelfOf(userId)) {
    const book = BOOK_BY_ID.get(item.book_id)
    if (!book) continue
    counts.set(book.category, (counts.get(book.category) || 0) + 1)
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([c]) => c)
}

function recentQueriesOf(userId, limit = 5) {
  const list = state.histories[userId] || []
  return [...list].reverse().slice(0, limit)
}

function profileSummary(user) {
  const info = state.users.find((u) => u.id === user.id)
  return {
    shelf_count: shelfOf(user.id).length,
    top_categories: topCategoriesOf(user.id, 5),
    recent_queries: recentQueriesOf(user.id, 5),
    has_als_profile: Boolean(info.dataset_user_id),
  }
}

function similarBooksOf(book, limit = 6) {
  const pad = (n) => 0.5 + 0.5 * hashJitter(`${book.id}-${n}`)
  return MOCK_BOOKS.filter((b) => b.id !== book.id && b.category === book.category)
    .sort((a, b) => b.weighted_score - a.weighted_score)
    .slice(0, limit)
    .map((b) => ({
      ...toCard(b, { match_score: Math.min(0.99, 0.62 + pad(1) * 0.3), in_shelf: false }),
    }))
}

// ────────────────────────── 14 个接口实现 ──────────────────────────
const mockApi = {
  // 1. GET /api/health
  async health() {
    await wait(80)
    return {
      status: 'ok',
      book_count: MOCK_BOOKS.length,
      vectors_loaded: true,
      vector_count: MOCK_BOOKS.length,
      als_available: true,
      llm_model: 'deepseek-flash（Mock）',
      embedding_model: 'BAAI/bge-large-zh-v1.5（Mock）',
    }
  },

  // 2. GET /api/users
  async users() {
    await wait(90)
    return { users: state.users.map(userInfo) }
  },

  // 3. POST /api/users  (get-or-create)
  async createUser(payload) {
    await wait(140)
    const username = String(payload?.username || '').trim()
    if (!username) throw httpError(422, '昵称不能为空')
    if (username.length > 32) throw httpError(422, '昵称最长 32 个字符')
    const existed = state.users.find((u) => u.username === username)
    if (existed) {
      return { user: userInfo(existed), created: false }
    }
    const user = {
      id: state.nextUserId++,
      dataset_user_id: null,
      username,
      persona: String(payload?.persona || '').trim(),
      liked_tags: '',
      created_at: nowStr(),
    }
    state.users.push(user)
    ensureUserState(user.id)
    persist()
    return { user: userInfo(user), created: true }
  },

  // 4. GET /api/books/categories
  async categories() {
    await wait(80)
    return { categories: clone(MOCK_ANALYTICS.category_distribution).map(({ category, count }) => ({ category, count })) }
  },

  // 5. GET /api/books/recommendations
  async recommendations({ user_id, limit = 12, exclude_ids } = {}) {
    await wait()
    const user = state.users.find((u) => u.id === Number(user_id))
    if (!user) throw httpError(404, `未找到用户 ${user_id}`)
    const size = Math.max(1, Math.min(30, Number(limit) || 12))
    const shelfIds = shelfIdSet(user.id)
    const exclude = parseExclude(exclude_ids)
    const topCats = topCategoriesOf(user.id, 5)
    const queries = recentQueriesOf(user.id, 5)
    const hasAls = Boolean(user.dataset_user_id)
    const hasShelf = shelfIds.size > 0
    const hasQueries = queries.length > 0

    // 冷启动：无 ALS 记录、无书架、无搜索历史
    let strategy = 'als_vector_hybrid'
    if (!hasAls && !hasShelf && !hasQueries) strategy = 'cold_start_popular'
    else if (!hasAls && (hasShelf || hasQueries)) strategy = 'vector_category'
    else if (hasAls && !hasShelf && !hasQueries) strategy = 'als_only'

    const catWeight = new Map()
    topCats.forEach((c, idx) => catWeight.set(c, 1 - idx * 0.14))

    const round = exclude.size ? Math.floor(exclude.size / Math.max(1, size)) + 1 : 1

    const candidates = MOCK_BOOKS.filter((b) => !shelfIds.has(b.id) && !exclude.has(b.id)).map((book) => {
      const base = book.weighted_score / 5
      const catScore = catWeight.get(book.category) || 0
      // ALS 路：近似为 weight + 类目偏好的协同信号
      const alsScore = Math.min(1, 0.55 * base + 0.3 * catScore + 0.15 * hashJitter(`${user.id}-als-${book.id}`))
      // 向量兴趣路：类目 / 搜索词命中
      let vecScore = catScore * 0.7
      for (const q of queries) {
        const toks = tokenize(q)
        if (toks.size) vecScore = Math.max(vecScore, vectorScore(book, toks, [], null))
      }
      // 换一批：让次序稳定地轻微扰动，保证点击后有变化
      const jitter = (hashJitter(`${user.id}-round-${round}-${book.id}`) - 0.5) * (round > 1 ? 0.26 : 0.08)

      let score
      let reason
      if (strategy === 'als_vector_hybrid') {
        score = 0.45 * alsScore + 0.35 * vecScore + 0.12 * catScore + 0.08 * base + jitter
        if (catScore >= 0.86) reason = `你常读「${book.category}」类的书，这本口碑也很稳`
        else if (catScore > 0) reason = '和你的书架口味很接近'
        else reason = '很多口味相近的读者都喜欢'
      } else if (strategy === 'vector_category') {
        score = 0.68 * vecScore + 0.20 * catScore + 0.12 * base + jitter
        reason = catScore > 0 ? `你常读「${book.category}」类的书` : '和你最近搜索的方向很接近'
      } else if (strategy === 'als_only') {
        score = 0.60 * alsScore + 0.25 * catScore + 0.15 * base + jitter
        reason = '和你口味相近的读者也读过它'
      } else {
        // 冷启动：严格按加权分降序，不做扰动
        score = base
        reason = '馆藏里口碑不错的一本'
      }
      return toCard(book, { match_score: Number(Math.max(0.01, Math.min(0.99, score)).toFixed(4)), reason, in_shelf: false })
    })

    candidates.sort((a, b) => b.match_score - a.match_score)
    return {
      user_id: user.id,
      strategy,
      profile_summary: profileSummary(user),
      books: candidates.slice(0, size),
    }
  },

  // 6. GET /api/books/rankings
  async rankings({ type = 'weighted', category = null, limit = 20, user_id = null } = {}) {
    await wait()
    const kind = ['weighted', 'rating', 'popular'].includes(type) ? type : 'weighted'
    const size = Math.max(1, Math.min(100, Number(limit) || 20))
    let list = MOCK_BOOKS.filter((b) => !category || b.category === category)
    if (kind === 'weighted') list = [...list].sort((a, b) => b.weighted_score - a.weighted_score || b.rating_count - a.rating_count)
    else if (kind === 'rating') list = [...list].filter((b) => b.rating_count >= 15).sort((a, b) => b.rating - a.rating || b.rating_count - a.rating_count)
    else list = [...list].sort((a, b) => b.rating_count - a.rating_count || b.rating - a.rating)

    const shelfIds = user_id ? shelfIdSet(Number(user_id)) : new Set()
    return {
      type: kind,
      category: category || null,
      books: list.slice(0, size).map((b) => toCard(b, { in_shelf: shelfIds.has(b.id) })),
    }
  },

  // 7. GET /api/books/analytics
  async analytics() {
    await wait(120)
    return clone(MOCK_ANALYTICS)
  },

  // 8. GET /api/books/search
  async search({ q = '', category = null, min_rating = null, mode = 'hybrid', user_id = null, limit = 20 } = {}) {
    await wait()
    const query = String(q || '').trim()
    const m = mode === 'keyword' ? 'keyword' : 'hybrid'
    const size = Math.max(1, Math.min(50, Number(limit) || 20))
    const tokens = tokenize(query)
    const hintedCats = query ? detectCategories(query) : []
    const hintedAuthor = query ? detectAuthor(query) : null
    const minRating = min_rating === null || min_rating === '' || min_rating === undefined ? null : Number(min_rating)
    const topics = query && m === 'hybrid' ? await ensureMockTopics() : null

    let pool = MOCK_BOOKS.filter((b) => {
      if (category && b.category !== category) return false
      if (minRating !== null && Number.isFinite(minRating) && b.rating < minRating) return false
      return true
    })

    if (!query) {
      // 无关键词：按筛选条件给出加权分排序（不展示无意义的匹配度）
      pool = [...pool]
        .sort((a, b) => b.weighted_score - a.weighted_score)
        .slice(0, size)
        .map((b) => toCard(b, { match_score: null }))
    } else {
      const scored = pool.map((book) => {
        const kw = keywordScore(book, tokens)
        const vec = vectorScore(book, tokens, hintedCats, hintedAuthor)
        const base = book.weighted_score / 5
        let score
        if (m === 'hybrid') {
          const tag = topicMatch(book, query, tokens, topics)
          score = 0.54 * vec + 0.21 * kw + 0.15 * tag + 0.10 * base
          // 整词命中主题标签（如「家族与世代」）时保证排在前面
          if (tag >= 1) score = Math.max(score, 0.7 + 0.1 * base)
        } else {
          score = 0.75 * kw + 0.25 * base
        }
        return { book, score: Math.min(0.99, score) }
      })
      // 关键词模式下只保留真正命中的书；混合模式保留相似度靠前的书
      const filtered = m === 'keyword' ? scored.filter((s) => s.score > 0.3) : scored.filter((s) => s.score > 0.32)
      pool = filtered
        .sort((a, b) => b.score - a.score || b.book.weighted_score - a.book.weighted_score)
        .slice(0, size)
        .map((s, i) =>
          toCard(s.book, {
            match_score: Number(Math.max(0.01, s.score).toFixed(4)),
            reason: i === 0 ? '与你的搜索意图最接近' : null,
          }),
        )
    }

    if (query && user_id) {
      const uid = Number(user_id)
      if (state.users.some((u) => u.id === uid)) {
        ensureUserState(uid)
        const h = state.histories[uid]
        if (h[h.length - 1] !== query) h.push(query)
        if (h.length > 30) h.splice(0, h.length - 30)
        persist()
      }
    }

    return { query, mode_used: m, total: pool.length, books: pool }
  },

  // 9. GET /api/books/{book_id}
  async bookDetail(bookId, { user_id = null } = {}) {
    await wait(140)
    const book = BOOK_BY_ID.get(Number(bookId))
    if (!book) throw httpError(404, `未找到 ID 为 ${bookId} 的图书`)
    const shelfIds = user_id ? shelfIdSet(Number(user_id)) : new Set()
    return {
      book: {
        ...toCard(book, { in_shelf: shelfIds.has(book.id) }),
        edition_title: `${book.title}（馆藏版）`,
        version_count: 1 + (book.id % 3),
        description_type: '书目简介',
        provider: 'NeoDB',
      },
      reviews: reviewsOf(book.id).slice(0, 5).map((r) => ({
        id: r.id,
        star: r.star,
        vote_count: r.vote_count,
        review_date: r.review_date,
        comment: r.comment,
      })),
      similar_books: similarBooksOf(book, 6).map((s) => ({ ...s, in_shelf: shelfIds.has(s.id) })),
    }
  },

  // 10. GET /api/shelf
  async shelf({ user_id } = {}) {
    await wait(120)
    const uid = Number(user_id)
    const user = state.users.find((u) => u.id === uid)
    if (!user) throw httpError(404, `未找到用户 ${user_id}`)
    const items = shelfOf(uid)
      .map((item) => {
        const book = BOOK_BY_ID.get(item.book_id)
        if (!book) return null
        return {
          book_id: item.book_id,
          source: item.source,
          added_at: item.added_at,
          book: toCard(book, { in_shelf: true }),
        }
      })
      .filter(Boolean)
      .sort((a, b) => (a.added_at < b.added_at ? 1 : -1))
    return { user_id: uid, total: items.length, items }
  },

  // 11. POST /api/shelf（幂等）
  async addToShelf({ user_id, book_id, source = 'manual' } = {}) {
    await wait(140)
    const uid = Number(user_id)
    const bid = Number(book_id)
    const user = state.users.find((u) => u.id === uid)
    if (!user) throw httpError(404, `未找到用户 ${user_id}`)
    const book = BOOK_BY_ID.get(bid)
    if (!book) throw httpError(404, `未找到图书 ${book_id}`)
    const shelf = shelfOf(uid)
    const exists = shelf.some((s) => s.book_id === bid)
    if (exists) {
      return { action: 'already_exists', user_id: uid, book_id: bid, title: book.title }
    }
    shelf.unshift({
      book_id: bid,
      source: ['seed', 'manual', 'agent'].includes(source) ? source : 'manual',
      added_at: nowStr(),
    })
    persist()
    return { action: 'added', user_id: uid, book_id: bid, title: book.title }
  },

  // 12. DELETE /api/shelf/{book_id}
  async removeFromShelf(bookId, { user_id } = {}) {
    await wait(120)
    const uid = Number(user_id)
    const bid = Number(bookId)
    const user = state.users.find((u) => u.id === uid)
    if (!user) throw httpError(404, `未找到用户 ${user_id}`)
    const shelf = shelfOf(uid)
    const idx = shelf.findIndex((s) => s.book_id === bid)
    if (idx >= 0) {
      shelf.splice(idx, 1)
      persist()
    }
    return { deleted: true, user_id: uid, book_id: bid }
  },

  // 13. GET /api/chat/history
  async chatHistory({ user_id, session_id } = {}) {
    await wait(100)
    const uid = Number(user_id)
    const sid = session_id || defaultSessionId(uid)
    const messages = (state.chats[sid] || []).map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content,
      metadata: m.metadata,
      created_at: m.created_at,
    }))
    return { user_id: uid, session_id: sid, messages: clone(messages) }
  },

  // 14. POST /api/chat
  async chat(payload) {
    await wait(420)
    const userId = Number(payload?.user_id)
    const user = state.users.find((u) => u.id === userId)
    if (!user) throw httpError(404, `未找到用户 ${payload?.user_id}`)
    const message = String(payload?.message || '').trim()
    if (!message) throw httpError(422, '消息内容不能为空')
    const useProfile = payload?.use_profile !== false
    const sessionId = payload?.session_id || defaultSessionId(userId)
    const usedProfile = Boolean(useProfile)

    if (!state.chats[sessionId]) state.chats[sessionId] = []
    const history = state.chats[sessionId]

    // 上一轮推荐编号映射：优先请求体，其次会话里最近一条带 recommended_books 的 assistant 消息
    let lastRecommended = Array.isArray(payload?.last_recommended_books) ? payload.last_recommended_books : null
    if (!lastRecommended || !lastRecommended.length) {
      for (let i = history.length - 1; i >= 0; i--) {
        const recs = history[i].metadata?.recommended_books
        if (history[i].role === 'assistant' && Array.isArray(recs) && recs.length) {
          lastRecommended = recs.map((r) => ({ index: r.index, id: r.id, title: r.title }))
          break
        }
      }
    }

    const pushMessage = (role, content, metadata = {}) => {
      const msg = {
        id: state.nextMessageId++,
        role,
        content,
        metadata,
        created_at: nowStr(),
      }
      history.push(msg)
      persist()
      return msg
    }

    pushMessage('user', message, {})

    // ── 场景 C：把第 N 本 / 收藏《xxx》加到书架 ──
    const shelfIntent = /(加入|加到|放进|放到|收藏|收一下|添加).*(书架)|把第\s*[一二三四五1-5]\s*本|加到我的?书架/.test(message)
    if (shelfIntent) {
      let target = null
      const cnNum = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5 }
      const mIdx = message.match(/第\s*([一二两三四五1-5])\s*本/)
      if (mIdx && lastRecommended?.length) {
        const idx = cnNum[mIdx[1]]
        target = lastRecommended.find((r) => Number(r.index) === idx) || null
      }
      if (!target) {
        const mTitle = message.match(/[《「"“]([^》」"”]+)[》」"”]/)
        if (mTitle) {
          const title = mTitle[1]
          const hit = MOCK_BOOKS.find((b) => b.title.includes(title) || title.includes(b.title))
          if (hit) target = { index: 0, id: hit.id, title: hit.title }
          else if (lastRecommended?.length) {
            const listed = lastRecommended.find((r) => String(r.title).includes(title))
            if (listed) target = listed
          }
        }
      }
      if (!target) {
        const reply = lastRecommended?.length
          ? `我没太确定你想收藏哪一本～上一轮推荐的编号是：${lastRecommended.map((r) => `${r.index}.《${r.title}》`).join('，')}。可以说“把第 2 本加到书架”或直接说书名。`
          : '上一轮还没有推荐书单哦，先告诉我你想读什么方向，我推荐几本后再帮你加入书架。'
        const ask = null
        pushMessage('assistant', reply, { ask_user: ask, recommended_books: [], shelf_updated: [], tool_trace: [], used_profile: usedProfile })
        return {
          session_id: sessionId,
          reply,
          ask_user: ask,
          recommended_books: [],
          shelf_updated: [],
          tool_trace: [],
          used_profile: usedProfile,
        }
      }
      const book = BOOK_BY_ID.get(Number(target.id))
      const wasInShelf = shelfIdSet(userId).has(Number(target.id))
      if (book) {
        const shelf = shelfOf(userId)
        if (!wasInShelf) {
          shelf.unshift({ book_id: book.id, source: 'agent', added_at: nowStr() })
        }
      }
      const action = wasInShelf ? 'already_exists' : 'added'
      const shelfUpdated = book ? [{ book_id: book.id, title: book.title, action }] : []
      const toolTrace = book
        ? [{ tool: 'add_to_shelf', args: { book_id: book.id }, summary: `已将《${book.title}》加入用户书架 (${action})` }]
        : []
      const reply = book
        ? action === 'added'
          ? `已经帮你把《${book.title}》加入书架啦！回到首页看看，推荐会跟着更新。`
          : `《${book.title}》已经在你的书架里啦，不用重复添加～`
        : '这本书暂时不在馆藏里，换个书名试试？'
      pushMessage('assistant', reply, {
        ask_user: null,
        recommended_books: [],
        shelf_updated: shelfUpdated,
        tool_trace: toolTrace,
        used_profile: usedProfile,
      })
      return {
        session_id: sessionId,
        reply,
        ask_user: null,
        recommended_books: [],
        shelf_updated: shelfUpdated,
        tool_trace: toolTrace,
        used_profile: usedProfile,
      }
    }

    // ── 识别意图 ──
    const explicitCats = detectCategories(message)
    const explicitAuthor = detectAuthor(message)
    const wantsProfile = /适合我|为我|根据我|懂我|猜我/.test(message)
    const vagueRe =
      /(最近|今天|现在)?.*(想|要)?看(点|些|本)?(有意思|随便|好看|不错)?的?书|^(随便|都行|你看着办|不知道(看|读)?(什么|啥)?)|推荐(几本|一些|点)(书|吧)?$/
    const vague = !explicitCats.length && !explicitAuthor && !wantsProfile && vagueRe.test(message)

    if (vague) {
      // ── 场景 A：需求模糊 → ask_user 选项卡片 ──
      const options = ['烧脑推理小说', '实用编程入门', '深度中国文学', '轻松绘本随笔']
      const askUser = { question: '你现在更想读哪个方向？', options }
      const reply = useProfile
        ? '想看点有意思的书没问题！我先确认一下你此刻更想读哪个方向：'
        : '好的～为了推荐得更准，先确认一下你今天更想读哪个方向：'
      const toolTrace = [{ tool: 'ask_user', args: { question: askUser.question, options }, summary: '发起偏好追问卡片' }]
      pushMessage('assistant', reply, {
        ask_user: askUser,
        recommended_books: [],
        shelf_updated: [],
        tool_trace: toolTrace,
        used_profile: usedProfile,
      })
      return {
        session_id: sessionId,
        reply,
        ask_user: askUser,
        recommended_books: [],
        shelf_updated: [],
        tool_trace: toolTrace,
        used_profile: usedProfile,
      }
    }

    // ── 场景 B：需求明确 → search_books + get_book_detail → 推荐 ──
    const countMatch = message.match(/([一二两三四五1-5])\s*本/)
    const cnNum = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5 }
    let wantCount = countMatch ? cnNum[countMatch[1]] : 2
    wantCount = Math.max(1, Math.min(5, wantCount))

    let categoryFilter = explicitCats.length ? explicitCats[0] : null
    // 追问卡片点选的回复会带“烧脑推理小说 / 实用编程入门 …”，detectCategories 已能命中
    let pool = MOCK_BOOKS.filter((b) => {
      if (categoryFilter && b.category !== categoryFilter) return false
      if (explicitAuthor && b.author !== explicitAuthor) return false
      return true
    })
    if (!pool.length) pool = [...MOCK_BOOKS]

    // 优先推荐尚未收藏的新书：未收藏候选足够时直接排除已收藏（与 System Prompt 规则一致）
    const ownedNow = shelfIdSet(userId)
    const unowned = pool.filter((b) => !ownedNow.has(b.id))
    const candidates = unowned.length >= wantCount ? unowned : pool

    const tokens = tokenize(message)
    const hintedCats = explicitCats
    const hasTopic = explicitCats.length > 0 || Boolean(explicitAuthor)
    const topCats = topCategoriesOf(userId, 5)

    const scored = candidates.map((book) => {
      let score
      if (!hasTopic) {
        // 没有明确题材（如「推荐适合我的书」）：按加权分排序；开启画像时叠加高频偏好类目
        score = book.weighted_score / 5
        if (useProfile && wantsProfile) {
          const idx = topCats.indexOf(book.category)
          if (idx >= 0) score += 0.18 - idx * 0.03
        }
      } else {
        const kw = keywordScore(book, tokens)
        const vec = vectorScore(book, tokens, hintedCats, explicitAuthor)
        score = 0.65 * vec + 0.25 * kw + 0.1 * (book.weighted_score / 5)
        if (useProfile && wantsProfile) {
          const idx = topCats.indexOf(book.category)
          if (idx >= 0) score += 0.18 - idx * 0.03
        }
      }
      return { book, score }
    })
    scored.sort((a, b) => b.score - a.score || b.book.weighted_score - a.book.weighted_score)
    const picked = scored.slice(0, wantCount).map((s) => s.book)

    const recommended = picked.map((b, i) => {
      const rev = reviewsOf(b.id)[0]
      const snippet = rev ? rev.comment.slice(0, 26).replace(/[，。；、].*$/, '') : '读者口碑不错'
      return {
        index: i + 1,
        ...toCard(b, {
          in_shelf: shelfIdSet(userId).has(b.id),
          match_score: Number((0.93 - i * 0.02).toFixed(4)),
          reason: `读者短评：「${snippet}…」`,
        }),
      }
    })

    const lines = recommended.map((r) => `${r.index}.《${r.title}》——${r.reason.replace(/^读者短评：/, '短评里提到')}`)
    const dirLabel = categoryFilter ? `${categoryFilter}类` : explicitAuthor ? `${explicitAuthor}的` : ''
    const reply = useProfile && wantsProfile
      ? `结合你的书架偏好，我从${dirLabel || '馆藏'}里挑了 ${recommended.length} 本还没读过的：\n${lines.join('\n')}\n想深入了解哪一本可以继续问我；说“把第 2 本加到书架”我就帮你收好。`
      : `给你精选了 ${recommended.length} 本高口碑${dirLabel}好书：\n${lines.join('\n')}\n想深入了解哪一本可以继续问我；说“把第 2 本加到书架”我就帮你收好。`

    const toolTrace = [
      {
        tool: 'search_books',
        args: { query: message.slice(0, 40), category: categoryFilter, top_k: Math.min(10, Math.max(5, wantCount + 3)) },
        summary: `混合检索命中 ${scored.length} 本候选书`,
      },
      ...(picked.length
        ? [
            {
              tool: 'get_book_detail',
              args: { book_id: picked[0].id },
              summary: `核验《${picked[0].title}》简介与 ${reviewsOf(picked[0].id).length} 条高赞读者短评`,
            },
          ]
        : []),
    ]

    pushMessage('assistant', reply, {
      ask_user: null,
      recommended_books: recommended,
      shelf_updated: [],
      tool_trace: toolTrace,
      used_profile: usedProfile,
    })

    return {
      session_id: sessionId,
      reply,
      ask_user: null,
      recommended_books: recommended,
      shelf_updated: [],
      tool_trace: toolTrace,
      used_profile: usedProfile,
    }
  },
}

export default mockApi
