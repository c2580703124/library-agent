<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import {
  Bookmark,
  Trash2,
  Loader2,
  AlertCircle,
  Sparkles,
  History,
  MousePointerClick,
  Bot,
  LayoutGrid,
  LibraryBig,
  X,
  Star,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser, openBook, removeBookFromShelf, showToast } from '@/store/app'
import { SHELF_SOURCE_META, categoryTheme } from '@/utils/category'
import { formatStar, friendlyError } from '@/utils/format'
import BookCover from '@/components/BookCover.vue'
import EmptyState from '@/components/EmptyState.vue'
import ReadingComposition from '@/components/ReadingComposition.vue'

const VIEW_KEY = 'library-agent.shelfView'
const me = computed(() => currentUser())
const shelf = ref({ loading: true, error: '', items: [], total: 0 })
const filter = ref('all')
const removingId = ref(null)
const pullingId = ref(null)

function initialView() {
  try {
    const saved = localStorage.getItem(VIEW_KEY)
    if (saved === 'spine' || saved === 'shelf') return 'spine'
  } catch {
    /* ignore */
  }
  return 'grid'
}
const viewMode = ref(initialView())

// 来源只用一个色点区分，不再用带边框的彩色 pill
const sourceDot = {
  seed: 'bg-brand-600',
  manual: 'bg-amber-500',
  agent: 'bg-info-500',
}

const counts = computed(() => {
  const base = { all: shelf.value.items.length, seed: 0, manual: 0, agent: 0 }
  for (const it of shelf.value.items) base[it.source] = (base[it.source] || 0) + 1
  return base
})

const filtered = computed(() =>
  filter.value === 'all' ? shelf.value.items : shelf.value.items.filter((it) => it.source === filter.value),
)

// 书脊视图：每层 14 本立在层板上（按桌面端宽度设计）
const SPINES_PER_ROW = 14
const spineRows = computed(() => {
  const rows = []
  for (let i = 0; i < filtered.value.length; i += SPINES_PER_ROW) {
    rows.push(filtered.value.slice(i, i + SPINES_PER_ROW))
  }
  return rows
})

// 书脊宽度 / 高度按书 id 做确定性变化，看起来像真的高低错落
function spineMetrics(book) {
  const id = Number(book?.id) || 1
  return { w: 34 + ((id * 7) % 11), h: 214 + ((id * 13) % 34) }
}

function spineStyle(book) {
  const theme = categoryTheme(book?.category)
  const m = spineMetrics(book)
  return {
    width: `${m.w}px`,
    height: `${m.h}px`,
    color: theme.ink,
    '--spine-accent': theme.accent,
    background: `linear-gradient(90deg, rgba(255,255,255,0.16), rgba(255,255,255,0) 24%, rgba(0,0,0,0.10) 76%, rgba(0,0,0,0.30)), linear-gradient(180deg, ${theme.from}, ${theme.to})`,
    boxShadow: `inset 2px 0 0 rgba(255,255,255,0.12), inset -2px 0 3px rgba(0,0,0,0.28), 2px 5px 9px -3px ${theme.to}55`,
  }
}

function spineTitle(title) {
  const t = String(title || '')
  return t.length > 10 ? `${t.slice(0, 10)}…` : t
}

// 点击书脊：先「抽出」一下，再由右侧抽屉接管（详情打开时自带翻页音效）
function pullBook(item) {
  pullingId.value = item.book_id
  openBook(item.book.id)
  setTimeout(() => {
    if (pullingId.value === item.book_id) pullingId.value = null
  }, 620)
}

const filterTabs = computed(() => [
  { key: 'all', label: '全部藏书', count: counts.value.all, dot: 'bg-ink/40', icon: Bookmark },
  { key: 'seed', label: '历史收藏', count: counts.value.seed, dot: 'bg-brand-600', icon: History },
  { key: 'manual', label: '手动收藏', count: counts.value.manual, dot: 'bg-amber-500', icon: MousePointerClick },
  { key: 'agent', label: 'AI 助手添加', count: counts.value.agent, dot: 'bg-info-500', icon: Bot },
])

function setView(mode) {
  if (viewMode.value === mode) return
  viewMode.value = mode
  try {
    localStorage.setItem(VIEW_KEY, mode)
  } catch {
    /* ignore */
  }
}

async function loadShelf() {
  shelf.value = { ...shelf.value, loading: true, error: '' }
  try {
    const data = await api.getShelf(store.currentUserId)
    shelf.value = { loading: false, error: '', items: data.items || [], total: data.total ?? 0 }
  } catch (err) {
    shelf.value = { loading: false, error: friendlyError(err, '书架加载', '请点下方按钮重新加载'), items: [], total: 0 }
  }
}

