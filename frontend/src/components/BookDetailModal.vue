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
  Sparkles,
  AlertCircle,
  Quote,
} from 'lucide-vue-next'
import { getBookDetail } from '@/api/client'
import { store, addBookToShelf, openBook, closeBook, showToast } from '@/store/app'
import { categoryTheme } from '@/utils/category'
import { formatStar, formatScore } from '@/utils/format'
import BookCover from './BookCover.vue'
import StarRating from './StarRating.vue'

const detail = ref(null)
const loading = ref(false)
const error = ref('')
const adding = ref(false)
const copied = ref(false)
const panelRef = ref(null)

const visible = computed(() => store.detailBookId !== null)
const book = computed(() => detail.value?.book || null)
const reviews = computed(() => detail.value?.reviews || [])
const similar = computed(() => detail.value?.similar_books || [])
const theme = computed(() => categoryTheme(book.value?.category))
const inShelf = computed(() => (book.value ? store.shelfIds.includes(Number(book.value.id)) : false))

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
    if (id !== null) load(id)
    else {
      detail.value = null
      error.value = ''
    }
  },
  { immediate: true },
)

watch(visible, (v) => {
  document.body.style.overflow = v ? 'hidden' : ''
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
  nextTick(() => {
    if (panelRef.value) panelRef.value.scrollIntoView({ block: 'start', behavior: 'smooth' })
  })
}

function onKey(e) {
  if (e.key === 'Escape' && visible.value) closeBook()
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
        class="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink/55 p-3 backdrop-blur-sm sm:p-8"
        role="dialog"
        aria-modal="true"
        aria-label="图书详情"
        @click.self="closeBook"
      >
        <div
          ref="panelRef"
          class="relative my-auto w-full max-w-4xl animate-pop-in overflow-hidden rounded-3xl bg-paper-card shadow-lift"
        >
          <button
            type="button"
            class="absolute right-3.5 top-3.5 z-20 flex h-9 w-9 items-center justify-center rounded-full bg-white/85 text-ink-soft shadow-sm ring-1 ring-ink/5 transition hover:bg-white hover:text-ink"
            aria-label="关闭详情"
            @click="closeBook"
          >
            <X class="h-[18px] w-[18px]" />
          </button>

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
            <!-- 头部：封面 + 核心信息 -->
            <div
              class="relative px-5 pb-6 pt-7 sm:px-8 sm:pt-8"
              :style="{ background: `linear-gradient(135deg, ${theme.soft} 0%, #fffdf9 72%)` }"
            >
              <div class="flex flex-col items-center gap-5 text-center sm:flex-row sm:items-start sm:gap-7 sm:text-left">
                <div class="shrink-0">
                  <BookCover :book="book" size="md" class="sm:hidden" />
                  <BookCover :book="book" size="lg" class="hidden sm:block" />
                </div>

                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center justify-center gap-1.5 sm:justify-start">
                    <span
                      class="inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-semibold"
                      :style="{ backgroundColor: theme.soft, color: theme.text }"
                    >
                      {{ book.category }}
                    </span>
                    <span
                      v-if="inShelf"
                      class="inline-flex items-center gap-1 rounded-md bg-brand-700 px-2 py-0.5 text-[11px] font-semibold text-white"
                    >
                      <Check class="h-3 w-3" /> 已在书架
                    </span>
                    <span class="rounded-md bg-ink/5 px-2 py-0.5 text-[11px] text-ink-faint tabular-nums">
                      work_id #{{ book.id }}
                    </span>
                  </div>

                  <h2 class="mt-2 font-serif text-[22px] font-bold leading-snug text-ink sm:text-[28px]">
                    {{ book.title }}
                  </h2>
                  <p v-if="book.edition_title && book.edition_title !== book.title" class="mt-1 text-[13px] text-ink-faint">
                    参考版：{{ book.edition_title }}
                  </p>
                  <p class="mt-2 text-sm text-ink-soft">
                    {{ book.author || '未知作者' }}
                    <span class="text-ink-faint">· {{ book.publisher || '出版不详' }}</span>
                    <span v-if="book.publish_year" class="text-ink-faint"> · {{ book.publish_year }}</span>
                  </p>

                  <!-- 评分区 -->
                  <div class="mt-3.5 flex flex-wrap items-center justify-center gap-x-4 gap-y-2 sm:justify-start">
                    <span class="font-serif text-3xl font-bold leading-none text-amber-600 tabular-nums">
                      {{ formatStar(book.rating) }}
                    </span>
                    <div class="flex flex-col items-start gap-0.5">
                      <StarRating :value="book.rating" size="md" :show-value="false" />
                      <span class="text-[11px] text-ink-faint">
                        {{ book.rating_count }} 人评分 · 5 星制
                      </span>
                    </div>
                    <span class="hidden h-8 w-px bg-ink/10 sm:block" />
                    <div class="text-left">
                      <p class="text-[11px] text-ink-faint">PySpark 贝叶斯加权</p>
                      <p class="text-sm font-semibold text-amber-600 tabular-nums">{{ formatScore(book.weighted_score) }} ★</p>
                    </div>
                  </div>

                  <!-- 操作按钮 -->
                  <div class="mt-4 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                    <button
                      v-if="!inShelf"
                      type="button"
                      class="btn-primary !px-4"
                      :disabled="adding"
                      @click="add"
                    >
                      <Plus class="h-4 w-4" />
                      {{ adding ? '加入中…' : '加入书架' }}
                    </button>
                    <span
                      v-else
                      class="btn cursor-default border border-brand-200 bg-brand-50 text-brand-700"
                    >
                      <Check class="h-4 w-4" /> 已在书架
                    </span>

                    <a
                      v-if="book.source_url"
                      :href="book.source_url"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="btn-ghost !px-3.5"
                      title="打开 NeoDB 原条目页面"
                    >
                      <ExternalLink class="h-4 w-4" /> NeoDB 原条目
                    </a>
                    <button
                      v-if="book.source_url"
                      type="button"
                      class="btn-ghost !px-3.5"
                      @click="copyLink"
                    >
                      <Check v-if="copied" class="h-4 w-4 text-brand-600" />
                      <Copy v-else class="h-4 w-4" />
                      {{ copied ? '已复制' : '复制链接' }}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <div class="space-y-8 px-5 pb-8 pt-6 sm:px-8">
              <!-- 出版信息 -->
              <dl class="grid grid-cols-2 gap-x-4 gap-y-3 rounded-2xl border border-ink/5 bg-paper/70 p-4 text-[13px] sm:grid-cols-3">
                <div>
                  <dt class="text-[11px] text-ink-faint">出版社</dt>
                  <dd class="mt-0.5 font-medium text-ink">{{ book.publisher || '—' }}</dd>
                </div>
                <div>
                  <dt class="text-[11px] text-ink-faint">出版年</dt>
                  <dd class="mt-0.5 font-medium text-ink">{{ book.publish_year || '—' }}</dd>
                </div>
                <div>
                  <dt class="text-[11px] text-ink-faint">ISBN</dt>
                  <dd class="mt-0.5 font-medium text-ink tabular-nums">{{ book.isbn || '—' }}</dd>
                </div>
                <div>
                  <dt class="text-[11px] text-ink-faint">归并版本数</dt>
                  <dd class="mt-0.5 font-medium text-ink tabular-nums">{{ book.version_count ?? 1 }} 版</dd>
                </div>
                <div>
                  <dt class="text-[11px] text-ink-faint">简介类型</dt>
                  <dd class="mt-0.5 font-medium text-ink">{{ book.description_type || '书目简介' }}</dd>
                </div>
                <div>
                  <dt class="text-[11px] text-ink-faint">数据来源</dt>
                  <dd class="mt-0.5 font-medium text-ink">{{ book.provider || 'NeoDB' }}</dd>
                </div>
              </dl>

              <!-- 内容简介 -->
              <section>
                <div class="flex items-center gap-2">
                  <h3 class="font-serif text-lg font-bold text-ink">内容简介</h3>
                  <span v-if="book.description_type" class="chip !py-0.5 !text-[11px]">{{ book.description_type }}</span>
                </div>
                <p class="mt-3 whitespace-pre-line text-[14px] leading-[1.85] text-ink-soft">{{ book.summary }}</p>
              </section>

              <!-- 读者短评 -->
              <section>
                <div class="flex items-center gap-2">
                  <h3 class="font-serif text-lg font-bold text-ink">真实读者高赞短评</h3>
                  <span class="chip !py-0.5 !text-[11px]">按点赞排序 · {{ reviews.length }} 条</span>
                </div>
                <div v-if="reviews.length" class="mt-3 space-y-3">
                  <article
                    v-for="r in reviews"
                    :key="r.id"
                    class="relative rounded-2xl border border-ink/5 bg-white/70 p-4"
                  >
                    <Quote class="absolute right-4 top-3.5 h-5 w-5 text-ink/5" />
                    <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-ink-faint">
                      <StarRating :value="r.star" size="sm" :show-value="false" />
                      <span class="font-medium text-ink-soft">{{ r.star }} 星</span>
                      <span class="inline-flex items-center gap-1">
                        <ThumbsUp class="h-3.5 w-3.5" />
                        <span class="tabular-nums">{{ r.vote_count }}</span> 人觉得有用
                      </span>
                      <span v-if="r.review_date" class="ml-auto tabular-nums">{{ r.review_date }}</span>
                    </div>
                    <p class="mt-2 text-[13.5px] leading-relaxed text-ink-soft">{{ r.comment }}</p>
                  </article>
                </div>
                <p v-else class="mt-3 rounded-2xl border border-dashed border-ink/10 px-4 py-6 text-center text-[13px] text-ink-faint">
                  这本书暂时还没有读者短评，欢迎成为第一个写短评的人。
                </p>
              </section>

              <!-- ALS 相似书 -->
              <section>
                <div class="flex flex-wrap items-center gap-2">
                  <h3 class="font-serif text-lg font-bold text-ink">PySpark ALS 相似书推荐</h3>
                  <span class="chip !py-0.5 !text-[11px]">
                    <Sparkles class="h-3 w-3" /> MLlib 隐向量 Top-6
                  </span>
                </div>
                <p class="mt-1.5 text-[12.5px] text-ink-faint">
                  基于 ALS 物品隐向量余弦相似度离线预计算，同类目下口味最接近的 6 本。
                </p>
                <div v-if="similar.length" class="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  <button
                    v-for="s in similar"
                    :key="s.id"
                    type="button"
                    class="flex items-start gap-2.5 rounded-2xl border border-ink/5 bg-white/70 p-2.5 text-left transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-card"
                    @click="goSimilar(s)"
                  >
                    <BookCover :book="s" size="xs" />
                    <span class="min-w-0 flex-1">
                      <span class="block font-serif text-[13px] font-bold leading-snug text-ink line-clamp-2">{{ s.title }}</span>
                      <span class="mt-0.5 block truncate text-[11px] text-ink-faint">{{ s.author }}</span>
                      <StarRating class="mt-1" :value="s.rating" size="sm" :count="null" />
                    </span>
                  </button>
                </div>
                <p v-else class="mt-3 text-[13px] text-ink-faint">暂无相似书数据（需要先完成 PySpark ALS 离线计算）。</p>
              </section>

              <p class="border-t border-ink/5 pt-4 text-[11.5px] leading-relaxed text-ink-faint">
                书目信息、简介与读者短评来源于 NeoDB API，仅用于课程实训与原型演示；点击上方「NeoDB 原条目」可查看原始页面。
              </p>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
