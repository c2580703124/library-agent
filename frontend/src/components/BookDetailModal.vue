<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  X,
  ExternalLink,
  Copy,
  Check,
  Plus,
  Loader2,
  ThumbsUp,
  AlertCircle,
  ChevronDown,
  Star,
} from 'lucide-vue-next'
import { getBookDetail } from '@/api/client'
import { store, addBookToShelf, openBook, closeBook, showToast } from '@/store/app'
import { categoryTheme } from '@/utils/category'
import { formatStar } from '@/utils/format'
import BookCover from './BookCover.vue'
import StarRating from './StarRating.vue'

const detail = ref(null)
const loading = ref(false)
const error = ref('')
const adding = ref(false)
const copied = ref(false)
const reviewsExpanded = ref(false)
const panelRef = ref(null)
const bookTopics = ref(null)
let lastFocused = null
let topicsData = null
let topicsPromise = null
let topicsTitleIndex = null

const visible = computed(() => store.detailBookId !== null)
const book = computed(() => detail.value?.book || null)
const reviews = computed(() => detail.value?.reviews || [])
const visibleReviews = computed(() => (reviewsExpanded.value ? reviews.value : reviews.value.slice(0, 2)))
const similar = computed(() => detail.value?.similar_books || [])
const theme = computed(() => categoryTheme(book.value?.category))
const inShelf = computed(() => (book.value ? store.shelfIds.includes(Number(book.value.id)) : false))

// 详情标签行：二级标准主题 + 三级细标签，直接空格跟在主类目后面
const topicsText = computed(() => {
  const t = bookTopics.value
  if (!t) return ''
  const merged = [...new Set([...(t.s || []), ...(t.t || [])].filter(Boolean))]
  return merged.join(' ')
})

function findTopics(data, b) {
  if (!data || !b) return null
  const direct = data[String(b.id)]
  if (direct && (!direct.title || direct.title === b.title)) return direct
  // Mock 模式 / 少量 id 口径差异：按书名兜底匹配
  if (!topicsTitleIndex) {
    topicsTitleIndex = new Map()
    for (const [key, entry] of Object.entries(data)) {
      if (entry?.title && !topicsTitleIndex.has(entry.title)) topicsTitleIndex.set(entry.title, key)
    }
  }
  const key = topicsTitleIndex.get(b.title)
  return key ? data[key] : null
}

async function loadBookTopics(b) {
  bookTopics.value = null
  if (!b) return
  try {
    if (!topicsPromise) {
      // 标签快照较大（约 318KB），按需加载：只在第一次打开详情弹层时拉取独立 chunk
      topicsPromise = import('@/data/bookTopics.json').then((m) => (topicsData = m.default || m))
    }
    const data = topicsData || (await topicsPromise)
    if (!book.value || Number(book.value.id) !== Number(b.id)) return
    bookTopics.value = findTopics(data, b)
  } catch {
    bookTopics.value = null
  }
}

watch(book, (b) => {
  loadBookTopics(b)
})

async function load(id) {
  loading.value = true
  error.value = ''
  try {
    detail.value = await getBookDetail(id, store.currentUserId)
  } catch (err) {
    error.value = err?.message || '加载图书详情失败'
    detail.value = null
  } finally {
    loading.value = false
  }
}

watch(
  () => store.detailBookId,
  (id) => {
    copied.value = false
    reviewsExpanded.value = false
    if (id !== null) {
      load(id).then(() => nextTick(() => panelRef.value && (panelRef.value.scrollTop = 0)))
    } else {
      detail.value = null
      error.value = ''
    }
  },
  { immediate: true },
)

watch(visible, (v) => {
  document.body.style.overflow = v ? 'hidden' : ''
  if (v) {
    lastFocused = document.activeElement
    nextTick(() => panelRef.value?.focus())
  } else if (lastFocused && typeof lastFocused.focus === 'function') {
    lastFocused.focus()
    lastFocused = null
  }
})

async function add() {
  if (!book.value || adding.value) return
  adding.value = true
  try {
    await addBookToShelf(book.value.id, 'manual')
  } catch (err) {
    showToast(err?.message || '加入书架失败', 'error')
  } finally {
    adding.value = false
  }
}

