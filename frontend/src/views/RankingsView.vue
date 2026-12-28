<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import {
  Trophy,
  Star,
  Flame,
  Database,
  Users,
  MessageSquareText,
  Gauge,
  RefreshCw,
  AlertCircle,
  BarChart3,
  Layers,
  Clock,
  Award,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store } from '@/store/app'
import { ALL_CATEGORIES, categoryTheme } from '@/utils/category'
import BookCard from '@/components/BookCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import EmptyState from '@/components/EmptyState.vue'

// ────────────── 榜单 ──────────────
const tabs = [
  { key: 'weighted', label: '贝叶斯加权榜', icon: Trophy },
  { key: 'rating', label: '高分榜', icon: Star },
  { key: 'popular', label: '热度榜', icon: Flame },
]
const activeTab = ref('weighted')
const category = ref('')
const ranking = ref({ loading: true, error: '', books: [] })

async function loadRankings() {
  ranking.value = { loading: true, error: '', books: [] }
  try {
    const data = await api.getRankings({
      type: activeTab.value,
      category: category.value || null,
      limit: 18,
      user_id: store.currentUserId,
    })
    ranking.value = { loading: false, error: '', books: data.books || [] }
  } catch (err) {
    ranking.value = { loading: false, error: err?.message || '榜单加载失败', books: [] }
  }
}

onMounted(loadRankings)
watch([activeTab, category, () => store.currentUserId], loadRankings)

// ────────────── PySpark 分析看板 ──────────────
const analytics = ref({ loading: true, error: '', data: null })

async function loadAnalytics() {
  analytics.value = { loading: true, error: '', data: null }
  try {
    const data = await api.getAnalytics()
    analytics.value = { loading: false, error: '', data }
  } catch (err) {
    analytics.value = { loading: false, error: err?.message || '分析数据加载失败', data: null }
  }
}

onMounted(loadAnalytics)

const a = computed(() => analytics.value.data)
const cats = computed(() => (a.value?.category_distribution || []).slice(0, 12))
const catsMax = computed(() => Math.max(1, ...cats.value.map((c) => c.count)))
const ratingDist = computed(() => a.value?.rating_distribution || [])
const ratingMax = computed(() => Math.max(1, ...ratingDist.value.map((r) => r.count)))
const authors = computed(() => (a.value?.top_authors || []).slice(0, 10))
const authorsMax = computed(() => Math.max(1, ...authors.value.map((x) => x.book_count)))
const decades = computed(() => a.value?.publish_year_trend || [])
const decadesMax = computed(() => Math.max(1, ...decades.value.map((d) => d.count)))

const ratingBarTone = ['bg-amber-500', 'bg-amber-400', 'bg-amber-400/80', 'bg-amber-400/60', 'bg-amber-400/40']

