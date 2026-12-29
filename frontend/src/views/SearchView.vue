<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, Sparkles, X, AlertCircle, BookOpenText, RotateCcw } from 'lucide-vue-next'
import * as api from '@/api/client'
import { store } from '@/store/app'
import { ALL_CATEGORIES } from '@/utils/category'
import BookCard from '@/components/BookCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import CategoryPicker from '@/components/CategoryPicker.vue'

const route = useRoute()
const router = useRouter()

const q = ref('')
const mode = ref('hybrid')
const category = ref('')
const minRating = ref('')
const result = ref({ loading: false, error: '', data: null })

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

async function runSearch({ syncUrl = false } = {}) {
  result.value = { loading: true, error: '', data: null }
  try {
    const data = await api.searchBooks({
      q: q.value.trim(),
      category: category.value || null,
      min_rating: minRating.value === '' ? null : Number(minRating.value),
      mode: mode.value,
      user_id: store.currentUserId,
      limit: 24,
    })
    result.value = { loading: false, error: '', data }
  } catch (err) {
    result.value = { loading: false, error: err?.message || '检索失败，请稍后再试', data: null }
  }
  if (syncUrl) {
    const query = {}
    if (q.value.trim()) query.q = q.value.trim()
    if (category.value) query.category = category.value
    router.replace({ path: '/search', query })
  }
}

function submit() {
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

onMounted(applyRouteQuery)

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

    <!-- 搜索主视觉：药丸大搜索框 -->
    <section class="mt-6">
      <form class="relative mx-auto w-full max-w-2xl" @submit.prevent="submit">
        <Search class="pointer-events-none absolute left-5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-faint" />
        <input
          v-model="q"
          type="text"
          class="h-14 w-full rounded-full border border-ink/10 bg-paper-card pl-12 pr-[4.8rem] text-[14.5px] text-ink shadow-card outline-none transition duration-200 ease-smooth placeholder:text-ink-ghost focus:border-brand-400 focus:shadow-[0_0_0_4px_rgba(47,126,109,0.14)] sm:pr-[7rem]"
          placeholder="输入书名、作者，或描述你想读什么…"
          aria-label="搜索关键词"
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
          class="h-9 rounded-full border border-ink/10 bg-white/80 px-3.5 text-caption font-medium text-ink-soft outline-none transition duration-150 hover:border-brand-300 focus:border-brand-400"
          aria-label="最低星级"
          @change="submit"
        >
          <option v-for="o in ratingOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
        </select>

        <button
          v-if="q || category || minRating || mode !== 'hybrid'"
          type="button"
          class="btn-icon h-9 w-9 border border-ink/10 bg-white/80"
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
        <button type="button" class="btn-primary" @click="runSearch()">重试</button>
      </div>

      <div v-else-if="result.data && !result.data.books.length" class="card mt-4">
        <EmptyState
          :icon="Search"
          title="没有找到匹配的图书"
          desc="试试换一个说法、去掉最低星级限制，或切换到「仅按关键词」模式只按书名作者查找。"
        >
          <button type="button" class="btn-primary" @click="resetFilters">清空条件重新开始</button>
        </EmptyState>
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
