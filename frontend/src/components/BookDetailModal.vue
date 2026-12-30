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
  BookOpen,
} from 'lucide-vue-next'
import { getBookDetail } from '@/api/client'
import { store, addBookToShelf, openBook, closeBook, showToast } from '@/store/app'
import { categoryTheme } from '@/utils/category'
import { formatStar, friendlyError } from '@/utils/format'
import { extractCoverColor, withAlpha } from '@/utils/coverColor'
import { isDark } from '@/utils/theme'
import { createFlyHandle, flyHandleToShelf } from '@/utils/flyToShelf'
import { playPageTurn } from '@/utils/sound'
import { loadBookTopics, topicsOf } from '@/utils/topics'
import BookCover from './BookCover.vue'
import StarRating from './StarRating.vue'

const detail = ref(null)
const loading = ref(false)
const error = ref('')
const adding = ref(false)
const copied = ref(false)
const reviewsExpanded = ref(false)
const panelRef = ref(null)
const scrollRef = ref(null)
const heroCoverRef = ref(null)
const topics = ref([])
const pickedColor = ref('')
let lastFocused = null

const visible = computed(() => store.detailBookId !== null)
const book = computed(() => detail.value?.book || null)
const reviews = computed(() => detail.value?.reviews || [])
const visibleReviews = computed(() => (reviewsExpanded.value ? reviews.value : reviews.value.slice(0, 2)))
const similar = computed(() => detail.value?.similar_books || [])
const theme = computed(() => categoryTheme(book.value?.category))
const inShelf = computed(() => (book.value ? store.shelfIds.includes(Number(book.value.id)) : false))
// 抽屉头部色晕：真实封面取主色成功则跟随封面，否则回落到类目色
const haloColor = computed(() => {
  if (pickedColor.value) return withAlpha(pickedColor.value, isDark.value ? 0.55 : 0.42)
  return withAlpha(isDark.value ? theme.value.from : theme.value.soft, isDark.value ? 0.7 : 0.78)
})
const spineStripStyle = computed(() => ({
  background: `linear-gradient(180deg, ${theme.value.from}, ${theme.value.to})`,
}))
const topicsText = computed(() => topics.value.join(' '))

async function refreshTopics(b) {
  topics.value = []
  if (!b) return
  try {
    const data = await loadBookTopics()
    const id = Number(b.id)
    const list = topicsOf(b, data)
    if (book.value && Number(book.value.id) === id) topics.value = list
  } catch {
    topics.value = []
  }
}

async function loadHaloColor(b) {
  pickedColor.value = ''
  if (!b?.cover_url) return
  try {
    const color = await extractCoverColor(b.cover_url)
    if (!color) return
    if (book.value && Number(book.value.id) === Number(b.id)) pickedColor.value = color
  } catch {
    pickedColor.value = ''
  }
}

watch(book, (b) => {
  refreshTopics(b)
  loadHaloColor(b)
})

// 详情在抽屉里切换书目（点相似书）时：回到顶部 + 再翻一页
function onSimilar(b) {
  openBook(b.id)
  nextTick(() => {
    if (scrollRef.value) scrollRef.value.scrollTop = 0
  })
}

async function load(id) {
  loading.value = true
  error.value = ''
  try {
    detail.value = await getBookDetail(id, store.currentUserId)
  } catch (err) {
    error.value = friendlyError(err, '图书详情加载', '请关闭抽屉后重试')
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
      playPageTurn()
      load(id).then(() => nextTick(() => scrollRef.value && (scrollRef.value.scrollTop = 0)))
    } else {
      detail.value = null
      error.value = ''
      topics.value = []
    }
  },
  { immediate: true },
)

