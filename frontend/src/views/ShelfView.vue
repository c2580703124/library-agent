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
  Library,
  X,
  Star,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser, openBook, removeBookFromShelf, showToast } from '@/store/app'
import { SHELF_SOURCE_META } from '@/utils/category'
import { formatStar } from '@/utils/format'
import BookCover from '@/components/BookCover.vue'
import EmptyState from '@/components/EmptyState.vue'

const VIEW_KEY = 'library-agent.shelfView'
const me = computed(() => currentUser())
const shelf = ref({ loading: true, error: '', items: [], total: 0 })
const filter = ref('all')
const removingId = ref(null)
const viewMode = ref(localStorage.getItem(VIEW_KEY) === 'shelf' ? 'shelf' : 'grid')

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

// 层板视图：每 4 本一组立在一层板上
const shelfRows = computed(() => {
  const rows = []
  for (let i = 0; i < filtered.value.length; i += 4) rows.push(filtered.value.slice(i, i + 4))
  return rows
})

const filterTabs = computed(() => [
  { key: 'all', label: '全部藏书', count: counts.value.all, dot: 'bg-ink/40', icon: Bookmark },
  { key: 'seed', label: '历史收藏', count: counts.value.seed, dot: 'bg-brand-600', icon: History },
  { key: 'manual', label: '手动收藏', count: counts.value.manual, dot: 'bg-amber-500', icon: MousePointerClick },
  { key: 'agent', label: 'AI 助手添加', count: counts.value.agent, dot: 'bg-info-500', icon: Bot },
])

function setView(mode) {
  if (viewMode.value === mode) return
  viewMode.value = mode
  localStorage.setItem(VIEW_KEY, mode)
}

async function loadShelf() {
  shelf.value = { ...shelf.value, loading: true, error: '' }
  try {
    const data = await api.getShelf(store.currentUserId)
    shelf.value = { loading: false, error: '', items: data.items || [], total: data.total ?? 0 }
  } catch (err) {
    shelf.value = { loading: false, error: err?.message || '书架加载失败', items: [], total: 0 }
  }
}

async function remove(item) {
  if (removingId.value) return
  removingId.value = item.book_id
  try {
    await removeBookFromShelf(item.book_id)
  } catch (err) {
    showToast(err?.message || '移出书架失败', 'error')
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
            :class="viewMode === 'shelf' ? 'bg-paper-card text-brand-800 shadow-sm' : 'text-ink-soft hover:text-ink'"
            :aria-pressed="viewMode === 'shelf'"
            @click="setView('shelf')"
          >
            <Library class="h-3.5 w-3.5" /> 层板
          </button>
        </div>
        <RouterLink to="/" class="btn-ghost hidden h-9 !px-3.5 text-[13px] sm:inline-flex">去首页发现</RouterLink>
        <RouterLink to="/chat" class="btn-primary h-9 !px-3.5 text-[13px]"><Sparkles class="h-4 w-4" /> 让 AI 荐书</RouterLink>
      </div>
    </div>

    <!-- 来源说明：小圆点 + 一句话 -->
    <p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-caption text-ink-faint">
      <span class="inline-flex items-center gap-1.5"><span class="h-1.5 w-1.5 rounded-full bg-brand-600" />历史收藏：读过并打高分的书</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-1.5 w-1.5 rounded-full bg-amber-500" />手动收藏：在书卡或详情里自己加的书</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-1.5 w-1.5 rounded-full bg-info-500" />AI 助手添加：让 AI 导读员加进来的书</span>
    </p>

    <!-- 筛选 -->
    <div class="mt-5 flex flex-wrap items-center gap-2">
      <button
        v-for="t in filterTabs"
        :key="t.key"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-caption font-medium transition duration-150 ease-smooth"
        :class="filter === t.key ? 'border-brand-600 bg-brand-700 text-white' : 'border-ink/10 bg-white/80 text-ink-soft hover:border-brand-300 hover:text-brand-700'"
        @click="filter = t.key"
      >
        <span class="h-1.5 w-1.5 rounded-full" :class="filter === t.key ? 'bg-white/80' : t.dot" />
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
          class="absolute right-2 top-2 flex h-8 w-8 items-center justify-center rounded-full bg-white/90 text-ink-faint opacity-0 shadow-card ring-1 ring-ink/5 transition duration-150 hover:text-danger-600 focus-visible:opacity-100 group-hover:opacity-100 disabled:opacity-50 max-sm:opacity-100"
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

    <!-- 层板视图：4 本一组立在带阴影的层板上 -->
    <div v-else class="mt-8 space-y-10">
      <div v-for="(row, ri) in shelfRows" :key="ri">
        <div class="flex items-end gap-5 px-1 sm:gap-8">
          <div v-for="item in row" :key="item.book_id" class="group relative w-[84px] pt-2 sm:w-[96px]">
            <button
              type="button"
              class="block w-full rounded-md"
              :aria-label="`查看《${item.book.title}》详情`"
              @click="openBook(item.book.id)"
            >
              <BookCover
                :book="item.book"
                size="shelf"
                class="transition duration-300 ease-smooth group-hover:-translate-y-1.5 group-hover:shadow-lift"
              />
            </button>
            <button
              type="button"
              class="absolute -right-1.5 top-0 flex h-7 w-7 items-center justify-center rounded-full bg-white text-ink-faint opacity-0 shadow-card ring-1 ring-ink/5 transition duration-150 hover:text-danger-600 focus-visible:opacity-100 group-hover:opacity-100 disabled:opacity-50 max-sm:opacity-100"
              :aria-label="`移出《${item.book.title}》`"
              title="移出书架"
              :disabled="removingId === item.book_id"
              @click="remove(item)"
            >
              <Loader2 v-if="removingId === item.book_id" class="h-3 w-3 animate-spin" />
              <X v-else class="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <!-- 层板本体 -->
        <div class="relative h-2.5 rounded-[2px] bg-gradient-to-b from-[#b8966d] via-[#a07c52] to-[#7d5f3d] shadow-[0_10px_14px_-8px_rgba(60,40,20,0.55)]">
          <span class="absolute inset-x-0 top-0 h-px bg-white/35" />
        </div>

        <!-- 层板下的书名与来源 -->
        <div class="mt-2.5 flex gap-5 px-1 sm:gap-8">
          <div v-for="item in row" :key="`label-${item.book_id}`" class="w-[84px] sm:w-[96px]">
            <p class="truncate font-serif text-caption font-bold text-ink" :title="item.book.title">
              {{ item.book.title }}
            </p>
            <p class="mt-0.5 flex items-center gap-1 text-micro text-ink-faint">
              <span class="h-1.5 w-1.5 shrink-0 rounded-full" :class="sourceDot[item.source] || 'bg-ink/30'" />
              <span class="truncate">{{ SHELF_SOURCE_META[item.source]?.label || item.source }}</span>
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
