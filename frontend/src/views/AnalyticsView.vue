<script setup>
import { computed, onMounted, ref } from 'vue'
import {
  AlertCircle,
  BarChart3,
  BookOpen,
  Database,
  Gauge,
  Layers,
  Loader2,
  MessageSquareText,
  RefreshCw,
  Scale,
  Star,
  TrendingUp,
  Users,
  Workflow,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { friendlyError } from '@/utils/format'
import CollapsibleSection from '@/components/CollapsibleSection.vue'

const loading = ref(true)
const error = ref('')
const data = ref(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.getAnalytics()
  } catch (err) {
    error.value = friendlyError(err, '数据与算法加载', '请点下方按钮重新加载')
  } finally {
    loading.value = false
  }
}

onMounted(load)

const num = (n) => (Number.isFinite(Number(n)) ? Number(n).toLocaleString('zh-CN') : '—')
const fmt4 = (n) => (Number.isFinite(Number(n)) ? Number(n).toFixed(4) : '—')
const pct = (v, max) => `${Math.max(3, Math.round((Number(v) / (Number(max) || 1)) * 100))}%`

const als = computed(() => data.value?.als_metrics || {})
const maxCategory = computed(() => Math.max(1, ...(data.value?.category_distribution || []).map((c) => c.count)))
const maxRating = computed(() => Math.max(1, ...(data.value?.rating_distribution || []).map((r) => r.count)))
const ratingTotal = computed(() => (data.value?.rating_distribution || []).reduce((s, r) => s + (Number(r.count) || 0), 0))
function normalizeAuthor(name) {
  return String(name || '')
    .trim()
    .replace(/^[\[【(（][^)）】\]]+[\]】)）]\s*/, '')
    .trim()
}

const topAuthors = computed(() => {
  const merged = new Map()
  for (const a of data.value?.top_authors || []) {
    const name = normalizeAuthor(a.author) || a.author
    const count = Number(a.book_count) || 0
    const avg = Number(a.avg_rating) || 0
    const prev = merged.get(name)
    if (prev) {
      const totalCount = prev.book_count + count
      prev.rating_sum += avg * count
      prev.book_count = totalCount
      prev.avg_rating = totalCount > 0 ? prev.rating_sum / totalCount : 0
    } else {
      merged.set(name, { author: name, book_count: count, rating_sum: avg * count, avg_rating: avg })
    }
  }
  return Array.from(merged.values())
    .sort((a, b) => b.book_count - a.book_count || b.avg_rating - a.avg_rating)
    .slice(0, 10)
})

const maxAuthor = computed(() => Math.max(1, ...topAuthors.value.map((a) => a.book_count)))
const maxDecade = computed(() => Math.max(1, ...(data.value?.publish_year_trend || []).map((d) => d.count)))
const trainShare = computed(() => {
  const d = data.value
  if (!d?.total_ratings) return 0
  return Math.round((Number(d.train_ratings) / Number(d.total_ratings)) * 100)
})

const kpis = computed(() => {
  const d = data.value || {}
  return [
    {
      label: '纯图书',
      value: num(d.pure_book_count),
      unit: '本',
      hint: `works 共 ${num(d.total_works)} 条，剔除期刊 / VCD / CD 共 ${num(d.excluded_non_book_count)} 条`,
      icon: BookOpen,
    },
    {
      label: '评分记录',
      value: num(d.total_ratings),
      unit: '条',
      hint: `train ${num(d.train_ratings)} / test ${num(d.test_ratings)}`,
      icon: Star,
    },
    {
      label: '读者用户',
      value: num(d.total_users),
      unit: '人',
      hint: '全部有训练记录，1 ~ 5 星评分',
      icon: Users,
    },
    {
      label: '读者短评',
      value: num(d.total_reviews),
      unit: '条',
      hint: '按点赞数排序，用于详情与 Agent 核验',
      icon: MessageSquareText,
    },
    {
      label: '全局平均星级',
      value: Number(d.global_avg_rating || 0).toFixed(2),
      unit: '★',
      hint: '5 星制，贝叶斯加权的先验均值 C',
      icon: Gauge,
    },
  ]
})

