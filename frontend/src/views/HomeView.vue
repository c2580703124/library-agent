<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { RefreshCw, Sparkles, ArrowRight, Search, Flame, TrendingUp, MessageSquareText } from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser } from '@/store/app'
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
const excludedIds = ref([])
const shelfPick = ref(null)

const profile = computed(
  () => rec.value?.profile_summary || { shelf_count: 0, top_categories: [], recent_queries: [], has_als_profile: false },
)
const loaded = computed(() => !!rec.value)
const books = computed(() => rec.value?.books || [])
// 今日书单：优先取书架上最近加入的一本，没有书架时取今天的第一本推荐
const featured = computed(() => shelfPick.value || books.value[0] || null)
const featuredFromShelf = computed(() => !!shelfPick.value)
const gridBooks = computed(() => books.value.filter((b) => b.id !== featured.value?.id))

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
  if (!store.currentUserId) {
    shelfPick.value = null
    return
  }
  try {
    const data = await api.getShelf(store.currentUserId)
    shelfPick.value = data.items?.[0]?.book || null
  } catch {
    shelfPick.value = null
  }
}

let recSeq = 0

async function loadRecommendations({ exclude = [], silent = false } = {}) {
  if (!store.currentUserId) return
  const seq = ++recSeq
  if (silent) refreshing.value = true
  else loading.value = true
  error.value = ''
  try {
    const data = await api.getRecommendations({ user_id: store.currentUserId, limit: 12, exclude_ids: exclude })
    if (seq !== recSeq) return
    rec.value = data
    excludedIds.value = exclude
  } catch (err) {
    if (seq !== recSeq) return
    error.value = friendlyError(err, '推荐加载', '请点下方按钮重新加载')
  } finally {
    if (seq === recSeq) {
      loading.value = false
      refreshing.value = false
    }
  }
}

async function shuffle() {
  if (refreshing.value || loading.value) return
  const currentIds = books.value.map((b) => b.id)
  const nextExclude = [...new Set([...excludedIds.value, ...currentIds])]
  await loadRecommendations({ exclude: nextExclude, silent: true })
  if (!books.value.length) {
    // 候选书都被排过一轮 → 清空 exclude 从头再来
    await loadRecommendations({ exclude: [], silent: true })
  } else if (!error.value) {
    // 轻量反馈：换了一批（顶部已有旋转图标与淡出过渡）
  }
}

function goCategory(category) {
  if (!category) return
  router.push({ path: '/search', query: { category } })
}

onMounted(() => {
  loadCategories()
  loadTodayPick()
  loadRecommendations()
})

watch(
  () => [store.currentUserId, store.recVersion],
  ([uid], old) => {
    if (!uid || !old) return
    excludedIds.value = []
    loadTodayPick()
    loadRecommendations()
  },
)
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
          <div class="mt-4 flex flex-wrap items-center gap-2">
            <RouterLink to="/chat" class="btn-primary h-9 !px-4 text-[13px]">
              <Sparkles class="h-4 w-4" /> 去 AI 导读
            </RouterLink>
            <button
              type="button"
              class="btn-ghost h-9 !px-4 text-[13px]"
              :disabled="refreshing || loading"
              @click="shuffle"
            >
              <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': refreshing }" />
              {{ refreshing ? '换一批中…' : '换一批推荐' }}
            </button>
            <RouterLink
              to="/rankings"
              class="ml-1 inline-flex items-center gap-1 text-caption text-ink-faint underline-offset-4 transition-colors hover:text-brand-700 hover:underline"
            >
              看看馆藏榜单 <ArrowRight class="h-3.5 w-3.5" />
            </RouterLink>
          </div>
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
            近期搜索 <strong class="font-semibold text-ink tabular-nums">{{ loaded ? profile.recent_queries.length : '—' }}</strong> 条
          </span>
        </div>
      </div>

      <!-- 偏好类目 + 近期搜索词（紧凑一行） -->
      <div class="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1.5 border-t border-ink/5 pt-3 text-caption">
        <template v-if="profile.top_categories.length">
          <span class="text-ink-faint">偏好类目</span>
          <span
            v-for="c in profile.top_categories"
            :key="c"
            class="rounded-full bg-brand-50 px-2.5 py-0.5 font-medium text-brand-700"
          >
            {{ c }}
          </span>
        </template>
        <span class="text-ink-faint" :class="profile.top_categories.length ? 'ml-2' : ''">近期搜索</span>
        <template v-if="profile.recent_queries.length">
          <span
            v-for="q in profile.recent_queries"
            :key="q"
            class="inline-flex items-center gap-1 text-ink-soft"
          >
            <Search class="h-3 w-3 text-ink-ghost" />{{ q }}
          </span>
        </template>
        <span v-else class="text-ink-faint">
          {{ loaded ? '还没有搜索记录，去「智能搜索」试试自然语言找书。' : '正在整理你的阅读偏好…' }}
        </span>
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