// 打开抽屉时锁定背景滚动、把焦点移入抽屉；关闭后焦点回到触发位置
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
  const flyHandle = createFlyHandle(heroCoverRef.value)
  try {
    const res = await addBookToShelf(book.value.id, 'manual')
    if (res?.action === 'added') flyHandleToShelf(flyHandle)
  } catch (err) {
    showToast(friendlyError(err, '加入书架', '请稍后再试'), 'error')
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

// 抽屉内 Tab 焦点循环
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
    <Transition name="book-drawer">
      <div
        v-if="visible"
        class="fixed inset-0 z-50"
        role="dialog"
        aria-modal="true"
        aria-labelledby="book-detail-title"
      >
        <!-- 遮罩 -->
        <div class="book-drawer-mask absolute inset-0 bg-[#0b100e]/55 backdrop-blur-[2px]" @click="closeBook" />

        <!-- 右侧抽屉：从书架抽出一本书 -->
        <aside
          ref="panelRef"
          tabindex="-1"
          class="book-drawer-panel absolute inset-y-0 right-0 flex w-full max-w-[580px] flex-col bg-paper-card shadow-modal outline-none"
        >
          <!-- 左侧书脊边条 -->
          <span class="pointer-events-none absolute inset-y-0 left-0 z-10 w-[7px]" :style="spineStripStyle">
            <span class="absolute inset-y-0 left-0 w-px bg-white/30" />
            <span class="absolute inset-y-0 right-0 w-px bg-black/25" />
          </span>

          <!-- 顶部栏 -->
          <header class="flex h-14 shrink-0 items-center gap-2.5 border-b border-ink/10 bg-paper-card/95 px-7 backdrop-blur">
            <BookOpen class="h-4 w-4 text-brand-600" />
            <span class="font-serif text-[15px] font-bold text-ink">拾页藏书</span>
            <span class="text-caption text-ink-faint">从书架抽出一本</span>
            <button
              type="button"
              class="ml-auto flex h-9 w-9 items-center justify-center rounded-full text-ink-soft transition duration-150 hover:bg-ink/5 hover:text-ink"
              aria-label="放回书架"
              title="放回书架（Esc）"
              @click="closeBook"
            >
              <X class="h-[18px] w-[18px]" />
            </button>
          </header>

          <!-- 可滚动正文 -->
          <div ref="scrollRef" class="min-h-0 flex-1 overflow-y-auto scrollbar-thin">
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
              <!-- 头部：纸白 + 封面背后的柔和色晕 + 轻 3D 书封 -->
              <div class="relative px-7 pb-6 pt-7">
                <div
                  class="pointer-events-none absolute left-16 top-10 h-56 w-56 rounded-full blur-3xl"
                  :style="{ background: haloColor }"
                />
                <div class="relative flex items-start gap-6">
                  <div ref="heroCoverRef" class="drawer-cover shrink-0">
                    <BookCover :book="book" size="lg" />
                  </div>

                  <div class="min-w-0 flex-1">
                    <div class="flex flex-wrap items-center gap-x-2 gap-y-1.5">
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

                    <h2 id="book-detail-title" class="mt-2.5 font-serif text-[24px] font-bold leading-snug text-ink">
                      {{ book.title }}
                    </h2>
                    <p v-if="book.edition_title && book.edition_title !== book.title" class="mt-1 text-caption text-ink-faint">
                      参考版：{{ book.edition_title }}
                    </p>
                    <p class="mt-2 text-sub text-ink-soft">
                      {{ book.author || '未知作者' }}
                      <span class="text-ink-faint">· {{ book.publisher || '出版不详' }}</span>
                      <span v-if="book.publish_year" class="text-ink-faint"> · {{ book.publish_year }}</span>
                    </p>

                    <!-- 评分：一行 -->
                    <div class="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1">
                      <template v-if="book.rating > 0">
                        <StarRating :value="book.rating" size="md" />
                        <span v-if="book.rating_count" class="text-caption text-ink-faint tabular-nums">· {{ book.rating_count }} 人评</span>
                      </template>
                      <span v-else class="text-sub text-ink-faint">暂无评分</span>
                    </div>
                  </div>
                </div>
              </div>

              <div class="space-y-8 px-7 pb-8 pt-1">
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

                <!-- 相似图书：两列 -->
                <section>
                  <h3 class="font-serif text-[18px] font-bold text-ink">喜欢这本书的人，也读了</h3>
                  <p class="mt-1 text-caption text-ink-faint">按读者口味为你找到的相似好书。</p>
                  <div v-if="similar.length" class="mt-4 grid grid-cols-2 gap-2.5">
                    <button
                      v-for="s in similar"
                      :key="s.id"
                      type="button"
                      class="group flex items-start gap-3 rounded-xl bg-paper-soft p-3 text-left transition duration-150 ease-smooth hover:-translate-y-0.5 hover:bg-brand-50/60 hover:shadow-card"
                      @click="onSimilar(s)"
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
                  书目信息、简介与短评来源于 NeoDB，仅用于学习与演示；点击下方「打开原条目」可查看原始页面。
                </p>
              </div>
            </div>
          </div>

          <!-- 底部操作条：始终可见 -->
          <footer
            v-if="book"
            class="flex shrink-0 items-center gap-2 border-t border-ink/10 bg-paper-card/95 px-7 py-3 backdrop-blur"
          >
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
              <ExternalLink class="h-4 w-4" /> 打开原条目
            </a>
            <button
              v-if="book.source_url"
              type="button"
              class="btn-icon ml-auto h-10 w-10 border border-ink/10 bg-paper-card/70"
              :aria-label="copied ? '已复制链接' : '复制 NeoDB 链接'"
              :title="copied ? '已复制' : '复制链接'"
              @click="copyLink"
            >
              <Check v-if="copied" class="h-4 w-4 text-success-600" />
              <Copy v-else class="h-4 w-4" />
            </button>
          </footer>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.book-drawer-enter-active,
.book-drawer-leave-active {
  transition: opacity 0.24s ease;
}

.book-drawer-enter-active .book-drawer-panel {
  transition: transform 0.36s cubic-bezier(0.22, 1, 0.36, 1);
}

.book-drawer-leave-active .book-drawer-panel {
  transition: transform 0.22s cubic-bezier(0.4, 0, 1, 1);
}

.book-drawer-enter-from,
.book-drawer-leave-to {
  opacity: 0;
}

.book-drawer-enter-from .book-drawer-panel,
.book-drawer-leave-to .book-drawer-panel {
  transform: translateX(104%);
}

/* 轻 3D：书封微微侧立，像从书架抽出来递到眼前 */
.drawer-cover {
  perspective: 900px;
  transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.drawer-cover > * {
  transform: rotateY(-7deg) rotateZ(-0.6deg);
  transform-origin: left center;
  transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.drawer-cover:hover > * {
  transform: rotateY(0deg) rotateZ(0deg);
}

@media (prefers-reduced-motion: reduce) {
  .book-drawer-enter-active,
  .book-drawer-leave-active,
  .book-drawer-enter-active .book-drawer-panel,
  .book-drawer-leave-active .book-drawer-panel,
  .drawer-cover,
  .drawer-cover > * {
    transition: none;
  }
}
</style>