const strategies = [
  { key: 'als_vector_hybrid', label: '有 ALS + 有向量', formula: '0.45·ALS + 0.35·向量 + 0.12·类目 + 0.08·加权分' },
  { key: 'vector_category', label: '无 ALS + 有向量', formula: '0.68·向量 + 0.20·类目 + 0.12·加权分' },
  { key: 'als_only', label: '有 ALS + 无向量', formula: '0.60·ALS + 0.25·类目 + 0.15·加权分' },
  { key: 'category_keyword', label: '仅类目 / 历史', formula: '0.65·类目 + 0.35·加权分' },
  { key: 'cold_start_popular', label: '冷启动（无 ALS / 书架 / 搜索）', formula: '按 weighted_score 降序返回' },
]

const tools = [
  { name: 'search_books', desc: '混合检索候选书（向量 0.65 + 关键词 0.25 + 加权分 0.10），返回带 index 的候选书单。' },
  { name: 'get_book_detail', desc: '核验书籍详情与按点赞排序的读者短评，用于防止编造并支撑推荐理由。' },
  { name: 'ask_user', desc: '需求模糊时先追问：返回 question 与 2~4 个类目选项卡片，并短路终止本轮循环。' },
  { name: 'add_to_shelf', desc: '把指定 book_id 加入用户书架（source=agent），幂等返回 added / already_exists。' },
]
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 标题 -->
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">答辩演示 · 数据与算法</p>
        <h1 class="page-title">数据与算法</h1>
        <p class="mt-2 max-w-2xl text-sub leading-relaxed text-ink-soft">
          这里展示 PySpark 离线统计与 ALS 模型评估、类目与评分分布、推荐 / 检索融合公式与 Agent 工具清单。
          本页从侧栏底部「答辩演示」进入，不占用普通读者的导航；AI 导读页的「查看思考过程」默认关闭。
        </p>
      </div>
      <span class="inline-flex items-center gap-1.5 rounded-full border border-ink/10 bg-paper-card px-3 py-1.5 text-caption text-ink-faint">
        <Database class="h-3.5 w-3.5 text-brand-600" />
        GET /api/books/analytics
      </span>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="mt-6 flex items-center justify-center gap-2 py-24 text-sub text-ink-faint">
      <Loader2 class="h-5 w-5 animate-spin text-brand-600" /> 正在读取离线统计与 ALS 评估结果…
    </div>

    <!-- 错误 -->
    <div v-else-if="error" class="card mt-6 flex flex-col items-center gap-3 px-6 py-14 text-center">
      <AlertCircle class="h-6 w-6 text-danger-500" />
      <p class="text-sm text-ink-soft">{{ error }}</p>
      <button type="button" class="btn-primary" @click="load"><RefreshCw class="h-4 w-4" /> 重新加载</button>
    </div>

    <template v-else-if="data">
      <!-- 数据规模 KPI -->
      <section class="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5" aria-label="数据规模">
        <div v-for="k in kpis" :key="k.label" class="rounded-card bg-paper-card p-4 shadow-card ring-1 ring-ink/5">
          <div class="flex items-center justify-between gap-2">
            <p class="text-caption font-medium text-ink-faint">{{ k.label }}</p>
            <component :is="k.icon" class="h-4 w-4 shrink-0 text-brand-600" />
          </div>
          <p class="mt-1.5 font-serif text-[26px] font-bold leading-none text-ink tabular-nums">
            {{ k.value }}<span class="ml-1 text-body font-normal text-ink-faint">{{ k.unit }}</span>
          </p>
          <p class="mt-2 text-micro leading-snug text-ink-faint">{{ k.hint }}</p>
        </div>
      </section>

      <!-- ALS 评估高亮卡 -->
      <section class="mt-4 overflow-hidden rounded-panel bg-[linear-gradient(135deg,#12322d_0%,#1a5046_52%,#1f6557_100%)] p-5 text-white shadow-lift sm:p-6">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p class="text-micro font-semibold uppercase tracking-[0.18em] text-white/65">PySpark MLlib ALS · 模型评估</p>
            <h2 class="mt-1 font-serif text-[22px] font-bold">离线协同过滤评估结果</h2>
            <p class="mt-1 text-caption text-white/75">{{ data.engine }} · 生成于 {{ data.generated_at }}</p>
          </div>
          <span class="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-caption text-white">
            5 星制 · 评分范围 1.0 ~ 5.0
          </span>
        </div>

        <div class="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div class="rounded-2xl border border-white/15 bg-white/10 p-4">
            <p class="text-caption text-white/70">RMSE（测试集）</p>
            <p class="mt-1 font-serif text-[34px] font-bold leading-none tabular-nums">{{ fmt4(als.rmse) }}</p>
            <p class="mt-2 text-caption text-white/60">均方根误差 · 越低越好</p>
          </div>
          <div class="rounded-2xl border border-white/15 bg-white/10 p-4">
            <p class="text-caption text-white/70">MAE（测试集）</p>
            <p class="mt-1 font-serif text-[34px] font-bold leading-none tabular-nums">{{ fmt4(als.mae) }}</p>
            <p class="mt-2 text-caption text-white/60">平均绝对误差 · 越低越好</p>
          </div>
          <div class="rounded-2xl border border-white/15 bg-white/10 p-4">
            <p class="text-caption text-white/70">评估样本</p>
            <p class="mt-1 font-serif text-[34px] font-bold leading-none tabular-nums">
              {{ num(als.evaluated_test_rows) }}<span class="ml-1 text-sm font-normal">行</span>
            </p>
            <p class="mt-2 text-caption text-white/60">test 共 {{ num(data.test_ratings) }} 行 · coldStart={{ als.cold_start_strategy }}</p>
          </div>
          <div class="rounded-2xl border border-white/15 bg-white/10 p-4">
            <p class="text-caption text-white/70">模型参数</p>
            <ul class="mt-2.5 grid grid-cols-2 gap-x-3 gap-y-2 text-caption text-white/80">
              <li>rank <strong class="ml-1 text-white">{{ als.rank }}</strong></li>
              <li>maxIter <strong class="ml-1 text-white">{{ als.max_iter }}</strong></li>
              <li>regParam <strong class="ml-1 text-white">{{ als.reg_param }}</strong></li>
              <li>先验 m <strong class="ml-1 text-white">{{ data.bayesian_min_votes_m }}</strong></li>
            </ul>
          </div>
        </div>

        <p class="mt-4 text-caption leading-relaxed text-white/70">
          评估方式：以 train（{{ num(data.train_ratings) }} 行，{{ trainShare }}%）训练 ALS，在 test（{{ num(data.test_ratings) }} 行）上预测并计算
          RMSE / MAE；离线推荐按预测星级排序取 Top-30，再与在线向量、类目偏好按下方融合公式合并。
        </p>
      </section>

      <!-- 可折叠的分项统计 -->
      <div class="mt-4 space-y-3">
        <CollapsibleSection
          title="类目分布"
          :badge="`${data.category_distribution.length} 个主类目`"
          subtitle="书量 + 该类平均星级（按书量降序；26 个契约主类目中，影视音乐为非图书专属，纯图书实际 25 类）"
          :icon="Layers"
          :default-open="true"
        >
          <div class="grid gap-x-8 gap-y-2.5 lg:grid-cols-2">
            <div v-for="c in data.category_distribution" :key="c.category" class="flex items-center gap-2.5 text-caption">
              <span class="w-[6.5rem] shrink-0 truncate font-medium text-ink-soft" :title="c.category">{{ c.category }}</span>
              <span class="h-2 flex-1 overflow-hidden rounded-full bg-paper-deep">
                <span class="block h-full rounded-full bg-brand-600" :style="{ width: pct(c.count, maxCategory) }" />
              </span>
              <span class="w-9 shrink-0 text-right font-semibold text-ink tabular-nums">{{ c.count }}</span>
              <span class="w-12 shrink-0 text-right text-ink-faint tabular-nums">★ {{ Number(c.avg_rating).toFixed(2) }}</span>
            </div>
          </div>
        </CollapsibleSection>

        <CollapsibleSection
          title="评分区间分布"
          badge="5 星制 · 5 档"
          :subtitle="`各区间书目数量与占比（已评分 ${num(ratingTotal)} 本，另 ${num(Math.max(0, (data.pure_book_count || 0) - ratingTotal))} 本暂无评分）`"
          :icon="BarChart3"
          :default-open="true"
        >
          <div class="space-y-3">
            <div v-for="r in data.rating_distribution" :key="r.bucket" class="flex items-center gap-3 text-caption">
              <span class="w-16 shrink-0 font-medium text-ink-soft tabular-nums">{{ r.bucket }}</span>
              <span class="h-2.5 flex-1 overflow-hidden rounded-full bg-paper-deep">
                <span class="block h-full rounded-full bg-amber-400" :style="{ width: pct(r.count, maxRating) }" />
              </span>
              <span class="w-12 shrink-0 text-right font-semibold text-ink tabular-nums">{{ r.count }}</span>
              <span class="w-11 shrink-0 text-right text-ink-faint tabular-nums">{{ ((r.count / (ratingTotal || 1)) * 100).toFixed(1) }}%</span>
            </div>
          </div>
        </CollapsibleSection>

        <CollapsibleSection
          title="高产作者 Top 10"
          badge="按收录书目数"
          subtitle="合并作者国籍前缀后按收录书目数排序（Top 10）"
          :icon="Users"
          :default-open="false"
        >
          <div class="grid gap-x-8 gap-y-2.5 lg:grid-cols-2">
            <div v-for="(a, i) in topAuthors" :key="a.author" class="flex items-center gap-2.5 text-caption">
              <span class="w-5 shrink-0 text-right font-serif text-[13px] font-bold text-ink-faint tabular-nums">{{ i + 1 }}</span>
              <span class="w-24 shrink-0 truncate font-medium text-ink-soft">{{ a.author }}</span>
              <span class="h-2 flex-1 overflow-hidden rounded-full bg-paper-deep">
                <span class="block h-full rounded-full bg-brand-500" :style="{ width: pct(a.book_count, maxAuthor) }" />
              </span>
              <span class="w-8 shrink-0 text-right font-semibold text-ink tabular-nums">{{ a.book_count }}</span>
              <span class="w-12 shrink-0 text-right text-ink-faint tabular-nums">★ {{ Number(a.avg_rating).toFixed(2) }}</span>
            </div>
          </div>
        </CollapsibleSection>

        <CollapsibleSection
          title="出版年代趋势"
          badge="按年代"
          subtitle="各年代收录书目数量"
          :icon="TrendingUp"
          :default-open="false"
        >
          <div class="flex items-end justify-around gap-4 px-2 pt-2">
            <div v-for="d in data.publish_year_trend" :key="d.decade" class="flex w-full max-w-[92px] flex-col items-center gap-1.5">
              <span class="text-caption font-semibold text-ink tabular-nums">{{ d.count }}</span>
              <span class="flex h-28 w-full items-end">
                <span
                  class="block w-full rounded-t-lg bg-gradient-to-t from-brand-700 to-brand-400"
                  :style="{ height: pct(d.count, maxDecade) }"
                />
              </span>
              <span class="text-caption text-ink-faint tabular-nums">{{ d.decade }}</span>
            </div>
          </div>
        </CollapsibleSection>

        <CollapsibleSection
          title="推荐与检索融合公式"
          badge="docs/03"
          subtitle="三路融合推荐与混合检索的权重口径"
          :icon="Scale"
          :default-open="false"
        >
          <div class="space-y-5">
            <div>
              <p class="text-caption font-semibold text-ink-soft">贝叶斯加权星级（5 星制）</p>
              <p class="mt-1.5 overflow-x-auto rounded-lg bg-paper-soft px-3 py-2 font-mono text-[12px] text-ink-soft ring-1 ring-ink/5">
                weighted_score = (v / (v + m)) · R + (m / (v + m)) · C
              </p>
              <p class="mt-1.5 text-caption leading-relaxed text-ink-faint">
                v = train_count（评分人数），R = avg_star，m = {{ data.bayesian_min_votes_m }}，C = 全局平均星级
                {{ Number(data.global_avg_rating).toFixed(2) }}。
              </p>
            </div>

            <div>
              <p class="text-caption font-semibold text-ink-soft">首页推荐三路融合（按可用信号切换 strategy）</p>
              <div class="mt-2 overflow-hidden rounded-lg ring-1 ring-ink/5">
                <div
                  v-for="(s, i) in strategies"
                  :key="s.key"
                  class="flex flex-col gap-1 px-3 py-2 sm:flex-row sm:items-center sm:gap-3"
                  :class="i % 2 ? 'bg-paper-card' : 'bg-paper-soft/60'"
                >
                  <code class="w-52 shrink-0 font-mono text-[11.5px] font-semibold text-brand-800">{{ s.key }}</code>
                  <span class="w-48 shrink-0 text-caption text-ink-faint">{{ s.label }}</span>
                  <span class="font-mono text-[11.5px] leading-relaxed text-ink-soft">{{ s.formula }}</span>
                </div>
              </div>
            </div>

            <div>
              <p class="text-caption font-semibold text-ink-soft">智能搜索融合公式</p>
              <ul class="mt-2 space-y-1.5 text-caption leading-relaxed text-ink-soft">
                <li>
                  <strong class="font-medium text-ink">混合检索（智能匹配）</strong>：
                  <code class="font-mono text-[11.5px]">0.65·vec + 0.25·kw + 0.10·(weighted_score / 5)</code>
                </li>
                <li>
                  <strong class="font-medium text-ink">仅按关键词</strong>：
                  <code class="font-mono text-[11.5px]">0.75·kw + 0.25·(weighted_score / 5)</code>（向量不可用时降级为同式）
                </li>
                <li>
                  <strong class="font-medium text-ink">用户向量</strong>：
                  <code class="font-mono text-[11.5px]">normalize(0.75·u_shelf + 0.25·u_query)</code>，语义向量来自 BGE-large-zh-v1.5
                </li>
              </ul>
            </div>
          </div>
        </CollapsibleSection>

        <CollapsibleSection
          title="Agent 工具与调用轨迹"
          :badge="`${tools.length} 个工具`"
          subtitle="DeepSeek 原生 Tool Calling；每轮调用记录写入 tool_trace"
          :icon="Workflow"
          :default-open="false"
        >
          <div class="grid gap-2.5 sm:grid-cols-2">
            <div v-for="t in tools" :key="t.name" class="rounded-xl bg-paper-soft/70 p-3 ring-1 ring-ink/5">
              <code class="font-mono text-[12px] font-semibold text-brand-800">{{ t.name }}</code>
              <p class="mt-1.5 text-caption leading-relaxed text-ink-soft">{{ t.desc }}</p>
            </div>
          </div>
          <p class="mt-3 text-caption leading-relaxed text-ink-faint">
            答辩时在 AI 导读页右上角打开「查看思考过程」，每条助手回答下方会出现可展开的 tool_trace：工具名、调用参数与摘要逐条可见；
            关闭开关即恢复读者视角，页面不显示任何技术字段。
          </p>
        </CollapsibleSection>
      </div>

      <p class="mt-6 text-caption leading-relaxed text-ink-faint">
        注：当前若处于 Mock 模式，以上数值为演示结构（与契约字段一致），最终答辩请以真实
        <code class="mx-0.5 rounded bg-ink/5 px-1 font-mono text-[11px]">data/spark_analytics.json</code>
        为准；关闭 Mock 后本页直接读取真实结果。
      </p>
    </template>
  </div>
</template>
