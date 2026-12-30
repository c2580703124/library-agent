<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Search,
  Sparkles,
  X,
  AlertCircle,
  BookOpenText,
  RotateCcw,
  Clock,
  Compass,
  ArrowUpRight,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, setSearchHidden, visibleRecentQueries } from '@/store/app'
import { ALL_CATEGORIES } from '@/utils/category'
import { friendlyError } from '@/utils/format'
import { loadBookTopics, topicsOf, getTopicIndex } from '@/utils/topics'
import BookCard from '@/components/BookCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import CategoryPicker from '@/components/CategoryPicker.vue'

const route = useRoute()
const router = useRouter()

const q = ref('')
const mode = ref('hybrid')
const category = ref('')
const minRating = ref('')
const result = ref({ loading: false, error: '', data: null })

// 搜索个性化：聚焦时展示最近搜过 / 常逛主题 / 常读类目
const searchWrapRef = ref(null)
const inputRef = ref(null)
const panelOpen = ref(false)
const recentQueries = ref([])
const visibleRecent = computed(() => visibleRecentQueries(store.currentUserId, recentQueries.value))
const frequentTopics = ref([])
const frequentCategories = ref([])
const topicData = ref(null)

const examples = [
  '适合零基础的 Python 入门书',
  '反转震撼的推理小说',
  '想读点中国现当代文学',
  '轻松治愈的绘本漫画',
  '帮我理解投资与财富',
]
const ratingOptions = [
  { value: '', label: '不限最低星级' },
  { value: '3.0', label: '3.0 星及以上' },
  { value: '3.5', label: '3.5 星及以上' },
  { value: '4.0', label: '4.0 星及以上' },
  { value: '4.5', label: '4.5 星及以上' },
]

// 命中高亮词：查询词 + 查询里出现的类目词（如「推理」）
const searchTerms = computed(() => {
  const query = (result.value.data?.query || q.value || '').trim()
  if (!query) return ''
  const cats = ALL_CATEGORIES.filter((c) => query.includes(c))
  return [query, ...cats].join(' ')
})

// 已选筛选条件（可点掉的 chips）
const activeFilters = computed(() => {
  const list = []
  if (category.value) list.push({ key: 'category', label: `类目：${category.value}` })
  if (minRating.value) list.push({ key: 'rating', label: `最低 ${minRating.value} ★` })
  return list
})

// 无结果时：按查询词匹配相近的一级类目 / 二三级主题，不够时用常逛主题补齐
const similarTopics = computed(() => {
  if (!result.value.data || result.value.data.books.length) return []
  const query = String(result.value.data.query || '').trim()
  const list = []
  const seen = new Set()
  const push = (label, type) => {
    const key = `${type}:${label}`
    if (!label || seen.has(key)) return
    seen.add(key)
    list.push({ label, type })
  }

  if (query) {
    const tokens = [query, ...query.split(/[\s,，。、/]+/)]
      .map((t) => t.trim())
      .filter((t) => t.length >= 2)
    for (const cat of ALL_CATEGORIES) {
      if (tokens.some((t) => cat.includes(t) || t.includes(cat))) push(cat, 'category')
    }
    const index = getTopicIndex(topicData.value)
    const scored = []
    for (const [topic, count] of index) {
      let s = 0
      for (const t of tokens) {
        if (topic === t) s += 8
        else if (topic.includes(t)) s += 4 + t.length * 0.2
        else if (t.includes(topic) && topic.length >= 2) s += 2
      }
      if (s > 0) scored.push([topic, s + Math.min(1.5, Math.log2(1 + count) * 0.25)])
    }
    scored.sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'zh'))
    for (const [topic] of scored.slice(0, 8)) push(topic, 'topic')
  }

  if (list.length < 6) {
    for (const t of frequentTopics.value) {
      if (list.length >= 6) break
      push(t.name, 'topic')
    }
  }
  return list.slice(0, 8)
})


const profile = ref(null)