async function remove(item) {
  if (removingId.value) return
  removingId.value = item.book_id
  try {
    await removeBookFromShelf(item.book_id)
  } catch (err) {
    showToast(friendlyError(err, '移出书架', '请稍后再试'), 'error')
  } finally {
    removingId.value = null
  }
}

onMounted(loadShelf)
watch(
  () => [store.currentUserId, store.shelfVersion],
  ([uid]) => {
    if (!uid) return
    filter.value = 'all'
    loadShelf()
  },
)
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 标题 + 视图切换 -->
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">个人收藏 · 我的藏书</p>
        <h1 class="page-title">我的书架</h1>
        <p class="mt-2 max-w-2xl text-sub leading-relaxed text-ink-soft">
          <span class="font-semibold text-ink">{{ me?.username }}</span> 的藏书。
          收藏喜欢的书，首页推荐和 AI 导读都会更懂你；也可以随时移出已经读完的书。
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <div class="flex items-center gap-0.5 rounded-full bg-paper-soft p-1 ring-1 ring-ink/5" role="group" aria-label="书架显示方式">
          <button
            type="button"
            class="flex h-8 items-center gap-1.5 rounded-full px-3 text-caption font-medium transition-all duration-150"
            :class="viewMode === 'grid' ? 'bg-paper-card text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            :aria-pressed="viewMode === 'grid'"
            @click="setView('grid')"
          >
            <LayoutGrid class="h-3.5 w-3.5" /> 网格
          </button>
          <button
            type="button"
            class="flex h-8 items-center gap-1.5 rounded-full px-3 text-caption font-medium transition-all duration-150"
            :class="viewMode === 'spine' ? 'bg-paper-card text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            :aria-pressed="viewMode === 'spine'"
            @click="setView('spine')"
          >
            <LibraryBig class="h-3.5 w-3.5" /> 书脊
          </button>
        </div>
        <RouterLink to="/" class="btn-ghost h-9 !px-3.5 text-[13px]">去首页发现</RouterLink>
        <RouterLink to="/chat" class="btn-primary h-9 !px-3.5 text-[13px]"><Sparkles class="h-4 w-4" /> 让 AI 荐书</RouterLink>
      </div>
    </div>

    <!-- 来源说明：小圆点 + 一句话 -->
    <p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-caption text-ink-faint">
      <span class="inline-flex items-center gap-1.5"><span class="h-1.5 w-1.5 rounded-full bg-brand-600" />历史收藏：读过并打高分的书</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-1.5 w-1.5 rounded-full bg-amber-500" />手动收藏：在书卡或详情里自己加的书</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-1.5 w-1.5 rounded-full bg-info-500" />AI 助手添加：让 AI 导读员加进来的书</span>
    </p>

    <!-- 读者版阅读构成：只给读者看的自我认知，不做技术指标 -->
    <ReadingComposition
      v-if="!shelf.loading && !shelf.error && shelf.items.length"
      :items="shelf.items"
      class="mt-7"
    />

    <!-- 筛选 -->
    <div class="mt-7 flex flex-wrap items-center gap-2">
      <button
        v-for="t in filterTabs"
        :key="t.key"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-caption font-medium transition duration-150 ease-smooth"
        :class="filter === t.key ? 'border-brand-600 bg-brand-700 text-white' : 'border-ink/10 bg-paper-card/80 text-ink-soft hover:border-brand-300 hover:text-brand-700'"
        @click="filter = t.key"
      >
        <span class="h-1.5 w-1.5 rounded-full" :class="filter === t.key ? 'bg-paper-card/80' : t.dot" />
        {{ t.label }}
        <span class="tabular-nums opacity-80">{{ t.count }}</span>
      </button>
      <span class="ml-auto text-caption text-ink-faint">
        共 <span class="font-semibold text-ink tabular-nums">{{ shelf.total }}</span> 本
        <template v-if="filter !== 'all'"> · 当前筛选 {{ filtered.length }} 本</template>
      </span>
    </div>

    <!-- 加载中 -->
    <div v-if="shelf.loading" class="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4" aria-busy="true">
      <div v-for="n in 4" :key="n" class="rounded-card bg-paper-card p-3.5 shadow-card ring-1 ring-ink/5">
        <div class="shimmer mx-auto aspect-[2/3] w-[108px] rounded-r-lg rounded-l-[3px]" />
        <div class="mt-3 space-y-2">
          <div class="shimmer h-4 w-4/5 rounded" />
          <div class="shimmer h-3 w-1/2 rounded" />
          <div class="shimmer h-3 w-2/5 rounded" />
        </div>
      </div>
    </div>

    <!-- 错误 -->
    <div v-else-if="shelf.error" class="card mt-4 flex flex-col items-center gap-3 px-6 py-12 text-center">
      <AlertCircle class="h-6 w-6 text-danger-500" />
      <p class="text-sm text-ink-soft">{{ shelf.error }}</p>
      <button type="button" class="btn-primary" @click="loadShelf">重新加载书架</button>
    </div>

    <!-- 空书架 -->
    <div v-else-if="!shelf.items.length" class="card mt-4">
      <EmptyState
        :icon="Bookmark"
        title="书架还是空的"
        desc="去首页「换一批」收藏几本感兴趣的书，或者到 AI 导读对导读员说“推荐两本推理小说，把第二本加到书架”。"
      >
        <div class="flex flex-wrap items-center justify-center gap-2">
          <RouterLink to="/" class="btn-primary">去首页发现</RouterLink>
          <RouterLink to="/chat" class="btn-ghost"><Sparkles class="h-4 w-4" /> 去 AI 导读</RouterLink>
        </div>
      </EmptyState>
    </div>

    <!-- 筛选为空 -->
    <div v-else-if="!filtered.length" class="card mt-4">
      <EmptyState
        :icon="Bookmark"
        :title="`还没有「${filterTabs.find((t) => t.key === filter)?.label}」的书`"
        desc="换一个来源看看，或在首页、AI 导读里把书加进来。"
      >
        <button type="button" class="btn-primary" @click="filter = 'all'">查看全部藏书</button>
      </EmptyState>
    </div>

    <!-- 网格视图（与首页书卡视觉一致） -->
    <div v-else-if="viewMode === 'grid'" class="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
      <article
        v-for="item in filtered"
        :key="item.book_id"
        class="group relative flex flex-col rounded-card bg-paper-card p-3.5 shadow-card ring-1 ring-ink/5 transition duration-200 ease-smooth hover:-translate-y-0.5 hover:shadow-lift"
      >
        <button
          type="button"
          class="mx-auto rounded-md"
          :aria-label="`查看《${item.book.title}》详情`"
          @click="openBook(item.book.id)"
        >
          <BookCover
            :book="item.book"
            size="rank"
            class="transition-transform duration-300 ease-smooth group-hover:scale-[1.03]"
          />
        </button>

        <!-- 移出：弱化为图标按钮，hover / 聚焦才显色 -->
        <button
          type="button"
          class="absolute right-2 top-2 flex h-8 w-8 items-center justify-center rounded-full bg-paper-card/90 text-ink-faint opacity-0 shadow-card ring-1 ring-ink/5 transition duration-150 hover:text-danger-600 focus-visible:opacity-100 group-hover:opacity-100 disabled:opacity-50"
          :aria-label="`移出《${item.book.title}》`"
          title="移出书架"
          :disabled="removingId === item.book_id"
          @click="remove(item)"
        >
          <Loader2 v-if="removingId === item.book_id" class="h-3.5 w-3.5 animate-spin" />
          <Trash2 v-else class="h-3.5 w-3.5" />
        </button>

        <h3
          class="mt-3 cursor-pointer font-serif text-[14.5px] font-bold leading-snug text-ink transition-colors line-clamp-2 group-hover:text-brand-700"
          @click="openBook(item.book.id)"
        >
          {{ item.book.title }}
        </h3>
        <p class="mt-1 truncate text-caption text-ink-faint">{{ item.book.author }}</p>
        <div class="mt-1.5 flex min-h-[1.25rem] items-center gap-1 text-caption">
          <template v-if="item.book.rating > 0">
            <Star class="h-3 w-3 fill-amber-400 text-amber-400" />
            <span class="font-semibold text-ink tabular-nums">{{ formatStar(item.book.rating) }}</span>
          </template>
          <span v-else class="text-ink-faint">暂无评分</span>
        </div>
        <div class="mt-auto flex items-center gap-1.5 pt-3 text-caption text-ink-faint">
          <span class="h-1.5 w-1.5 shrink-0 rounded-full" :class="sourceDot[item.source] || 'bg-ink/30'" />
          <span>{{ SHELF_SOURCE_META[item.source]?.label || item.source }}</span>
          <span class="ml-auto truncate tabular-nums">{{ item.added_at }}</span>
        </div>
      </article>
    </div>

    <!-- 书脊视图：一层层立在木质层板上，点击书脊即可「抽出」到右侧抽屉 -->
    <div v-else class="mt-8 space-y-9">
      <div v-for="(row, ri) in spineRows" :key="ri" class="spine-row">
        <div class="spine-case">
          <div class="flex items-end justify-center gap-[6px] px-4">
            <div v-for="item in row" :key="item.book_id" class="group relative">
              <button
                type="button"
                class="spine-book"
                :class="{ 'is-pulling': pullingId === item.book_id }"
                :style="spineStyle(item.book)"
                :title="`《${item.book.title}》 · ${item.book.author}`"
                :aria-label="`抽出《${item.book.title}》查看详情`"
                @click="pullBook(item)"
              >
                <span class="spine-band" />
                <span class="spine-title font-serif">{{ spineTitle(item.book.title) }}</span>
                <span class="spine-dot" :class="sourceDot[item.source] || 'bg-ink/30'" />
              </button>

              <button
                type="button"
                class="absolute -right-2 -top-2 z-10 flex h-6 w-6 items-center justify-center rounded-full bg-paper-card text-ink-faint opacity-0 shadow-card ring-1 ring-ink/10 transition duration-150 hover:text-danger-600 focus-visible:opacity-100 group-hover:opacity-100 disabled:opacity-40"
                :aria-label="`移出《${item.book.title}》`"
                title="移出书架"
                :disabled="removingId === item.book_id"
                @click.stop="remove(item)"
              >
                <Loader2 v-if="removingId === item.book_id" class="h-3 w-3 animate-spin" />
                <X v-else class="h-3 w-3" />
              </button>
            </div>
          </div>
        </div>
        <!-- 层板本体 -->
        <div class="spine-board">
          <span class="absolute inset-x-0 top-0 h-px bg-white/40" />
        </div>
      </div>

      <p class="text-center text-caption text-ink-faint">点击任意书脊，会从右侧「抽出」这本书的详情。</p>
    </div>
  </div>
