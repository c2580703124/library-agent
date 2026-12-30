<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronDown, Compass, Quote } from 'lucide-vue-next'
import { loadBookTopics, topicsOf } from '@/utils/topics'

const props = defineProps({
  items: { type: Array, default: () => [] },
})

const router = useRouter()
const OPEN_KEY = 'library-agent.compositionOpen'
const open = ref(true)
try {
  open.value = localStorage.getItem(OPEN_KEY) !== '0'
} catch {
  open.value = true
}

function toggleOpen() {
  open.value = !open.value
  try {
    localStorage.setItem(OPEN_KEY, open.value ? '1' : '0')
  } catch {
    /* ignore */
  }
}

// ── 二三级标签：按需加载，只用于词云 ──
const topicsData = ref(null)
onMounted(async () => {
  topicsData.value = await loadBookTopics()
})
// ── 1. 类目环图 ──
const DONUT_R = 70
const DONUT_C = 2 * Math.PI * DONUT_R
const DONUT_GAP = 2.4
// 暖色纸感色板：赤陶、琥珀、松绿、梅褐、橄榄、赭石、藤黄、米灰
const DONUT_COLORS = ['#B4562F', '#C98A2E', '#3F7D6C', '#7C5C6E', '#7E8B4F', '#9C6B52', '#D2A24C', '#CFC3AE']
const activeCat = ref('')

const categories = computed(() => {
  const freq = new Map()
  for (const it of props.items) {
    const c = it.book?.category || '其他'
    freq.set(c, (freq.get(c) || 0) + 1)
  }
  const sorted = [...freq.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'zh'))
  const total = props.items.length || 1
  let rows
  if (sorted.length > 6) {
    const top = sorted.slice(0, 6)
    const rest = sorted.slice(6).reduce((n, [, v]) => n + v, 0)
    rows = [...top, ['其他', rest]]
  } else {
    rows = sorted
  }
  let acc = 0
  const segments = rows.map(([name, count], i) => {
    const full = (count / total) * DONUT_C
    const seg = { name, count, pct: Math.round((count / props.items.length) * 100), color: DONUT_COLORS[Math.min(i, DONUT_COLORS.length - 1)], len: Math.max(0, full - (rows.length > 1 ? DONUT_GAP : 0)), offset: acc }
    acc += full
    return seg
  })
  return { segments, total: props.items.length }
})

const activeSegment = computed(() => categories.value.segments.find((s) => s.name === activeCat.value) || null)

// ── 2. 主题词云（二级 + 三级标签） ──
const TOPIC_TONES = ['text-danger-600', 'text-amber-600', 'text-brand-700', 'text-ink-soft', 'text-info-600']
const topics = computed(() => {
  const data = topicsData.value
  if (!data) return []
  const freq = new Map()
  for (const it of props.items) {
    for (const tag of topicsOf(it.book, data)) freq.set(tag, (freq.get(tag) || 0) + 1)
  }
  const arr = [...freq.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'zh')).slice(0, 18)
  const n = arr.length
  const max = arr[0]?.[1] || 1
  return arr.map(([name, count], i) => {
    const rank = n > 1 ? 1 - i / (n - 1) : 1
    const size = Math.min(28, 12 + Math.round(10 * Math.pow(rank, 1.25)) + (max > 1 ? Math.round(((count - 1) / max) * 4) : 0))
    return { name, count, size, tone: TOPIC_TONES[i % TOPIC_TONES.length], serif: i < 5 }
  })
})

function searchTopic(topic) {
  router.push({ path: '/search', query: { q: topic } })
}

// ── 3. 年代分布 ──
const DECADE_DEFS = [
  { key: 'pre1990', label: '1990 年前', from: 0, to: 1989 },
  { key: '1990', label: '1990–1999', from: 1990, to: 1999 },
  { key: '2000', label: '2000–2009', from: 2000, to: 2009 },
  { key: '2010', label: '2010–2019', from: 2010, to: 2019 },
  { key: '2020', label: '2020 年至今', from: 2020, to: 9999 },
]
const DECADE_COLORS = ['#B4562F', '#C0703A', '#C98A2E', '#D2A24C', '#8F9A55']