function legacyCopy(text) {
  const ta = document.createElement('textarea')
  ta.value = text
  ta.setAttribute('readonly', '')
  ta.style.position = 'fixed'
  ta.style.top = '-1000px'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  }
  document.body.removeChild(ta)
  return ok
}

async function copyLink() {
  const url = book.value?.source_url
  if (!url) return
  let ok = false
  // 优先用异步剪贴板 API（需安全上下文 / 授权），失败或无权限时退回 execCommand
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(url)
      ok = true
    }
  } catch {
    ok = false
  }
  if (!ok) ok = legacyCopy(url)
  if (ok) {
    copied.value = true
    showToast('已复制 NeoDB 原条目链接', 'success')
    setTimeout(() => (copied.value = false), 2000)
  } else {
    showToast('复制失败，请手动选择链接复制', 'error')
  }
}

function goSimilar(b) {
  openBook(b.id)
}

// 弹层内 Tab 焦点循环
function trapTab(e) {
  const root = panelRef.value
  if (!root) return
  const nodes = Array.from(
    root.querySelectorAll(
      'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
    ),
  ).filter((el) => el.offsetParent !== null || el === document.activeElement)
  if (!nodes.length) return
  const first = nodes[0]
  const last = nodes[nodes.length - 1]
  if (e.shiftKey && (document.activeElement === first || document.activeElement === root)) {
    e.preventDefault()
    last.focus()
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault()
    first.focus()
  }
}

function onKey(e) {
  if (!visible.value) return
  if (e.key === 'Escape') {
    closeBook()
  } else if (e.key === 'Tab') {
    trapTab(e)
  }
}