</template>

<style scoped>
.spine-case {
  position: relative;
  border-radius: 10px 10px 0 0;
  padding: 30px 10px 0;
  background:
    linear-gradient(180deg, rgb(120 90 55 / 0.14), rgb(120 90 55 / 0.05) 55%, rgb(120 90 55 / 0.1)),
    linear-gradient(180deg, rgb(var(--c-paper-deep)), rgb(var(--c-paper-soft)));
  box-shadow:
    inset 0 14px 22px -18px rgba(60, 40, 20, 0.6),
    inset 0 0 0 1px rgb(var(--c-ink) / 0.04);
}

:global(.dark) .spine-case {
  background:
    linear-gradient(180deg, rgb(0 0 0 / 0.28), rgb(0 0 0 / 0.1) 55%, rgb(0 0 0 / 0.2)),
    linear-gradient(180deg, rgb(var(--c-paper-deep)), rgb(var(--c-paper-soft)));
  box-shadow: inset 0 14px 22px -18px rgba(0, 0, 0, 0.8), inset 0 0 0 1px rgb(var(--c-ink) / 0.05);
}

.spine-book {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-start;
  gap: 10px;
  padding: 16px 2px 12px;
  border-radius: 4px 4px 2px 2px;
  cursor: pointer;
  transform-origin: bottom center;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), filter 0.2s ease, box-shadow 0.24s ease;
  outline: none;
  overflow: hidden;
}