const decades = computed(() => {
  const buckets = DECADE_DEFS.map((d) => ({ ...d, count: 0 }))
  let unknown = 0
  for (const it of props.items) {
    const y = Number(it.book?.publish_year)
    if (!y || !Number.isFinite(y) || y < 1000) {
      unknown += 1
      continue
    }
    const bucket = buckets.find((b) => y >= b.from && y <= b.to)
    if (bucket) bucket.count += 1
  }
  const max = Math.max(1, ...buckets.map((b) => b.count))
  const rows = buckets.map((b, i) => ({ ...b, pct: Math.round((b.count / max) * 100), color: DECADE_COLORS[i] }))
  const top = [...rows].sort((a, b) => b.count - a.count)[0]
  return { rows, unknown, top }
})
</script>

<template>
  <section class="reader-composition" aria-label="你的阅读构成">
    <div class="flex items-end justify-between gap-3">
      <div>
        <p class="eyebrow !text-amber-600">读者手账 · 藏书一瞥</p>
        <h2 class="section-title mt-0.5">你的阅读构成</h2>
      </div>
      <div class="flex items-center gap-3">
        <p class="hidden text-caption text-ink-faint lg:block">根据书架里的 {{ items.length }} 本书生成，只给你自己看。</p>
        <button
          type="button"
          class="inline-flex h-8 items-center gap-1 rounded-full px-3 text-caption font-medium text-ink-soft transition duration-150 hover:bg-ink/5 hover:text-ink"
          :aria-expanded="open"
          @click="toggleOpen"
        >
          {{ open ? '收起' : '展开' }}
          <ChevronDown class="h-3.5 w-3.5 transition-transform duration-200" :class="{ 'rotate-180': !open }" />
        </button>
      </div>
    </div>

    <div v-show="open" class="mt-4 grid gap-4 xl:grid-cols-[1.04fr_1.16fr_0.9fr]">
      <!-- 类目环图 -->
      <article class="reader-card flex min-h-[236px] flex-col p-5">
        <header class="flex items-start justify-between gap-3">
          <div>
            <h3 class="font-serif text-[16px] font-bold text-ink">都读了哪几类</h3>
            <p class="mt-0.5 text-caption text-ink-faint">藏书按大类目的分布</p>
          </div>
          <Quote class="h-4 w-4 rotate-180 text-amber-400/80" />
        </header>

        <div v-if="categories.segments.length" class="mt-3 flex flex-1 items-center gap-4">
          <div class="relative h-[152px] w-[152px] shrink-0">
            <svg viewBox="0 0 200 200" class="h-full w-full -rotate-90" role="img" :aria-label="`类目分布环图，共 ${categories.total} 本`">
              <circle cx="100" cy="100" :r="DONUT_R" fill="none" stroke="rgb(var(--c-ink) / 0.06)" stroke-width="24" />
              <circle
                v-for="seg in categories.segments"
                :key="seg.name"
                cx="100"
                cy="100"
                :r="DONUT_R"
                fill="none"
                :stroke="seg.color"
                :stroke-width="activeCat === seg.name ? 30 : 24"
                :stroke-dasharray="`${seg.len} ${DONUT_C}`"
                :stroke-dashoffset="-seg.offset"
                class="cursor-pointer transition-all duration-200 ease-smooth"
                :opacity="activeCat && activeCat !== seg.name ? 0.42 : 1"
                tabindex="0"
                @mouseenter="activeCat = seg.name"
                @mouseleave="activeCat = ''"
                @focus="activeCat = seg.name"
                @blur="activeCat = ''"
              />
            </svg>
            <div class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center px-5 text-center">
              <template v-if="activeSegment">
                <span class="max-w-full truncate text-caption font-semibold text-ink">{{ activeSegment.name }}</span>
                <span class="mt-0.5 font-serif text-[24px] font-bold leading-none text-ink tabular-nums">{{ activeSegment.pct }}%</span>
                <span class="mt-1 text-micro text-ink-faint">{{ activeSegment.count }} 本</span>
              </template>
              <template v-else>
                <span class="font-serif text-[30px] font-bold leading-none text-ink tabular-nums">{{ categories.total }}</span>
                <span class="mt-1.5 text-caption tracking-[0.14em] text-ink-faint">本藏书</span>
              </template>
            </div>
          </div>

          <ul class="min-w-0 flex-1 space-y-1.5">
            <li v-for="seg in categories.segments" :key="seg.name">
              <button
                type="button"
                class="flex w-full items-center gap-2 rounded-lg px-1.5 py-1 text-left transition-colors duration-150 hover:bg-amber-100/40"
                :class="{ 'bg-amber-100/50': activeCat === seg.name }"
                @mouseenter="activeCat = seg.name"
                @mouseleave="activeCat = ''"
                @focus="activeCat = seg.name"
                @blur="activeCat = ''"
              >
                <span class="h-2 w-2 shrink-0 rounded-full" :style="{ backgroundColor: seg.color }" />
                <span class="min-w-0 flex-1 truncate text-caption text-ink-soft">{{ seg.name }}</span>
                <span class="text-caption font-semibold text-ink tabular-nums">{{ seg.count }}</span>
                <span class="w-8 text-right text-micro text-ink-faint tabular-nums">{{ seg.pct }}%</span>
              </button>
            </li>
          </ul>
        </div>
        <p v-else class="mt-6 flex-1 text-caption text-ink-faint">书架上还没有可统计的藏书。</p>
      </article>

      <!-- 主题词云 -->
      <article class="reader-card flex min-h-[236px] flex-col p-5">
        <header class="flex items-start justify-between gap-3">
          <div>
            <h3 class="font-serif text-[16px] font-bold text-ink">你偏爱的主题</h3>
            <p class="mt-0.5 text-caption text-ink-faint">从藏书的细标签里长出来的词云</p>
          </div>
          <Compass class="h-4 w-4 text-amber-500/80" />
        </header>

        <div v-if="topics.length" class="mt-4 flex flex-1 flex-wrap content-center items-center justify-center gap-x-3.5 gap-y-1.5">
          <button
            v-for="t in topics"
            :key="t.name"
            type="button"
            class="leading-none transition duration-150 ease-smooth hover:-translate-y-0.5 hover:opacity-80"
            :class="[t.tone, t.serif ? 'font-serif font-semibold' : 'font-sans font-medium']"
            :style="{ fontSize: `${t.size}px` }"
            :title="`搜搜「${t.name}」`"
            @click="searchTopic(t.name)"
          >
            {{ t.name }}
          </button>
        </div>
        <p v-else class="mt-6 flex-1 text-caption leading-relaxed text-ink-faint">
          暂时还没有可用的主题标签。多收藏几本书，这里会慢慢长成你的专属词云。
        </p>
      </article>

      <!-- 年代分布 -->
      <article class="reader-card flex min-h-[236px] flex-col p-5">
        <header class="flex items-start justify-between gap-3">
          <div>
            <h3 class="font-serif text-[16px] font-bold text-ink">藏在哪些年代</h3>
            <p class="mt-0.5 text-caption text-ink-faint">藏书首次出版的年代分布</p>
          </div>
        </header>

        <div class="mt-5 flex-1 space-y-3">
          <div v-for="row in decades.rows" :key="row.key" class="flex items-center gap-2.5">
            <span class="w-[76px] shrink-0 text-right text-caption text-ink-soft tabular-nums">{{ row.label }}</span>
            <div class="h-2.5 min-w-0 flex-1 overflow-hidden rounded-full bg-ink/[0.055]">
              <div
                class="h-full rounded-full transition-[width] duration-500 ease-smooth"
                :style="{ width: `${row.pct}%`, background: `linear-gradient(90deg, ${row.color}b3, ${row.color})` }"
              />
            </div>
            <span class="w-5 shrink-0 text-right text-caption font-semibold text-ink tabular-nums">{{ row.count }}</span>
          </div>
        </div>

        <p class="mt-3 text-caption leading-relaxed text-ink-faint">
          <template v-if="decades.top?.count">
            藏书最集中的是 <span class="font-medium text-ink-soft">{{ decades.top.label }}</span>。
          </template>
          <template v-else>还没有带出版年份的藏书。</template>
          <template v-if="decades.unknown"> 另有 {{ decades.unknown }} 本未标年份。</template>
        </p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.reader-card {
  position: relative;
  border-radius: 1.15rem;
  border: 1px solid rgb(var(--c-ink) / 0.06);
  background:
    radial-gradient(130% 95% at 0% 0%, rgb(var(--c-amber-100) / 0.6) 0%, transparent 58%),
    linear-gradient(180deg, rgb(var(--c-paper-card)) 0%, rgb(var(--c-paper-soft)) 100%);
  box-shadow:
    0 1px 2px rgba(60, 40, 20, 0.04),
    0 16px 34px -26px rgba(90, 60, 30, 0.35);
}

/* 纸面轻微颗粒感：只做一层很淡的噪点，不抢内容 */
.reader-card::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  opacity: 0.3;
  background-image: radial-gradient(rgb(var(--c-ink) / 0.07) 0.5px, transparent 0.5px);
  background-size: 5px 5px;
}
</style>
