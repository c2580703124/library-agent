// 图书筛选实际使用的 25 个主类目（v2.1 数据口径）
// 契约里的一级主类目共 26 个，其中「影视音乐」只出现在非图书记录（VCD/CD）上，
// 2,025 本纯图书里为 0 本，因此筛选面板不再展示它；CATEGORY_THEME 仍保留其配色兜底。
export const ALL_CATEGORIES = [
  '编程',
  '青春文学',
  '推理',
  '投资',
  '中国文学',
  '经典名著',
  '绘本漫画',
  '用户体验设计',
  '文学评论',
  '武侠小说',
  '散文随笔',
  '外国文学',
  '传记回忆录',
  '历史文化',
  '生活方式',
  '旅行纪实',
  '心理学',
  '哲学美学',
  '人际沟通',
  '科普',
  '诗歌',
  '悬疑惊悚',
  '社会文化',
  '家庭教育',
  '经济学',
]

// 首页快捷筛选展示的头部 8 大热门类目
export const FEATURED_CATEGORIES = ALL_CATEGORIES.slice(0, 8)

// 每个类目一套精装书封配色（封面加载失败时的兜底样式，也用于类目标签点缀）
// 保留 26 套（含影视音乐），仅用于配色兜底，不参与筛选
// from/to 为封面渐变两端色，ink 为封面文字色，accent 为书脊/花纹点缀色
export const CATEGORY_THEME = {
  编程: { from: '#1e3a5f', to: '#0f2038', ink: '#e8f1fb', accent: '#5aa9e6', soft: '#e3edf8', text: '#1e4b78' },
  青春文学: { from: '#f39ab0', to: '#e06b8b', ink: '#fff7f9', accent: '#ffd9e2', soft: '#fde8ee', text: '#b33b61' },
  推理: { from: '#2b2d42', to: '#14151f', ink: '#f1e9d2', accent: '#c9822f', soft: '#ece9e2', text: '#4a3a22' },
  投资: { from: '#1f5f4a', to: '#0f3528', ink: '#ecf6ef', accent: '#d9b25f', soft: '#e2f0e9', text: '#1c5a45' },
  中国文学: { from: '#8c2f2f', to: '#5a1a1a', ink: '#f9ead9', accent: '#e0b070', soft: '#f7e4e1', text: '#8c2f2f' },
  经典名著: { from: '#4a3b6b', to: '#2a2042', ink: '#f1eadf', accent: '#d7b46a', soft: '#ebe6f4', text: '#4a3b6b' },
  绘本漫画: { from: '#f6c453', to: '#e89a2b', ink: '#3c2a10', accent: '#fff3cf', soft: '#fcf0d6', text: '#9a6412' },
  用户体验设计: { from: '#2d7d7a', to: '#164a48', ink: '#eaf7f5', accent: '#8fd9d3', soft: '#ddf1ef', text: '#1d6a67' },
  文学评论: { from: '#6b5b4b', to: '#3f352b', ink: '#f6efe4', accent: '#c9a97c', soft: '#efe9e1', text: '#5c4b39' },
  武侠小说: { from: '#3e4a3a', to: '#1e261c', ink: '#f3efdc', accent: '#d2b25c', soft: '#e8ede4', text: '#3e5a3a' },
  散文随笔: { from: '#7a8b6f', to: '#4b5a44', ink: '#f7f5ea', accent: '#e3d7a8', soft: '#ebf0e6', text: '#4f6345' },
  外国文学: { from: '#385a7c', to: '#1d3146', ink: '#eef3f8', accent: '#e2b25c', soft: '#e3ecf5', text: '#2c5478' },
  传记回忆录: { from: '#5d4a3a', to: '#33261c', ink: '#f6eee2', accent: '#d8a35f', soft: '#efe6db', text: '#5d4a3a' },
  历史文化: { from: '#7a4a2a', to: '#4a2a14', ink: '#f8ecd9', accent: '#e0b25c', soft: '#f6e8d8', text: '#7a4a2a' },
  生活方式: { from: '#c97b63', to: '#9a4f3c', ink: '#fff3ec', accent: '#ffd9c9', soft: '#fbe6de', text: '#9a4f3c' },
  旅行纪实: { from: '#2f7f9e', to: '#17506a', ink: '#eef7fb', accent: '#ffd27a', soft: '#dff0f7', text: '#1f6683' },
  心理学: { from: '#5b5f97', to: '#33365e', ink: '#f0f0fa', accent: '#b8bcf0', soft: '#e8e9f6', text: '#4a4e85' },
  哲学美学: { from: '#6a5a45', to: '#3c3226', ink: '#f7f1e4', accent: '#d5b678', soft: '#efe9dd', text: '#5e4f3b' },
  人际沟通: { from: '#b9643f', to: '#86401f', ink: '#fff3ea', accent: '#ffcf9e', soft: '#fbe7db', text: '#9c4c2b' },
  科普: { from: '#2b6a8c', to: '#123a52', ink: '#ebf5fb', accent: '#7fd1f0', soft: '#e0eff7', text: '#1f5a7a' },
  诗歌: { from: '#8a5a7a', to: '#553349', ink: '#fbf0f6', accent: '#f0c4dc', soft: '#f6e8f0', text: '#7a4668' },
  影视音乐: { from: '#3c3c4e', to: '#191924', ink: '#f5f0de', accent: '#e6a94d', soft: '#e9e8ef', text: '#3c3c52' },
  悬疑惊悚: { from: '#2a2a2a', to: '#0c0c0c', ink: '#f3ead7', accent: '#c0392b', soft: '#ece8e4', text: '#3b2a26' },
  社会文化: { from: '#4f6b4f', to: '#2b3f2b', ink: '#f1f5e9', accent: '#cbd57a', soft: '#e8efe2', text: '#3f5c3f' },
  家庭教育: { from: '#b8824a', to: '#845526', ink: '#fff6e8', accent: '#ffddb0', soft: '#f9ecda', text: '#8f5f2c' },
  经济学: { from: '#1f5f6b', to: '#0d353d', ink: '#e9f6f8', accent: '#6fd0d8', soft: '#ddf0f2', text: '#17525d' },
}

export function categoryTheme(category) {
  return (
    CATEGORY_THEME[category] || {
      from: '#3f4a56',
      to: '#1f2730',
      ink: '#f3f1ea',
      accent: '#c9b98f',
      soft: '#ebe9e2',
      text: '#3f4a56',
    }
  )
}

// 推荐策略徽章文案（docs/02：strategy 5 种取值）
export const STRATEGY_META = {
  als_vector_hybrid: { label: 'ALS + 向量三路融合', tone: 'brand' },
  vector_category: { label: '向量 + 类目偏好', tone: 'teal' },
  als_only: { label: 'ALS 协同过滤', tone: 'indigo' },
  category_keyword: { label: '类目与历史偏好', tone: 'amber' },
  cold_start_popular: { label: '冷启动 · 热门加权', tone: 'slate' },
}

// 书架来源徽章（docs/02：source 3 种取值）
export const SHELF_SOURCE_META = {
  seed: { label: '历史收藏', desc: '来自真实历史高分记录', tone: 'brand' },
  manual: { label: '手动收藏', desc: '在页面中手动加入', tone: 'amber' },
  agent: { label: 'AI 助手添加', desc: '在导读舱对话中加入', tone: 'violet' },
}