.spine-book:hover,
.spine-book:focus-visible {
  transform: translateY(-10px) rotate(-1.2deg);
  filter: brightness(1.06);
  z-index: 5;
}

.spine-book.is-pulling {
  animation: spine-pull 0.62s cubic-bezier(0.22, 1, 0.36, 1) both;
  z-index: 6;
}

@keyframes spine-pull {
  0% {
    transform: translateY(0) rotate(0deg);
  }
  45% {
    transform: translateY(-42px) rotate(-4deg) scale(1.03);
  }
  100% {
    transform: translateY(-18px) rotate(-2deg);
  }
}

/* 书脊上下的压印横线 */
.spine-band {
  width: 64%;
  height: 5px;
  flex-shrink: 0;
  border-top: 1px solid currentColor;
  border-bottom: 1px solid currentColor;
  opacity: 0.42;
  box-shadow: 0 1px 0 rgb(0 0 0 / 0.15);
}

.spine-title {
  writing-mode: vertical-rl;
  text-orientation: upright;
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  line-height: 1.1;
  max-height: 150px;
  overflow: hidden;
  text-shadow: 0 1px 0 rgb(0 0 0 / 0.25);
  opacity: 0.95;
}

.spine-dot {
  position: absolute;
  bottom: 12px;
  left: 50%;
  width: 5px;
  height: 5px;
  margin-left: -2.5px;
  border-radius: 9999px;
  box-shadow: 0 0 0 1px rgb(255 255 255 / 0.35);
}

.spine-board {
  position: relative;
  height: 12px;
  border-radius: 2px;
  background: linear-gradient(to bottom, #b8966d, #a07c52 45%, #7d5f3d);
  box-shadow:
    0 12px 16px -10px rgba(60, 40, 20, 0.6),
    inset 0 -1px 0 rgba(60, 40, 20, 0.35);
}

@media (prefers-reduced-motion: reduce) {
  .spine-book,
  .spine-book.is-pulling {
    transition: none;
    animation: none;
  }
  .spine-book:hover,
  .spine-book:focus-visible {
    transform: none;
  }
}
</style>
