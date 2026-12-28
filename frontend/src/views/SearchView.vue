<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, Sparkles, SlidersHorizontal, X, AlertCircle, BookOpenText, RotateCcw } from 'lucide-vue-next'
import * as api from '@/api/client'
import { store } from '@/store/app'
import { ALL_CATEGORIES } from '@/utils/category'
import BookCard from '@/components/BookCard.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import EmptyState from '@/components/EmptyState.vue'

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

function onCategoryChange() {
  submit()
}

// 从首页类目胶囊跳转过来：/search?category=编程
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
    <div>
      <p class="eyebrow">检索 · 自然语言也能搜</p>
      <h1 class="mt-1 font-serif text-2xl font-bold tracking-tight text-ink sm:text-3xl">智能搜索</h1>
      <p class="mt-2 max-w-2xl text-[13px] leading-relaxed text-ink-soft">
        语义向量 + 关键词双路混合检索：既可以搜书名作者，也可以直接描述需求（例如“适合零基础的 Python 入门书”）。
        每次有效搜索都会记入当前用户的搜索历史，参与首页推荐。
      </p>
    </div>

    <!-- 搜索面板 -->
    <section class="card mt-5 p-4 sm:p-5">
      <form class="flex flex-col gap-2.5 sm:flex-row" @submit.prevent="submit">
        <div class="relative flex-1">
          <Search class="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
          <input
            v-model="q"
            type="text"
            class="input !py-3 !pl-10 !pr-10 text-[14px]"
            placeholder="输入书名、作者，或直接描述你想读什么，如「适合零基础的 Python 入门书」"
            aria-label="搜索关键词"
          />
          <button
            v-if="q"
            type="button"
            class="absolute right-2.5 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full text-ink-faint hover:bg-ink/5 hover:text-ink"
            aria-label="清空关键词"
            @click="q = ''"
          >
            <X class="h-4 w-4" />
          </button>
        </div>
        <button type="submit" class="btn-primary shrink-0 !px-6 !py-3">
          <Search class="h-4 w-4" /> 搜索
        </button>
      </form>

      <!-- 模式 + 过滤 -->
      <div class="mt-3.5 flex flex-wrap items-center gap-2.5">
        <div class="flex items-center gap-1 rounded-xl bg-ink/5 p-1">
          <button
            type="button"
            class="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12.5px] font-medium transition-all"
            :class="mode === 'hybrid' ? 'bg-white text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            @click="mode = 'hybrid'; submit()"
          >
            <Sparkles class="h-3.5 w-3.5" /> 语义 + 关键词混合
          </button>
          <button
            type="button"
            class="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12.5px] font-medium transition-all"
            :class="mode === 'keyword' ? 'bg-white text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            @click="mode = 'keyword'; submit()"
          >
            <BookOpenText class="h-3.5 w-3.5" /> 纯关键词
          </button>
        </div>

        <div class="ml-auto flex flex-wrap items-center gap-2">
          <SlidersHorizontal class="hidden h-4 w-4 text-ink-faint sm:block" />
          <select v-model="category" class="input !w-auto !py-2 text-[12.5px]" aria-label="按类目筛选" @change="onCategoryChange">
            <option value="">全部 26 类目</option>
            <option v-for="c in ALL_CATEGORIES" :key="c" :value="c">{{ c }}</option>
          </select>
          <select v-model="minRating" class="input !w-auto !py-2 text-[12.5px]" aria-label="最低星级" @change="submit">
            <option v-for="o in ratingOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
          </select>
          <button
            v-if="q || category || minRating || mode !== 'hybrid'"
            type="button"
            class="btn-ghost !px-2.5 !py-2 text-[12.5px]"
            title="清空筛选条件"
            @click="resetFilters"
          >
            <RotateCcw class="h-3.5 w-3.5" /> 重置
          </button>
        </div>
      </div>

      <!-- 示例 -->
      <div class="mt-3.5 flex flex-wrap items-center gap-1.5 border-t border-ink/5 pt-3">
        <span class="text-[12px] text-ink-faint">试试：</span>
        <button
          v-for="ex in examples"
          :key="ex"
          type="button"
          class="chip hover:border-brand-300 hover:text-brand-700"
          @click="pickExample(ex)"
        >
          {{ ex }}
        </button>
      </div>
    </section>

    <!-- 结果区 -->
    <section class="mt-6">
      <div class="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 class="section-title">检索结果</h2>
          <p class="mt-1 text-[12.5px] text-ink-faint">
            <template v-if="result.data">
              <template v-if="result.data.query">关键词「{{ result.data.query }}」 · </template>
              <template v-if="category">类目「{{ category }}」 · </template>
              <template v-if="minRating">最低 {{ minRating }} ★ · </template>
              命中 <span class="font-semibold text-ink tabular-nums">{{ result.data.total }}</span> 本
              <span class="ml-1.5 rounded-full bg-ink/5 px-2 py-0.5 text-[11px] text-ink-soft">
                {{ result.data.mode_used === 'hybrid' ? '混合检索 0.65·vec + 0.25·kw + 0.10·加权分' : '纯关键词 0.75·kw + 0.25·加权分' }}
              </span>
            </template>
            <template v-else>输入关键词或直接点选上方示例开始检索。</template>
          </p>
        </div>
      </div>

      <div v-if="result.loading" class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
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
          desc="试试换一个说法、去掉最低星级限制，或切换到「纯关键词」模式只按书名作者查找。"
        >
          <button type="button" class="btn-primary" @click="resetFilters">清空条件重新开始</button>
        </EmptyState>
      </div>

      <div v-else-if="result.data" class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <BookCard v-for="b in result.data.books" :key="b.id" :book="b" />
      </div>
    </section>
  </div>
</template>
