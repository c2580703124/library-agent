<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { RefreshCw, Sparkles, ArrowRight, BookMarked, Search, Flame, TrendingUp, MessageSquareText } from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser, showToast } from '@/store/app'
import { ALL_CATEGORIES, FEATURED_CATEGORIES, STRATEGY_META } from '@/utils/category'
import BookCard from '@/components/BookCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import EmptyState from '@/components/EmptyState.vue'

const router = useRouter()
const me = computed(() => currentUser())

const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const rec = ref(null)
const categoryCounts = ref({})
const excludedIds = ref([])

const strategyMeta = computed(
  () => STRATEGY_META[rec.value?.strategy] || { label: rec.value?.strategy || '推荐中', tone: 'brand' },
)
const profile = computed(
  () => rec.value?.profile_summary || { shelf_count: 0, top_categories: [], recent_queries: [], has_als_profile: false },
)
const loaded = computed(() => !!rec.value)
const books = computed(() => rec.value?.books || [])

const strategyTone = {
  brand: 'border-brand-200 bg-brand-50 text-brand-700',
  teal: 'border-teal-200 bg-teal-50 text-teal-700',
  indigo: 'border-indigo-200 bg-indigo-50 text-indigo-700',
  amber: 'border-amber-200 bg-amber-100/70 text-amber-600',
  slate: 'border-ink/10 bg-ink/5 text-ink-soft',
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

async function loadRecommendations({ exclude = [], silent = false } = {}) {
  if (!store.currentUserId) return
  if (silent) refreshing.value = true
  else loading.value = true
  error.value = ''
  try {
    const data = await api.getRecommendations({ user_id: store.currentUserId, limit: 12, exclude_ids: exclude })
    rec.value = data
    excludedIds.value = exclude
  } catch (err) {
    error.value = err?.message || '推荐加载失败'
  } finally {
    loading.value = false
    refreshing.value = false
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
    showToast('已重新为你推荐一轮', 'info')
  } else if (!error.value) {
    showToast('已换一批推荐', 'success')
  }
}

function goCategory(category) {
  if (!category) return
  router.push({ path: '/search', query: { category } })
}

onMounted(() => {
  loadCategories()
  loadRecommendations()
})

watch(
  () => [store.currentUserId, store.recVersion],
  ([uid], old) => {
    if (!uid || !old) return
    excludedIds.value = []
    loadRecommendations()
  },
)
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- Hero -->
    <section class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-800 via-brand-700 to-brand-600 text-white shadow-lift">
      <div class="pointer-events-none absolute -right-24 -top-28 h-80 w-80 rounded-full bg-amber-400/20 blur-2xl" />
      <div class="pointer-events-none absolute -bottom-32 left-1/3 h-72 w-72 rounded-full bg-white/10 blur-2xl" />
      <div class="pointer-events-none absolute inset-y-0 right-0 hidden w-1/2 bg-[radial-gradient(circle_at_70%_30%,rgba(255,255,255,0.12),transparent_60%)] lg:block" />

      <div class="relative grid gap-8 px-6 py-8 sm:px-10 sm:py-10 lg:grid-cols-[1.45fr_1fr] lg:items-center">
        <div>
          <p class="eyebrow !text-brand-200">AI 智能图书馆 · 三路融合推荐</p>
          <h1 class="mt-2 text-balance font-serif text-[26px] font-bold leading-tight sm:text-[34px]">
            你好，{{ me?.username || '读者' }}，今天想读点什么？
          </h1>
          <p class="mt-3 max-w-xl text-sm leading-relaxed text-brand-100/90">
            {{ me?.persona || '在 2,025 本馆藏中，让离线 ALS 协同过滤与在线语义向量一起，帮你找到下一本书。' }}
          </p>

          <div v-if="profile.top_categories.length || me?.liked_tags" class="mt-4 flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] text-brand-100/70">偏好类目</span>
            <span
              v-for="c in profile.top_categories"
              :key="c"
              class="rounded-full border border-white/20 bg-white/10 px-2.5 py-0.5 text-[12px] font-medium text-white"
            >
              {{ c }}
            </span>
          </div>

          <div class="mt-6 flex flex-wrap items-center gap-3">
            <RouterLink to="/chat" class="btn bg-white !px-4 text-brand-800 shadow-sm hover:bg-brand-50">
              <Sparkles class="h-4 w-4" /> 去 AI 导读舱
            </RouterLink>
            <button
              type="button"
              class="btn border border-white/25 bg-white/10 !px-4 text-white hover:bg-white/20"
              :disabled="refreshing || loading"
              @click="shuffle"
            >
              <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': refreshing }" />
              {{ refreshing ? '换一批中…' : '换一批推荐' }}
            </button>
            <RouterLink to="/rankings" class="hidden items-center gap-1 text-[13px] text-brand-100 underline-offset-4 hover:underline sm:inline-flex">
              看看馆藏榜单 <ArrowRight class="h-3.5 w-3.5" />
            </RouterLink>
          </div>
        </div>

        <!-- 右侧：画像速览玻璃卡 -->
        <div class="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-sm sm:p-5">
          <div class="grid grid-cols-3 gap-3 text-center">
            <div>
              <p class="font-serif text-2xl font-bold tabular-nums">{{ loaded ? profile.shelf_count : '—' }}</p>
              <p class="mt-0.5 text-[11px] text-brand-100/80">书架藏书</p>
            </div>
            <div class="border-x border-white/15">
              <p class="font-serif text-2xl font-bold tabular-nums">{{ loaded ? profile.top_categories.length : '—' }}</p>
              <p class="mt-0.5 text-[11px] text-brand-100/80">偏好类目</p>
            </div>
            <div>
              <p class="font-serif text-2xl font-bold tabular-nums">{{ loaded ? profile.recent_queries.length : '—' }}</p>
              <p class="mt-0.5 text-[11px] text-brand-100/80">近期搜索</p>
            </div>
          </div>
          <div class="mt-4 border-t border-white/15 pt-3">
            <p class="text-[11px] text-brand-100/80">近期搜索词</p>
            <div class="mt-1.5 flex flex-wrap gap-1.5">
              <template v-if="profile.recent_queries.length">
                <span
                  v-for="q in profile.recent_queries"
                  :key="q"
                  class="inline-flex items-center gap-1 rounded-full bg-white/10 px-2.5 py-0.5 text-[12px] text-white/90"
                >
                  <Search class="h-3 w-3 opacity-70" />{{ q }}
                </span>
              </template>
              <span v-else class="text-[12px] text-brand-100/70">
                {{ loaded ? '还没有搜索记录，去「智能搜索」试试自然语言找书。' : '正在读取你的画像…' }}
              </span>
            </div>
          </div>
          <p class="mt-3 flex items-start gap-1.5 text-[11px] leading-relaxed text-brand-100/70">
            <BookMarked class="mt-0.5 h-3.5 w-3.5 shrink-0" />
            推荐由 PySpark ALS 离线预测 + 在线向量 / 类目三路融合得出，加入或移除书架后会实时重算。
          </p>
        </div>
      </div>
    </section>

    <!-- 类目快捷入口 -->
    <section class="mt-6 flex flex-wrap items-center gap-2">
      <span class="mr-1 hidden items-center gap-1 text-[13px] font-medium text-ink-soft sm:inline-flex">
        <Flame class="h-4 w-4 text-amber-500" /> 热门类目
      </span>
      <button
        v-for="c in FEATURED_CATEGORIES"
        :key="c"
        type="button"
        class="chip hover:border-brand-300 hover:text-brand-700"
        @click="goCategory(c)"
      >
        {{ c }}
        <span class="text-[10px] text-ink-faint tabular-nums">{{ categoryCounts[c] ?? '' }}</span>
      </button>
      <select
        class="input ml-auto !w-auto max-w-[168px] !py-1.5 text-[12px]"
        aria-label="全部 26 类"
        :value="''"
        @change="goCategory($event.target.value)"
      >
        <option value="" disabled>全部 26 类…</option>
        <option v-for="c in ALL_CATEGORIES" :key="c" :value="c">{{ c }}（{{ categoryCounts[c] ?? 0 }} 本）</option>
      </select>
    </section>

    <!-- 推荐流 -->
    <section class="mt-7">
      <div class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 class="section-title">为你融合推荐</h2>
          <div class="mt-1.5 flex flex-wrap items-center gap-2 text-[12px] text-ink-faint">
            <span
              class="inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium"
              :class="strategyTone[strategyMeta.tone]"
            >
              <TrendingUp class="h-3 w-3" /> {{ strategyMeta.label }}
            </span>
            <span v-if="rec" class="tabular-nums">
              共 {{ books.length }} 本候选 · {{ profile.has_als_profile ? '已关联真实用户历史' : '新用户（无 ALS 历史）' }}
            </span>
          </div>
        </div>
        <button
          type="button"
          class="btn-ghost !px-3.5"
          :disabled="refreshing || loading"
          @click="shuffle"
        >
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': refreshing }" />
          {{ refreshing ? '换一批中…' : '换一批' }}
        </button>
      </div>

      <!-- 加载骨架 -->
      <div v-if="loading" class="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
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

      <!-- 图书网格 -->
      <div v-else class="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <BookCard v-for="b in books" :key="b.id" :book="b" />
      </div>
    </section>

    <!-- 底部双入口 -->
    <section class="mt-10 grid gap-4 md:grid-cols-2">
      <RouterLink
        to="/rankings"
        class="card card-hover group flex items-center gap-4 p-5"
      >
        <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-amber-100 text-amber-600">
          <TrendingUp class="h-6 w-6" />
        </span>
        <span class="min-w-0 flex-1">
          <span class="block font-serif text-base font-bold text-ink">榜单与 PySpark 分析看板</span>
          <span class="mt-1 block text-[13px] leading-relaxed text-ink-soft">
            三大榜单 + ALS 真实 RMSE / MAE 评估指标、26 类目分布与出版年代趋势。
          </span>
        </span>
        <ArrowRight class="h-5 w-5 shrink-0 text-ink-faint transition-transform group-hover:translate-x-1 group-hover:text-brand-700" />
      </RouterLink>

      <RouterLink
        to="/chat"
        class="card card-hover group flex items-center gap-4 p-5"
      >
        <span class="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-brand-50 text-brand-700">
          <MessageSquareText class="h-6 w-6" />
        </span>
        <span class="min-w-0 flex-1">
          <span class="block font-serif text-base font-bold text-ink">AI 导读舱</span>
          <span class="mt-1 block text-[13px] leading-relaxed text-ink-soft">
            需求模糊时先追问，再检索并读真实短评；说一句“把第二本加到书架”就能直接收书。
          </span>
        </span>
        <ArrowRight class="h-5 w-5 shrink-0 text-ink-faint transition-transform group-hover:translate-x-1 group-hover:text-brand-700" />
      </RouterLink>
    </section>
  </div>
</template>