function fmtInt(n) {
  const num = Number(n)
  return Number.isFinite(num) ? num.toLocaleString('zh-CN') : '—'
}
function percentOf(value, max) {
  return `${Math.max(4, Math.round((Number(value) / max) * 100))}%`
}
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 标题 -->
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">排行榜 · PySpark 离线分析</p>
        <h1 class="mt-1 font-serif text-2xl font-bold tracking-tight text-ink sm:text-3xl">馆藏榜单与 Spark 分析看板</h1>
        <p class="mt-2 max-w-2xl text-[13px] leading-relaxed text-ink-soft">
          榜单由离线预计算的贝叶斯加权星级与真实评分热度排序；看板展示 PySpark MLlib ALS 的真实训练评估指标与馆藏分布。
        </p>
      </div>
      <RouterLink to="/search" class="btn-ghost">
        去搜索更多书
      </RouterLink>
    </div>

    <!-- 榜单 -->
    <section class="card mt-6 p-4 sm:p-5">
      <div class="flex flex-wrap items-center gap-2">
        <div class="flex flex-wrap items-center gap-1 rounded-xl bg-ink/5 p-1">
          <button
            v-for="t in tabs"
            :key="t.key"
            type="button"
            class="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] font-medium transition-all"
            :class="activeTab === t.key ? 'bg-white text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            @click="activeTab = t.key"
          >
            <component :is="t.icon" class="h-3.5 w-3.5" />
            {{ t.label }}
          </button>
        </div>

        <select v-model="category" class="input ml-auto !w-auto max-w-[180px] !py-2 text-[13px]" aria-label="按类目筛选">
          <option value="">全部 26 类目</option>
          <option v-for="c in ALL_CATEGORIES" :key="c" :value="c">{{ c }}</option>
        </select>
      </div>

      <p class="mt-2.5 text-[12px] leading-relaxed text-ink-faint">
        <template v-if="activeTab === 'weighted'">按 PySpark 贝叶斯加权星级降序（兼顾评分与评分数，避免 1 人打 5 星冲榜）。</template>
        <template v-else-if="activeTab === 'rating'">按原始均星降序，仅保留评分数 ≥ 15 的图书，过滤冷门噪音。</template>
        <template v-else>按真实评分数（热度）降序，均星作为次序参考。</template>
        <span v-if="category"> 当前类目：{{ category }}。</span>
      </p>

      <div v-if="ranking.loading" class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <SkeletonCard v-for="n in 6" :key="n" />
      </div>

      <div v-else-if="ranking.error" class="mt-4 flex flex-col items-center gap-3 rounded-2xl border border-dashed border-ink/10 px-6 py-10 text-center">
        <AlertCircle class="h-6 w-6 text-danger-500" />
        <p class="text-sm text-ink-soft">{{ ranking.error }}</p>
        <button type="button" class="btn-primary" @click="loadRankings">重新加载榜单</button>
      </div>

      <EmptyState
        v-else-if="!ranking.books.length"
        :icon="Trophy"
        class="mt-2"
        title="这个类目暂时没有上榜图书"
        desc="换一个类目，或切换到其他榜单试试。"
      />

      <div v-else class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <BookCard v-for="b in ranking.books" :key="b.id" :book="b" :show-reason="false" show-weighted />
      </div>
    </section>

    <!-- PySpark 看板 -->
    <section class="mt-9">
      <div class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 class="section-title">PySpark 离线大数据与 ALS 模型评估</h2>
          <p class="mt-1.5 text-[13px] text-ink-soft">
            由 <code class="rounded bg-ink/5 px-1.5 py-0.5 text-[12px]">data/spark_analytics.json</code> 原样提供，
            <span v-if="a"> 引擎：{{ a.engine }} · 生成于 {{ String(a.generated_at || '').replace('T', ' ') }}</span>
          </p>
        </div>
        <button type="button" class="btn-ghost !px-3.5" :disabled="analytics.loading" @click="loadAnalytics">
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': analytics.loading }" /> 刷新看板
        </button>
      </div>

      <!-- 加载中 -->
      <div v-if="analytics.loading" class="mt-4 space-y-4">
        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div v-for="n in 4" :key="n" class="card h-[104px] animate-pulse p-5" />
        </div>
        <div class="card h-56 animate-pulse" />
        <div class="grid gap-4 lg:grid-cols-2">
          <div v-for="n in 4" :key="n" class="card h-64 animate-pulse" />
        </div>
      </div>

      <!-- 加载失败 -->
      <div v-else-if="analytics.error" class="card mt-4 flex flex-col items-center gap-3 px-6 py-12 text-center">
        <span class="flex h-12 w-12 items-center justify-center rounded-2xl bg-danger-50 text-danger-500">
          <AlertCircle class="h-6 w-6" />
        </span>
        <p class="text-sm text-ink-soft">{{ analytics.error }}</p>
        <p class="max-w-lg text-[12px] leading-relaxed text-ink-faint">
          若使用真实后端，请确认 A 已运行离线脚本生成 <code class="rounded bg-ink/5 px-1">data/spark_analytics.json</code>；
          或先在 <code class="rounded bg-ink/5 px-1">frontend/.env</code> 中开启 <code class="rounded bg-ink/5 px-1">VITE_USE_MOCK=true</code>。
        </p>
        <button type="button" class="btn-primary" @click="loadAnalytics">重试</button>
      </div>

      <template v-else-if="a">
        <!-- 指标卡 -->
        <div class="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div class="card p-4 sm:p-5">
            <div class="flex items-center gap-2 text-ink-faint">
              <Database class="h-4 w-4 text-brand-600" />
              <span class="text-[12px] font-medium">纯图书馆藏</span>
            </div>
            <p class="mt-2 font-serif text-[26px] font-bold leading-none text-ink tabular-nums">{{ fmtInt(a.pure_book_count) }}</p>
            <p class="mt-2 text-[11.5px] text-ink-faint">
              原始 {{ fmtInt(a.total_works) }} 部作品，剔除 {{ a.excluded_non_book_count }} 条期刊 / 音像
            </p>
          </div>
          <div class="card p-4 sm:p-5">
            <div class="flex items-center gap-2 text-ink-faint">
              <Star class="h-4 w-4 text-amber-500" />
              <span class="text-[12px] font-medium">真实评分记录</span>
            </div>
            <p class="mt-2 font-serif text-[26px] font-bold leading-none text-ink tabular-nums">{{ fmtInt(a.total_ratings) }}</p>
            <p class="mt-2 text-[11.5px] text-ink-faint">
              训练集 {{ fmtInt(a.train_ratings) }} · 测试集 {{ fmtInt(a.test_ratings) }}
            </p>
          </div>
          <div class="card p-4 sm:p-5">
            <div class="flex items-center gap-2 text-ink-faint">
              <Users class="h-4 w-4 text-brand-600" />
              <span class="text-[12px] font-medium">评分用户</span>
            </div>
            <p class="mt-2 font-serif text-[26px] font-bold leading-none text-ink tabular-nums">{{ fmtInt(a.total_users) }}</p>
            <p class="mt-2 text-[11.5px] text-ink-faint">全部有训练集评分记录的真实用户</p>
          </div>
          <div class="card p-4 sm:p-5">
            <div class="flex items-center gap-2 text-ink-faint">
              <MessageSquareText class="h-4 w-4 text-brand-600" />
              <span class="text-[12px] font-medium">真实读者短评</span>
            </div>
            <p class="mt-2 font-serif text-[26px] font-bold leading-none text-ink tabular-nums">{{ fmtInt(a.total_reviews) }}</p>
            <p class="mt-2 text-[11.5px] text-ink-faint">详情页按点赞数降序展示 Top-5，并供 Agent 核验</p>
          </div>
        </div>

        <!-- ALS 评估高亮卡 -->
        <div class="relative mt-4 overflow-hidden rounded-3xl bg-gradient-to-br from-brand-900 via-brand-800 to-brand-700 p-5 text-white shadow-lift sm:p-7">
          <div class="pointer-events-none absolute -right-16 -top-20 h-64 w-64 rounded-full bg-amber-400/20 blur-2xl" />
          <div class="relative flex flex-wrap items-start justify-between gap-4">
            <div>
              <p class="eyebrow !text-brand-200">PySpark MLlib ALS · 显式反馈协同过滤</p>
              <h3 class="mt-1.5 font-serif text-xl font-bold sm:text-2xl">ALS 模型评估</h3>
              <p class="mt-1.5 max-w-xl text-[12.5px] leading-relaxed text-brand-100/85">
                在 {{ fmtInt(a.train_ratings) }} 条训练评分上训练，于 {{ fmtInt(a.test_ratings) }} 条留出测试评分上评估（cold start 采用 {{ a.als_metrics?.cold_start_strategy || 'drop' }}，实际评估
                {{ fmtInt(a.als_metrics?.evaluated_test_rows) }} 行）。评分区间为 1.0 ~ 5.0 星，RMSE / MAE 越小越准。
              </p>
            </div>
            <span class="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-[11.5px] text-brand-100">
              全球均星 {{ Number(a.global_avg_rating).toFixed(2) }} ★ · 贝叶斯 m = {{ a.bayesian_min_votes_m }}
            </span>
          </div>

          <div class="relative mt-5 grid gap-3 sm:grid-cols-3">
            <div class="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-sm">
              <div class="flex items-center gap-1.5 text-[12px] text-brand-100/80">
                <Gauge class="h-3.5 w-3.5" /> RMSE（均方根误差）
              </div>
              <p class="mt-1.5 font-serif text-4xl font-bold leading-none tabular-nums">{{ a.als_metrics?.rmse?.toFixed(4) ?? '—' }}</p>
              <p class="mt-2 text-[11.5px] text-brand-100/70">预测星级与真实星级的均方根误差</p>
            </div>
            <div class="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-sm">
              <div class="flex items-center gap-1.5 text-[12px] text-brand-100/80">
                <Gauge class="h-3.5 w-3.5" /> MAE（平均绝对误差）
              </div>
              <p class="mt-1.5 font-serif text-4xl font-bold leading-none tabular-nums">{{ a.als_metrics?.mae?.toFixed(4) ?? '—' }}</p>
              <p class="mt-2 text-[11.5px] text-brand-100/70">平均每次预测偏离真实评分约 {{ a.als_metrics?.mae?.toFixed(2) }} 星</p>
            </div>
            <div class="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-sm">
              <div class="flex items-center gap-1.5 text-[12px] text-brand-100/80">
                <Layers class="h-3.5 w-3.5" /> 有效评估行数
              </div>
              <p class="mt-1.5 font-serif text-4xl font-bold leading-none tabular-nums">{{ fmtInt(a.als_metrics?.evaluated_test_rows) }}</p>
              <p class="mt-2 text-[11.5px] text-brand-100/70">剔除测试集中冷启动用户 / 图书后的评估样本</p>
            </div>
          </div>

          <div class="relative mt-4 flex flex-wrap gap-2 text-[12px]">
            <span class="rounded-full bg-white/10 px-3 py-1 text-brand-50/90">rank = {{ a.als_metrics?.rank }}</span>
            <span class="rounded-full bg-white/10 px-3 py-1 text-brand-50/90">maxIter = {{ a.als_metrics?.max_iter }}</span>
            <span class="rounded-full bg-white/10 px-3 py-1 text-brand-50/90">regParam = {{ a.als_metrics?.reg_param }}</span>
            <span class="rounded-full bg-white/10 px-3 py-1 text-brand-50/90">coldStartStrategy = {{ a.als_metrics?.cold_start_strategy }}</span>
            <span class="rounded-full bg-white/10 px-3 py-1 text-brand-50/90">nonnegative = true</span>
          </div>
        </div>

        <!-- 分布图表 -->
        <div class="mt-4 grid gap-4 lg:grid-cols-2">
          <!-- 类目分布 -->
          <div class="card p-5">
            <div class="flex items-center justify-between gap-2">
              <h4 class="flex items-center gap-1.5 font-serif text-base font-bold text-ink">
                <BarChart3 class="h-4 w-4 text-brand-600" /> 类目图书分布
              </h4>
              <span class="chip !py-0.5 !text-[11px]">Top 12 / 共 26 类</span>
            </div>
            <ul class="mt-4 space-y-2.5">
              <li v-for="c in cats" :key="c.category" class="flex items-center gap-2.5 text-[12.5px]">
                <span class="w-20 shrink-0 truncate text-ink-soft" :title="c.category">{{ c.category }}</span>
                <span class="h-2.5 flex-1 overflow-hidden rounded-full bg-ink/5">
                  <span
                    class="block h-full rounded-full transition-all duration-500"
                    :style="{ width: percentOf(c.count, catsMax), background: `linear-gradient(90deg, ${categoryTheme(c.category).from}, ${categoryTheme(c.category).accent})` }"
                  />
                </span>
                <span class="w-9 shrink-0 text-right font-semibold text-ink tabular-nums">{{ c.count }}</span>
                <span class="hidden w-16 shrink-0 text-right text-[11px] text-ink-faint tabular-nums sm:block">
                  均 {{ Number(c.avg_weighted_score).toFixed(2) }}★
                </span>
              </li>
            </ul>
          </div>

          <!-- 评分区间分布 -->
          <div class="card p-5">
            <div class="flex items-center justify-between gap-2">
              <h4 class="flex items-center gap-1.5 font-serif text-base font-bold text-ink">
                <Star class="h-4 w-4 text-amber-500" /> 5 星制评分区间分布
              </h4>
              <span class="chip !py-0.5 !text-[11px]">加权星级 · {{ fmtInt(a.pure_book_count) }} 本</span>
            </div>
            <div class="mt-5 space-y-3">
              <div v-for="(r, idx) in ratingDist" :key="r.bucket" class="flex items-center gap-3 text-[12.5px]">
                <span class="w-16 shrink-0 font-medium text-ink-soft tabular-nums">{{ r.bucket }}</span>
                <span class="h-4 flex-1 overflow-hidden rounded-lg bg-ink/5">
                  <span
                    class="block h-full rounded-lg transition-all duration-500"
                    :class="ratingBarTone[idx % ratingBarTone.length]"
                    :style="{ width: percentOf(r.count, ratingMax) }"
                  />
                </span>
                <span class="w-20 shrink-0 text-right text-ink-faint tabular-nums">
                  <span class="font-semibold text-ink">{{ fmtInt(r.count) }}</span> 本
                </span>
              </div>
            </div>
            <p class="mt-4 rounded-xl bg-paper px-3 py-2 text-[11.5px] leading-relaxed text-ink-faint">
              分数集中在 3.5 ~ 4.4 星之间，符合真实读者打分“偏温和”的分布；低于 3.0 星的图书占比 {{ ((ratingDist.find((x) => x.bucket === '<3.0')?.count || 0) / (a.pure_book_count || 1) * 100).toFixed(1) }}%。
            </p>
          </div>

          <!-- 高产作者 -->
          <div class="card p-5">
            <div class="flex items-center justify-between gap-2">
              <h4 class="flex items-center gap-1.5 font-serif text-base font-bold text-ink">
                <Award class="h-4 w-4 text-amber-500" /> 高产作者 Top 10
              </h4>
              <span class="chip !py-0.5 !text-[11px]">入藏作品数</span>
            </div>
            <ul class="mt-4 space-y-2.5">
              <li v-for="(x, idx) in authors" :key="x.author" class="flex items-center gap-2.5 text-[12.5px]">
                <span class="w-4 shrink-0 text-right font-serif text-[12px] font-bold text-ink-faint tabular-nums">{{ idx + 1 }}</span>
                <span class="w-24 shrink-0 truncate text-ink-soft" :title="x.author">{{ x.author }}</span>
                <span class="h-2.5 flex-1 overflow-hidden rounded-full bg-ink/5">
                  <span
                    class="block h-full rounded-full bg-gradient-to-r from-amber-500 to-amber-400"
                    :style="{ width: percentOf(x.book_count, authorsMax) }"
                  />
                </span>
                <span class="w-8 shrink-0 text-right font-semibold text-ink tabular-nums">{{ x.book_count }}</span>
                <span class="hidden w-12 shrink-0 text-right text-[11px] text-amber-600 tabular-nums sm:block">
                  {{ Number(x.avg_rating).toFixed(2) }}★
                </span>
              </li>
            </ul>
          </div>

          <!-- 出版年代趋势 -->
          <div class="card p-5">
            <div class="flex items-center justify-between gap-2">
              <h4 class="flex items-center gap-1.5 font-serif text-base font-bold text-ink">
                <Clock class="h-4 w-4 text-brand-600" /> 出版年代趋势
              </h4>
              <span class="chip !py-0.5 !text-[11px]">按 decade 聚合</span>
            </div>
            <div class="mt-6 flex h-44 items-end gap-4 sm:gap-6">
              <div v-for="d in decades" :key="d.decade" class="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-2">
                <span class="text-[12px] font-semibold text-ink tabular-nums">{{ fmtInt(d.count) }}</span>
                <div
                  class="w-full max-w-[64px] rounded-t-xl bg-gradient-to-t from-brand-700 to-brand-400 transition-all duration-500"
                  :style="{ height: `${Math.max(8, Math.round((d.count / decadesMax) * 100))}%` }"
                />
                <span class="text-[11.5px] text-ink-faint tabular-nums">{{ d.decade }}</span>
              </div>
            </div>
            <p class="mt-3 rounded-xl bg-paper px-3 py-2 text-[11.5px] leading-relaxed text-ink-faint">
              馆藏以 2000s 与 2010s 出版的版本为主，近年新书（2020s）也在持续补录。
            </p>
          </div>
        </div>
      </template>
    </section>
  </div>
</template>