onMounted(() => document.addEventListener('keydown', onKey))
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition duration-150 ease-in"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <div
        v-if="visible"
        class="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink/55 p-3 backdrop-blur-sm sm:items-center sm:p-6"
        role="dialog"
        aria-modal="true"
        aria-labelledby="book-detail-title"
        @click.self="closeBook"
      >
        <div
          ref="panelRef"
          tabindex="-1"
          class="relative my-auto max-h-[calc(100vh-1.5rem)] w-full max-w-4xl animate-pop-in overflow-y-auto rounded-panel bg-paper-card shadow-modal outline-none scrollbar-thin"
        >
          <!-- 滚动时仍悬在右上角的关闭按钮 -->
          <div class="pointer-events-none sticky top-0 z-30 flex h-0 justify-end">
            <button
              type="button"
              class="pointer-events-auto mr-3 mt-3 flex h-9 w-9 items-center justify-center rounded-full bg-white/90 text-ink-soft shadow-card ring-1 ring-ink/5 transition duration-150 hover:bg-white hover:text-ink"
              aria-label="关闭详情"
              @click="closeBook"
            >
              <X class="h-[18px] w-[18px]" />
            </button>
          </div>

          <!-- 加载中 -->
          <div v-if="loading && !book" class="flex flex-col items-center justify-center gap-3 px-6 py-24 text-ink-faint">
            <Loader2 class="h-7 w-7 animate-spin text-brand-600" />
            <span class="text-sm">正在取书…</span>
          </div>

          <!-- 加载失败 -->
          <div v-else-if="error" class="flex flex-col items-center justify-center gap-3 px-6 py-20 text-center">
            <span class="flex h-12 w-12 items-center justify-center rounded-2xl bg-danger-50 text-danger-500">
              <AlertCircle class="h-6 w-6" />
            </span>
            <p class="text-sm text-ink-soft">{{ error }}</p>
            <button type="button" class="btn-primary" @click="load(store.detailBookId)">重新加载</button>
          </div>

          <!-- 详情正文 -->
          <div v-else-if="book">
            <!-- 头部：纯纸白 + 封面背后的柔和色晕 -->
            <div class="relative px-5 pb-6 pt-7 sm:px-8 sm:pb-7 sm:pt-8">
              <div
                class="pointer-events-none absolute left-1/2 top-12 h-52 w-52 -translate-x-1/2 rounded-full opacity-70 blur-3xl sm:left-20 sm:translate-x-0"
                :style="{ background: theme.soft }"
              />
              <div class="relative flex flex-col items-center gap-5 text-center sm:flex-row sm:items-start sm:gap-7 sm:text-left">
                <div class="shrink-0">
                  <BookCover :book="book" size="md" class="sm:hidden" />
                  <BookCover :book="book" size="lg" class="hidden sm:block" />
                </div>

                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center justify-center gap-1.5 sm:justify-start">
                    <span
                      class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-caption font-semibold"
                      :style="{ backgroundColor: theme.soft, color: theme.text }"
                    >
                      <span class="h-1.5 w-1.5 rounded-full" :style="{ backgroundColor: theme.from }" />
                      {{ book.category }}
                    </span>
                    <span v-if="topicsText" class="text-caption leading-relaxed text-ink-faint">{{ topicsText }}</span>
                    <span
                      v-if="inShelf"
                      class="inline-flex items-center gap-1 rounded-full bg-brand-700 px-2.5 py-0.5 text-caption font-semibold text-white"
                    >
                      <Check class="h-3 w-3" /> 已在书架
                    </span>
                  </div>

                  <h2 id="book-detail-title" class="mt-2 font-serif text-[23px] font-bold leading-snug text-ink sm:text-[28px]">
                    {{ book.title }}
                  </h2>
                  <p v-if="book.edition_title && book.edition_title !== book.title" class="mt-1 text-sub text-ink-faint">
                    参考版：{{ book.edition_title }}
                  </p>
                  <p class="mt-2 text-sub text-ink-soft">
                    {{ book.author || '未知作者' }}
                    <span class="text-ink-faint">· {{ book.publisher || '出版不详' }}</span>
                    <span v-if="book.publish_year" class="text-ink-faint"> · {{ book.publish_year }}</span>
                  </p>

                  <!-- 评分：一行，不再大号数字 + 星级重复 -->
                  <div class="mt-3 flex flex-wrap items-center justify-center gap-x-2 gap-y-1 sm:justify-start">
                    <template v-if="book.rating > 0">
                      <StarRating :value="book.rating" size="md" />
                      <span v-if="book.rating_count" class="text-caption text-ink-faint tabular-nums">· {{ book.rating_count }} 人评</span>
                    </template>
                    <span v-else class="text-sub text-ink-faint">暂无评分</span>
                  </div>
                </div>
              </div>
            </div>

            <div class="space-y-8 px-5 pb-8 pt-1 sm:px-8">
              <!-- 内容简介 -->
              <section>
                <h3 class="font-serif text-[18px] font-bold text-ink">内容简介</h3>
                <p class="mt-3 whitespace-pre-line text-body leading-[1.85] text-ink-soft">{{ book.summary }}</p>
                <p class="mt-3 text-caption text-ink-faint">
                  {{ book.publisher || '出版不详' }}
                  <template v-if="book.publish_year"> · {{ book.publish_year }}</template>
                  <template v-if="book.isbn"> · ISBN {{ book.isbn }}</template>
                </p>
              </section>

              <!-- 读者短评：默认 2 条 + 展开全部 -->
              <section>
                <div class="flex items-baseline justify-between gap-3">
                  <h3 class="font-serif text-[18px] font-bold text-ink">读者短评</h3>
                  <span v-if="reviews.length" class="text-caption text-ink-faint tabular-nums">{{ reviews.length }} 条</span>
                </div>

                <div v-if="reviews.length" class="mt-3 divide-y divide-ink/5">
                  <article v-for="r in visibleReviews" :key="r.id" class="py-3.5 first:pt-0">
                    <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-caption text-ink-faint">
                      <StarRating :value="r.star" size="sm" :show-value="false" />
                      <span class="font-medium text-ink-soft">{{ r.star }} 星</span>
                      <span class="inline-flex items-center gap-1">
                        <ThumbsUp class="h-3.5 w-3.5" />
                        <span class="tabular-nums">{{ r.vote_count }}</span> 人觉得有用
                      </span>
                      <span v-if="r.review_date" class="ml-auto tabular-nums">{{ r.review_date }}</span>
                    </div>
                    <p class="mt-2 text-[14px] leading-[1.8] text-ink-soft">{{ r.comment }}</p>
                  </article>
                </div>
                <button
                  v-if="reviews.length > 2"
                  type="button"
                  class="mt-2 inline-flex items-center gap-1 text-caption font-medium text-brand-700 transition-colors hover:text-brand-800"
                  @click="reviewsExpanded = !reviewsExpanded"
                >
                  {{ reviewsExpanded ? '收起短评' : `展开全部 ${reviews.length} 条短评` }}
                  <ChevronDown class="h-3.5 w-3.5 transition-transform duration-150" :class="{ 'rotate-180': reviewsExpanded }" />
                </button>
                <p
                  v-else-if="!reviews.length"
                  class="mt-3 rounded-xl border border-dashed border-ink/10 px-4 py-6 text-center text-sub text-ink-faint"
                >
                  这本书暂时还没有读者短评，欢迎成为第一个写短评的人。
                </p>
              </section>

              <!-- 相似图书：三列，迷你卡放大 -->
              <section>
                <h3 class="font-serif text-[18px] font-bold text-ink">喜欢这本书的人，也读了</h3>
                <p class="mt-1 text-caption text-ink-faint">按读者口味为你找到的相似好书。</p>
                <div v-if="similar.length" class="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                  <button
                    v-for="s in similar"
                    :key="s.id"
                    type="button"
                    class="group flex items-start gap-3 rounded-xl bg-paper-soft p-3 text-left transition duration-150 ease-smooth hover:-translate-y-0.5 hover:bg-brand-50/60 hover:shadow-card"
                    @click="goSimilar(s)"
                  >
                    <BookCover :book="s" size="xs" />
                    <span class="min-w-0 flex-1">
                      <span class="block font-serif text-[13.5px] font-bold leading-snug text-ink line-clamp-2">{{ s.title }}</span>
                      <span class="mt-1 block truncate text-caption text-ink-faint">{{ s.author }}</span>
                      <span class="mt-1.5 flex items-center gap-1 text-caption">
                        <Star class="h-3 w-3 fill-amber-400 text-amber-400" />
                        <span class="font-semibold text-ink tabular-nums">{{ formatStar(s.rating) }}</span>
                      </span>
                    </span>
                  </button>
                </div>
                <p v-else class="mt-3 text-sub text-ink-faint">暂无相似图书推荐。</p>
              </section>

              <p class="border-t border-ink/5 pt-4 text-caption leading-relaxed text-ink-faint">
                书目信息、简介与短评来源于 NeoDB，仅用于学习与演示；点击下方「NeoDB 原条目」可查看原始页面。
              </p>
            </div>

            <!-- 底部固定操作条 -->
            <div class="sticky bottom-0 z-20 flex items-center gap-2 border-t border-ink/10 bg-paper-card/95 px-5 py-3 backdrop-blur sm:px-8">
              <button
                v-if="!inShelf"
                type="button"
                class="btn-primary h-10 !px-5"
                :disabled="adding"
                @click="add"
              >
                <Plus class="h-4 w-4" />
                {{ adding ? '加入中…' : '加入书架' }}
              </button>
              <span v-else class="btn h-10 cursor-default border border-brand-200 bg-brand-50 text-brand-700">
                <Check class="h-4 w-4" /> 已在书架
              </span>

              <a
                v-if="book.source_url"
                :href="book.source_url"
                target="_blank"
                rel="noopener noreferrer"
                class="btn-ghost h-10 !px-4"
                title="打开 NeoDB 原条目页面"
              >
                <ExternalLink class="h-4 w-4" /> NeoDB 原条目
              </a>
              <button
                v-if="book.source_url"
                type="button"
                class="btn-icon ml-auto h-10 w-10 border border-ink/10 bg-white/70"
                :aria-label="copied ? '已复制链接' : '复制 NeoDB 链接'"
                :title="copied ? '已复制' : '复制链接'"
                @click="copyLink"
              >
                <Check v-if="copied" class="h-4 w-4 text-success-600" />
                <Copy v-else class="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
