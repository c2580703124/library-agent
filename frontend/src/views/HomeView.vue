<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { RefreshCw, Sparkles, ArrowRight, Search, Flame, TrendingUp, MessageSquareText, X, History } from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser, visibleRecentQueries, setSearchHidden } from '@/store/app'
import { FEATURED_CATEGORIES } from '@/utils/category'
import { cleanPersona, friendlyError } from '@/utils/format'
import BookCard from '@/components/BookCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import CategoryPicker from '@/components/CategoryPicker.vue'
import TodayPick from '@/components/TodayPick.vue'

const router = useRouter()
const me = computed(() => currentUser())
const persona = computed(() => cleanPersona(me.value?.persona) || '在馆藏里，找到下一本想读的书。')

const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const rec = ref(null)
const categoryCounts = ref({})
const shelfPick = ref(null)

// Keep only recent book IDs in this tab, scoped to the active reader and data source.
const seenLimit = 120
const seenKey = (uid) => `library-agent.shown-books.${api.USE_MOCK ? 'mock' : 'live'}.${uid}`
let shownIds = []

function readShown(uid) {
  try {
    const ids = JSON.parse(sessionStorage.getItem(seenKey(uid)) || '[]')
    return Array.isArray(ids) ? ids.filter((id) => Number.isSafeInteger(id) && id > 0).slice(-seenLimit) : []
  } catch {
    return []
  }
}

function rememberShown(uid, previous, rows) {
  shownIds = [...new Set([...previous, ...rows.map((book) => book.id)])].slice(-seenLimit)
  try {
    sessionStorage.setItem(seenKey(uid), JSON.stringify(shownIds))
  } catch {
    // In-memory rotation still works if browser storage is unavailable.
  }
}

const searchText = ref('')
let requestId = 0

const profile = computed(
  () => rec.value?.profile_summary || { shelf_count: 0, top_categories: [], recent_queries: [], has_als_profile: false },
)
const loaded = computed(() => !!rec.value)
const books = computed(() => rec.value?.books || [])
// 今日书单：优先取书架上最近加入的一本，没有书架时取今天的第一本推荐
const featured = computed(() => shelfPick.value || books.value[0] || null)
const featuredFromShelf = computed(() => !!shelfPick.value)
const gridBooks = computed(() => books.value.filter((b) => b.id !== featured.value?.id))
const recent = computed(() => visibleRecentQueries(store.currentUserId, profile.value.recent_queries))

function search() {
  const q = searchText.value.trim()
  if (q) router.push({ path: '/search', query: { q } })
}

async function loadCategories() {
  try {
    const { categories } = await api.getCategories()
    const map = {}
    for (const c of categories || []) map[c.category] = c.count
    categoryCounts.value = map
  } catch {
    /* 类目书量仅作展示，失败不打断首页 */
  }
}

async function loadTodayPick() {
  const userId = store.currentUserId
  if (!userId) {
    shelfPick.value = null
    return
  }
  try {
    const data = await api.getShelf(userId)
    if (userId !== store.currentUserId) return
    shelfPick.value = data.items?.[0]?.book || null
  } catch {
    if (userId === store.currentUserId) shelfPick.value = null
  }
}

async function loadRecommendations({ silent = false } = {}) {
  const userId = store.currentUserId
  if (!userId) return
  const request = ++requestId
  if (silent) refreshing.value = true
  else loading.value = true
  error.value = ''
  try {
    const getBatch = (ids) => api.getRecommendations({ user_id: userId, limit: 12, exclude_ids: ids })
    let excluded = shownIds
    let data = await getBatch(excluded)
    if (request !== requestId) return
    if (!data.books.length && excluded.length) {
      // Small demo catalogs can run out of books before the rolling window fills.
      excluded = []
      data = await getBatch(excluded)
    }
    if (request !== requestId) return
    rec.value = data
    rememberShown(userId, excluded, data.books)
  } catch (err) {
    if (request !== requestId) return
    error.value = friendlyError(err, '推荐加载', '请点下方按钮重新加载')
  } finally {
    if (request === requestId) {
      loading.value = false
      refreshing.value = false
    }
  }
}

