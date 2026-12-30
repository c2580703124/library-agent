// 二三级标签快照（2025 本书，按需懒加载）的共享读取工具
let dataPromise = null
let dataCache = null
let titleIndex = null
let topicIndexCache = null

export function loadBookTopics() {
  if (dataCache) return Promise.resolve(dataCache)
  if (!dataPromise) {
    dataPromise = import('@/data/bookTopics.json')
      .then((m) => {
        dataCache = m.default || m
        return dataCache
      })
      .catch(() => {
        dataPromise = null
        return {}
      })
  }
  return dataPromise
}

// 按 work_id 精确匹配；Mock 模式 / id 口径不一致时按书名兜底
export function findBookTopics(data, book) {
  if (!data || !book) return null
  const direct = data[String(book.id)]
  if (direct && (!direct.title || direct.title === book.title)) return direct
  if (!titleIndex) {
    titleIndex = new Map()
    for (const [key, entry] of Object.entries(data)) {
      if (entry?.title && !titleIndex.has(entry.title)) titleIndex.set(entry.title, key)
    }
  }
  const key = titleIndex.get(book.title)
  return key ? data[key] : null
}

// 合并二级标准主题 + 三级细标签（去重）
export function topicsOf(book, data) {
  const t = findBookTopics(data, book)
  if (!t) return []
  return [...new Set([...(t.s || []), ...(t.t || [])].filter(Boolean))]
}

// 全库主题索引：topic -> 书量（用于搜索无结果时找相近主题）
export function getTopicIndex(data) {
  if (topicIndexCache) return topicIndexCache
  const map = new Map()
  if (data) {
    for (const entry of Object.values(data)) {
      const tags = new Set([...(entry?.s || []), ...(entry?.t || [])].filter(Boolean))
      for (const tag of tags) map.set(tag, (map.get(tag) || 0) + 1)
    }
  }
  topicIndexCache = map
  return map
}