async function loadPersonal() {
  const uid = store.currentUserId
  if (!uid) return
  try {
    const rec = await api.getRecommendations({ user_id: uid, limit: 1 })
    if (uid !== store.currentUserId) return
    profile.value = rec.profile_summary || null
    recentQueries.value = (profile.value?.recent_queries || []).slice(0, 6)
  } catch {
    profile.value = null
  }

  try {
    const [data, shelfRes] = await Promise.all([loadBookTopics(), api.getShelf(uid)])
    if (uid !== store.currentUserId) return
    topicData.value = data
    const items = shelfRes.items || []

    // 常逛主题：书架藏书二三级标签的词频（排除释义过宽的标签）
    const topicFreq = new Map()
    for (const it of items) {
      for (const tag of topicsOf(it.book, data)) {
        if (tag.length < 2) continue
        topicFreq.set(tag, (topicFreq.get(tag) || 0) + 1)
      }
    }
    frequentTopics.value = [...topicFreq.entries()]
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'zh'))
      .slice(0, 10)
      .map(([name, count]) => ({ name, count }))

    // 常读类目：优先用画像里的偏好类目，没有时按书架类目计数兜底
    const topFromProfile = profile.value?.top_categories || []
    if (topFromProfile.length) {
      frequentCategories.value = topFromProfile.slice(0, 5)
    } else {
      const catFreq = new Map()
      for (const it of items) {
        const c = it.book?.category
        if (c) catFreq.set(c, (catFreq.get(c) || 0) + 1)
      }
      frequentCategories.value = [...catFreq.entries()]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 5)
        .map(([name]) => name)
    }
  } catch {
    /* 主题画像加载失败时只保留最近搜索 */
  }
}

function closePanel() {
  panelOpen.value = false
  inputRef.value?.blur()
}

function applyPersonalQuery(text) {
  q.value = text
  category.value = ''
  closePanel()
  submit()
}

function applyCategory(cat) {
  category.value = cat
  closePanel()
  submit()
}

async function runSearch({ syncUrl = false } = {}) {
  const userId = store.currentUserId
  const queryText = q.value.trim()
  result.value = { loading: true, error: '', data: null }
  try {
    const data = await api.searchBooks({
      q: queryText,
      category: category.value || null,
      min_rating: minRating.value === '' ? null : Number(minRating.value),
      mode: mode.value,
      user_id: userId,
      limit: 24,
    })
    setSearchHidden(userId, queryText, false)
    if (userId !== store.currentUserId) return
    result.value = { loading: false, error: '', data }
    if (queryText) {
      recentQueries.value = [queryText, ...recentQueries.value.filter((x) => x !== queryText)].slice(0, 6)
    }
  } catch (err) {
    result.value = { loading: false, error: friendlyError(err, '检索', '请换个关键词或稍后再试'), data: null }
  }
  if (syncUrl) {
    const query = {}
    if (q.value.trim()) query.q = q.value.trim()
    if (category.value) query.category = category.value
    router.replace({ path: '/search', query })
  }
}

function submit() {
  panelOpen.value = false
  inputRef.value?.blur()
  runSearch({ syncUrl: true })
}

function pickExample(text) {
  q.value = text
  submit()
}

function resetFilters() {
  q.value = ''
  category.value = ''
  minRating.value = ''
  mode.value = 'hybrid'
  submit()
}

function removeFilter(key) {
  if (key === 'category') category.value = ''
  if (key === 'rating') minRating.value = ''
  submit()
}

// 从首页类目胶囊 / 首页类目面板跳转过来：/search?category=编程
function applyRouteQuery() {
  const rq = typeof route.query.q === 'string' ? route.query.q : ''
  const rc = typeof route.query.category === 'string' ? route.query.category : ''
  q.value = rq
  category.value = rc
  runSearch()
}

function onDocMouseDown(e) {
  if (!panelOpen.value) return
  if (searchWrapRef.value && !searchWrapRef.value.contains(e.target)) panelOpen.value = false
}

onMounted(() => {
  applyRouteQuery()
  loadPersonal()
  document.addEventListener('mousedown', onDocMouseDown)
})
onBeforeUnmount(() => document.removeEventListener('mousedown', onDocMouseDown))

watch(() => store.currentUserId, () => {
  recentQueries.value = []
  frequentTopics.value = []
  frequentCategories.value = []
  result.value.loading = false
})

watch(
  () => [store.currentUserId, store.shelfVersion],
  () => loadPersonal(),
)