function shuffle() {
  if (refreshing.value || loading.value) return
  return loadRecommendations({ silent: true })
}

function goCategory(category) {
  if (!category) return
  router.push({ path: '/search', query: { category } })
}

onMounted(() => {
  loadCategories()
  loadTodayPick()
  shownIds = readShown(store.currentUserId)
  loadRecommendations()
})

// switchUser bumps recVersion once the new reader's shelf has been loaded.
watch(() => store.currentUserId, (uid) => {
  requestId++
  rec.value = null
  shelfPick.value = null
  searchText.value = ''
  loading.value = true
  shownIds = readShown(uid)
})
watch(() => store.recVersion, () => {
  loadTodayPick()
  loadRecommendations()
})
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 轻量欢迎区（替代原深绿大横幅） -->
    <section class="relative overflow-hidden rounded-2xl bg-paper-card p-5 pl-6 shadow-card ring-1 ring-ink/5 sm:p-6 sm:pl-7">
      <span class="pointer-events-none absolute inset-y-0 left-0 w-1.5 bg-brand-700" />
      <div class="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-start sm:justify-between sm:gap-x-8 sm:gap-y-4">
        <div class="min-w-0 sm:flex-1">
          <p class="eyebrow">拾页 · 智能图书馆</p>
          <h1 class="mt-1.5 text-balance font-serif text-[22px] font-bold leading-tight tracking-tight text-ink sm:text-[32px]">
            你好，{{ me?.username || '读者' }}，今天想读点什么？
          </h1>
          <p class="mt-2 max-w-xl text-sub leading-relaxed text-ink-soft">
            {{ persona }}
          </p>
        </div>

        <!-- 阅读速览：三个数字收成一行胶囊 -->
        <div class="flex flex-wrap items-center gap-1.5">
          <span class="inline-flex items-center gap-1.5 rounded-full border border-ink/10 bg-paper-soft px-3 py-1.5 text-caption text-ink-faint">
            藏书 <strong class="font-semibold text-ink tabular-nums">{{ loaded ? profile.shelf_count : '—' }}</strong>
          </span>
          <span class="inline-flex items-center gap-1.5 rounded-full border border-ink/10 bg-paper-soft px-3 py-1.5 text-caption text-ink-faint">
            偏好 <strong class="font-semibold text-ink tabular-nums">{{ loaded ? profile.top_categories.length : '—' }}</strong> 类
          </span>
          <span class="inline-flex items-center gap-1.5 rounded-full border border-ink/10 bg-paper-soft px-3 py-1.5 text-caption text-ink-faint">
            近期搜索 <strong class="font-semibold text-ink tabular-nums">{{ loaded ? recent.length : '—' }}</strong> 条
          </span>
        </div>
      </div>

      <div class="mt-5 flex flex-col gap-3 md:flex-row md:items-center">
        <form
          role="search"
          aria-label="首页智能搜索"
          class="flex min-w-0 flex-1 items-center gap-2 rounded-2xl border border-brand-700/25 bg-paper-card p-1.5 pl-3 shadow-sm transition focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-100 sm:pl-4"
          @submit.prevent="search"
        >
          <Search aria-hidden="true" class="h-[18px] w-[18px] shrink-0 text-brand-600" />
          <label class="relative min-w-0 flex-1">
            <input
              v-model="searchText"
              type="search"
              enterkeyhint="search"
              autocomplete="off"
              aria-label="书名、作者或阅读需求"
              class="h-10 w-full bg-transparent text-base text-ink outline-none sm:text-sm"
            />
            <span v-if="!searchText" aria-hidden="true" class="pointer-events-none absolute inset-0 flex items-center text-sub text-ink-faint sm:text-sm">
              <span class="sm:hidden">想读什么？</span>
              <span class="hidden sm:inline">搜书名、作者，或描述你想读什么</span>
            </span>
          </label>
          <button type="submit" class="btn-primary h-10 shrink-0 !px-3 disabled:!opacity-75 sm:!px-5" :disabled="!searchText.trim()">
            智能搜索
          </button>
        </form>
        <div class="flex shrink-0 flex-wrap items-center gap-3">
          <RouterLink to="/chat" class="btn-ghost !border-brand-100 !bg-brand-50 !px-3 !text-brand-700 md:h-12">
            <Sparkles class="h-4 w-4" /> AI 导读
          </RouterLink>
          <button type="button" class="inline-flex h-9 items-center gap-1 text-sub text-ink-soft hover:text-brand-700 disabled:opacity-50"
                  aria-label="换一批推荐" :disabled="refreshing || loading" @click="shuffle">
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': refreshing }" /> 换一批
          </button>
          <RouterLink to="/rankings" class="inline-flex items-center gap-1 text-sub text-ink-soft hover:text-brand-700">
            馆藏榜单 <ArrowRight class="h-3.5 w-3.5" />
          </RouterLink>
        </div>
      </div>

      <div class="mt-3 flex flex-wrap items-center gap-2 text-sub">
        <span class="inline-flex items-center gap-1.5 text-ink-faint">
          <History aria-hidden="true" class="h-3.5 w-3.5" />近期搜索
        </span>
        <span v-for="q in recent" :key="q" class="inline-flex max-w-full items-center rounded-full bg-paper-soft text-ink-soft">
          <RouterLink
            :to="{ path: '/search', query: { q } }"
            :title="q"
            :aria-label="`重新搜索「${q}」`"
            class="max-w-[16rem] truncate rounded-l-full py-2 pl-3 pr-1 hover:text-brand-700 hover:underline"
          >{{ q }}</RouterLink>
          <button
            type="button"
            :aria-label="`从本浏览器隐藏搜索「${q}」`"
            title="仅在本浏览器隐藏，不影响推荐"
            class="mr-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-ink-faint transition hover:bg-danger-50 hover:text-danger-600"
            @click="setSearchHidden(store.currentUserId, q, true)"
          >
            <X aria-hidden="true" class="h-3.5 w-3.5" />
          </button>
        </span>
        <span v-if="!recent.length" class="text-ink-faint">
          {{ loaded ? '暂无可显示的搜索记录' : '正在整理你的阅读偏好…' }}
        </span>
      </div>
      <div v-if="profile.top_categories.length" class="mt-3 flex flex-wrap items-center gap-2 border-t border-ink/5 pt-3 text-caption">
        <span class="text-ink-faint">偏好类目</span>
        <button
          v-for="c in profile.top_categories" :key="c" type="button"
          class="rounded-full bg-brand-50 px-2.5 py-1 font-medium text-brand-700 hover:bg-brand-100"
          @click="goCategory(c)"
        >{{ c }}</button>
      </div>
    </section>

    <!-- 类目入口：8 个热门胶囊 + 全部类目弹出面板 -->
    <section class="mt-5 flex flex-wrap items-center gap-2">
      <span class="mr-1 hidden items-center gap-1 text-caption font-medium text-ink-soft sm:inline-flex">
        <Flame class="h-4 w-4 text-amber-500" /> 热门类目
      </span>
      <button
        v-for="c in FEATURED_CATEGORIES"
        :key="c"
        type="button"
        class="inline-flex h-9 items-center gap-1.5 rounded-full border border-ink/10 bg-paper-card/80 px-3.5 text-caption font-medium text-ink-soft transition duration-150 ease-smooth hover:border-brand-300 hover:text-brand-700"
        @click="goCategory(c)"
      >
        {{ c }}
        <span class="text-micro text-ink-faint tabular-nums">{{ categoryCounts[c] ?? '' }}</span>
      </button>
      <CategoryPicker
        class="ml-auto"
        :model-value="''"
        :counts="categoryCounts"
        placeholder="全部类目"
        aria-label="全部类目"
        @update:model-value="goCategory"
      />
    </section>

    <!-- 今日书单：推荐流前的一张编辑大卡，打破纯网格的单调 -->
    <section v-if="loaded && featured" class="mt-7">
      <div class="mb-3 flex flex-wrap items-end justify-between gap-2">
        <div>
          <p class="eyebrow">编辑精选</p>
          <h2 class="section-title mt-0.5">今日书单</h2>
        </div>
        <span class="hidden text-caption text-ink-faint sm:inline">
          {{ featuredFromShelf ? '来自你最近收藏的一本书' : '为你翻开今天的第一本书' }}
        </span>
      </div>
      <TodayPick :book="featured" :from-shelf="featuredFromShelf" />
    </section>

    <!-- 推荐流 -->
    <section class="mt-7">
      <div class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 class="section-title">为你推荐</h2>
          <p v-if="rec" class="mt-1.5 text-caption text-ink-faint tabular-nums">
            {{
              profile.shelf_count === 0 && profile.recent_queries.length === 0
                ? '先从馆藏里口碑最好的书开始；收藏几本或搜几次，推荐会越来越懂你。'
                : `根据你的书架与最近搜索，为你挑了 ${books.length} 本。`
            }}
          </p>
        </div>
        <button
          type="button"
          class="btn-ghost h-9 !px-3.5 text-[13px]"
          :disabled="refreshing || loading"
          @click="shuffle"
        >
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': refreshing }" />
          {{ refreshing ? '换一批中…' : '换一批' }}
        </button>
      </div>

      <!-- 加载骨架 -->
      <div v-if="loading" class="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true">
        <SkeletonCard v-for="n in 6" :key="n" />
      </div>

      <!-- 错误 -->
      <div v-else-if="error" class="card mt-5 flex flex-col items-center gap-3 px-6 py-12 text-center">
        <p class="text-sm text-ink-soft">{{ error }}</p>
        <button type="button" class="btn-primary" @click="loadRecommendations()">重新加载推荐</button>
      </div>

      <!-- 空 -->
      <div v-else-if="!books.length" class="card mt-5">
        <EmptyState
          :icon="Search"
          title="暂时没有新的推荐了"
          desc="馆藏里的好书都逛过一轮啦。可以先去书架删掉几本已读，或去智能搜索按类目找书。"
        >
          <button type="button" class="btn-primary" @click="shuffle">重新推荐一轮</button>
        </EmptyState>
      </div>

      <!-- 图书网格：换一批时淡出，新卡片 30ms 间隔依次淡入 -->
      <div
        v-else
        class="mt-5 grid grid-cols-1 gap-4 transition-opacity duration-150 ease-smooth sm:grid-cols-2 xl:grid-cols-3"
        :class="refreshing ? 'pointer-events-none opacity-50' : 'opacity-100'"
        :aria-busy="refreshing"
      >
        <BookCard
          v-for="(b, i) in gridBooks"
          :key="b.id"
          :book="b"
          :eager="i < 4"
          class="animate-card-in"
          :style="{ animationDelay: `${Math.min(i, 11) * 32}ms` }"
        />
      </div>
    </section>

    <!-- 底部双入口 -->
    <section class="mt-10 grid gap-4 md:grid-cols-2">
      <RouterLink to="/rankings" class="card card-hover group flex items-center gap-4 p-4">
        <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-amber-100 text-amber-600">
          <TrendingUp class="h-5 w-5" />
        </span>
        <span class="min-w-0 flex-1">
          <span class="block font-serif text-[15px] font-bold text-ink">热门榜单</span>
          <span class="mt-0.5 block text-sub leading-relaxed text-ink-soft">
            看看大家都在读什么：综合口碑榜、高分榜与热度榜。
          </span>
        </span>
        <ArrowRight class="h-5 w-5 shrink-0 text-ink-ghost transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-brand-700" />
      </RouterLink>

      <RouterLink to="/chat" class="card card-hover group flex items-center gap-4 p-4">
        <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
          <MessageSquareText class="h-5 w-5" />
        </span>
        <span class="min-w-0 flex-1">
          <span class="block font-serif text-[15px] font-bold text-ink">AI 导读</span>
          <span class="mt-0.5 block text-sub leading-relaxed text-ink-soft">
            不知道读什么？告诉 AI 导读员你的心情或偏好，让它帮你挑书、找书、加入书架。
          </span>
        </span>
        <ArrowRight class="h-5 w-5 shrink-0 text-ink-ghost transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-brand-700" />
      </RouterLink>
    </section>
  </div>
</template>