watch(
  () => [route.query.q, route.query.category],
  ([nq, nc]) => {
    const rq = typeof nq === 'string' ? nq : ''
    const rc = typeof nc === 'string' ? nc : ''
    if (route.path !== '/search') return
    if (rq === q.value && rc === category.value) return
    q.value = rq
    category.value = rc
    runSearch()
  },
)
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 标题 -->
    <div class="text-center">
      <p class="eyebrow">找书 · 一句话也行</p>
      <h1 class="page-title">智能搜索</h1>
      <p class="mx-auto mt-2 max-w-2xl text-sub leading-relaxed text-ink-soft">
        可以搜书名、作者，也可以直接描述你想读什么，比如「适合零基础的 Python 入门书」。
        搜过的词会记在「最近搜索」里，让首页推荐更懂你。
      </p>
    </div>

    <!-- 搜索主视觉：药丸大搜索框 + 聚焦时的个性化面板 -->
    <section class="mt-6">
      <div ref="searchWrapRef" class="relative mx-auto w-full max-w-2xl">
        <form class="relative" @submit.prevent="submit">
          <Search class="pointer-events-none absolute left-5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-faint" />
          <input
            ref="inputRef"
            v-model="q"
            type="text"
            class="h-14 w-full rounded-full border border-ink/10 bg-paper-card pl-12 pr-[4.8rem] text-[14.5px] text-ink shadow-card outline-none transition duration-200 ease-smooth placeholder:text-ink-ghost focus:border-brand-400 focus:shadow-[0_0_0_4px_rgba(47,126,109,0.14)] sm:pr-[7rem]"
            placeholder="输入书名、作者，或描述你想读什么…"
            aria-label="搜索关键词"
            autocomplete="off"
            @focus="panelOpen = true"
            @keydown.esc="closePanel"
          />
          <button
            v-if="q"
            type="button"
            class="absolute right-[4.5rem] top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-full text-ink-faint transition duration-150 hover:bg-ink/5 hover:text-ink sm:right-[6.6rem]"
            aria-label="清空关键词"
            @click="q = ''"
          >
            <X class="h-4 w-4" />
          </button>
          <button
            type="submit"
            class="absolute right-1.5 top-1/2 inline-flex h-11 -translate-y-1/2 items-center gap-1.5 rounded-full bg-brand-700 px-4 text-sm font-medium text-white shadow-sm transition duration-150 ease-smooth hover:bg-brand-800 active:scale-[0.98] sm:px-5"
            aria-label="搜索"
          >
            <Search class="h-4 w-4" />
            <span class="hidden sm:inline">搜索</span>
          </button>
        </form>

        <!-- 搜索个性化面板 -->
        <Transition
          enter-active-class="transition duration-150 ease-out"
          enter-from-class="opacity-0 -translate-y-1"
          enter-to-class="opacity-100 translate-y-0"
          leave-active-class="transition duration-100 ease-in"
          leave-from-class="opacity-100 translate-y-0"
          leave-to-class="opacity-0 -translate-y-1"
        >
          <div
            v-if="panelOpen"
            class="absolute inset-x-0 top-[calc(100%+0.65rem)] z-40 rounded-2xl border border-ink/5 bg-paper-card p-4 text-left shadow-lift"
            role="dialog"
            aria-label="搜索建议"
          >
            <div class="space-y-4">
              <section>
                <div class="flex items-center justify-between gap-3">
                  <p class="inline-flex items-center gap-1.5 text-caption font-semibold text-ink">
                    <Clock class="h-3.5 w-3.5 text-amber-600" /> 最近搜过
                  </p>
                  <span class="text-micro text-ink-faint">按 Esc 收起</span>
                </div>
                <div class="mt-2 flex flex-wrap gap-1.5">
                  <button
                    v-for="r in visibleRecent"
                    :key="r"
                    type="button"
                    class="chip h-7 !px-2.5 hover:border-brand-300 hover:text-brand-700"
                    @click="applyPersonalQuery(r)"
                  >
                    {{ r }}
                  </button>
                  <span v-if="!visibleRecent.length" class="text-caption text-ink-faint">
                    暂无可显示的搜索记录
                  </span>
                </div>
              </section>

              <section>
                <p class="inline-flex items-center gap-1.5 text-caption font-semibold text-ink">
                  <Compass class="h-3.5 w-3.5 text-amber-600" /> 常逛主题
                  <span class="font-normal text-ink-faint">· 来自你的书架</span>
                </p>
                <div class="mt-2 flex flex-wrap gap-1.5">
                  <button
                    v-for="t in frequentTopics"
                    :key="t.name"
                    type="button"
                    class="chip h-7 !px-2.5 hover:border-amber-400 hover:text-amber-600"
                    @click="applyPersonalQuery(t.name)"
                  >
                    {{ t.name }}
                    <span class="text-micro text-ink-faint tabular-nums">{{ t.count }}</span>
                  </button>
                  <span v-if="!frequentTopics.length" class="text-caption text-ink-faint">
                    收藏几本喜欢的书后，这里会出现你常看的主题。
                  </span>
                </div>
              </section>

              <section v-if="frequentCategories.length">
                <p class="inline-flex items-center gap-1.5 text-caption font-semibold text-ink">
                  <BookOpenText class="h-3.5 w-3.5 text-amber-600" /> 常读类目
                </p>
                <div class="mt-2 flex flex-wrap gap-1.5">
                  <button
                    v-for="c in frequentCategories"
                    :key="c"
                    type="button"
                    class="chip h-7 !px-2.5 hover:border-brand-300 hover:text-brand-700"
                    @click="applyCategory(c)"
                  >
                    {{ c }}
                  </button>
                </div>
              </section>
            </div>
          </div>
        </Transition>
      </div>

      <!-- 模式 + 类目 + 最低星级 -->
      <div class="mx-auto mt-4 flex max-w-2xl flex-wrap items-center justify-center gap-2">
        <div class="flex items-center gap-1 rounded-full bg-paper-soft p-1 ring-1 ring-ink/5">
          <button
            type="button"
            class="flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-caption font-medium transition-all duration-150"
            :class="mode === 'hybrid' ? 'bg-paper-card text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            :aria-pressed="mode === 'hybrid'"
            @click="mode = 'hybrid'; submit()"
          >
            <Sparkles class="h-3.5 w-3.5" /> 智能匹配
          </button>
          <button
            type="button"
            class="flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-caption font-medium transition-all duration-150"
            :class="mode === 'keyword' ? 'bg-paper-card text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            :aria-pressed="mode === 'keyword'"
            @click="mode = 'keyword'; submit()"
          >
            <BookOpenText class="h-3.5 w-3.5" /> 仅按关键词
          </button>
        </div>

        <CategoryPicker v-model="category" aria-label="按类目筛选" @update:model-value="submit" />

        <select
          v-model="minRating"
          class="h-9 rounded-full border border-ink/10 bg-paper-card/80 px-3.5 text-caption font-medium text-ink-soft outline-none transition duration-150 hover:border-brand-300 focus:border-brand-400"
          aria-label="最低星级"
          @change="submit"
        >
          <option v-for="o in ratingOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
        </select>

        <button
          v-if="q || category || minRating || mode !== 'hybrid'"
          type="button"
          class="btn-icon h-9 w-9 border border-ink/10 bg-paper-card/80"
          title="清空筛选条件"
          aria-label="清空筛选条件"
          @click="resetFilters"
        >
          <RotateCcw class="h-3.5 w-3.5" />
        </button>
      </div>

      <!-- 已选条件（可点掉） -->
      <div v-if="activeFilters.length" class="mt-3 flex flex-wrap items-center justify-center gap-1.5">
        <span class="text-caption text-ink-faint">已选条件</span>
        <button
          v-for="f in activeFilters"
          :key="f.key"
          type="button"
          class="inline-flex h-7 items-center gap-1 rounded-full bg-brand-50 px-2.5 text-caption font-medium text-brand-800 transition duration-150 hover:bg-brand-100"
          :aria-label="`移除条件 ${f.label}`"
          @click="removeFilter(f.key)"
        >
          {{ f.label }}
          <X class="h-3 w-3" />
        </button>
      </div>

      <!-- 大家常搜 -->
      <div class="mt-4 flex flex-wrap items-center justify-center gap-1.5">
        <span class="text-caption text-ink-faint">大家常搜</span>
        <button
          v-for="ex in examples"
          :key="ex"
          type="button"
          class="chip h-8 hover:border-brand-300 hover:text-brand-700"
          @click="pickExample(ex)"
        >
          {{ ex }}
        </button>
      </div>
    </section>

    <!-- 结果区 -->
    <section class="mt-8">
      <div class="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 class="section-title">检索结果</h2>
          <p class="mt-1 text-caption text-ink-faint">
            <template v-if="result.data">
              <template v-if="result.data.query">关键词「{{ result.data.query }}」 · </template>
              <template v-if="category">类目「{{ category }}」 · </template>
              <template v-if="minRating">最低 {{ minRating }} ★ · </template>
              命中 <span class="font-semibold text-ink tabular-nums">{{ result.data.total }}</span> 本
              <span class="ml-1.5 rounded-full bg-paper-soft px-2 py-0.5 text-micro text-ink-soft ring-1 ring-ink/5">
                {{ result.data.mode_used === 'hybrid' ? '智能匹配' : '关键词匹配' }}
              </span>
            </template>
            <template v-else>输入关键词或直接点选上方示例开始检索。</template>
          </p>
        </div>
      </div>

      <div v-if="result.loading" class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true">
        <SkeletonCard v-for="n in 6" :key="n" />
      </div>

      <div v-else-if="result.error" class="card mt-4 flex flex-col items-center gap-3 px-6 py-12 text-center">
        <AlertCircle class="h-6 w-6 text-danger-500" />
        <p class="text-sm text-ink-soft">{{ result.error }}</p>
        <button type="button" class="btn-primary" @click="runSearch()">重新搜索</button>
      </div>

      <!-- 无结果：不只给空状态，推荐相近主题 -->
      <div v-else-if="result.data && !result.data.books.length" class="card mt-4 px-6 py-10 text-center">
        <span class="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-amber-100/70 text-amber-600">
          <Search class="h-5 w-5" />
        </span>
        <h3 class="mt-4 font-serif text-[18px] font-bold text-ink">没有找到完全匹配的书</h3>
        <p class="mx-auto mt-1.5 max-w-md text-sub leading-relaxed text-ink-soft">
          换个说法可能会更宽泛一些，或者从下面这些相近的主题开始逛。
        </p>

        <div v-if="similarTopics.length" class="mt-5">
          <p class="text-caption text-ink-faint">也许你会想看看这些主题</p>
          <div class="mt-2.5 flex flex-wrap items-center justify-center gap-2">
            <button
              v-for="s in similarTopics"
              :key="`${s.type}-${s.label}`"
              type="button"
              class="inline-flex h-8 items-center gap-1.5 rounded-full border border-amber-200 bg-amber-100/40 px-3 text-caption font-medium text-ink-soft transition duration-150 ease-smooth hover:-translate-y-0.5 hover:border-amber-400 hover:text-amber-600"
              :title="s.type === 'category' ? '按这个类目看看' : `搜搜「${s.label}」`"
              @click="s.type === 'category' ? applyCategory(s.label) : applyPersonalQuery(s.label)"
            >
              <Compass class="h-3.5 w-3.5 text-amber-600" />
              {{ s.label }}
              <ArrowUpRight class="h-3 w-3 opacity-50" />
            </button>
          </div>
        </div>

        <div class="mt-6 flex flex-wrap items-center justify-center gap-2">
          <button type="button" class="btn-ghost" @click="resetFilters">
            <RotateCcw class="h-4 w-4" /> 清空条件重新开始
          </button>
          <RouterLink to="/chat" class="btn-primary">
            <Sparkles class="h-4 w-4" /> 让 AI 导读帮我找
          </RouterLink>
        </div>
      </div>

      <div v-else-if="result.data" class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <BookCard
          v-for="(b, i) in result.data.books"
          :key="`${b.id}-${i}`"
          :book="b"
          :highlight="searchTerms"
          :eager="i < 4"
          class="animate-card-in"
          :style="{ animationDelay: `${Math.min(i, 11) * 28}ms` }"
        />
      </div>
    </section>
  </div>
</template>
