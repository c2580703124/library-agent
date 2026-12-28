<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import {
  Bookmark,
  Trash2,
  Loader2,
  AlertCircle,
  Sparkles,
  ArrowRight,
  History,
  MousePointerClick,
  Bot,
  Info,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser, openBook, removeBookFromShelf, showToast } from '@/store/app'
import { SHELF_SOURCE_META } from '@/utils/category'
import BookCover from '@/components/BookCover.vue'
import StarRating from '@/components/StarRating.vue'
import EmptyState from '@/components/EmptyState.vue'

const me = computed(() => currentUser())
const shelf = ref({ loading: true, error: '', items: [], total: 0 })
const filter = ref('all')
const removingId = ref(null)

const sourceTone = {
  seed: { badge: 'border-brand-200 bg-brand-50 text-brand-700', dot: 'bg-brand-600', icon: History },
  manual: { badge: 'border-amber-200 bg-amber-100/70 text-amber-600', dot: 'bg-amber-500', icon: MousePointerClick },
  agent: { badge: 'border-violet-200 bg-violet-50 text-violet-700', dot: 'bg-violet-500', icon: Bot },
}

const counts = computed(() => {
  const base = { all: shelf.value.items.length, seed: 0, manual: 0, agent: 0 }
  for (const it of shelf.value.items) base[it.source] = (base[it.source] || 0) + 1
  return base
})

const filtered = computed(() =>
  filter.value === 'all' ? shelf.value.items : shelf.value.items.filter((it) => it.source === filter.value),
)

const filterTabs = computed(() => [
  { key: 'all', label: '全部藏书', count: counts.value.all, dot: 'bg-ink/40', icon: Bookmark },
  { key: 'seed', label: '历史收藏', count: counts.value.seed, dot: 'bg-brand-600', icon: History },
  { key: 'manual', label: '手动收藏', count: counts.value.manual, dot: 'bg-amber-500', icon: MousePointerClick },
  { key: 'agent', label: 'AI 助手添加', count: counts.value.agent, dot: 'bg-violet-500', icon: Bot },
])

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
watch(() => [store.currentUserId, store.shelfVersion], ([uid], old) => {
  if (!uid) return
  filter.value = 'all'
  loadShelf()
})
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 标题 -->
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">个人收藏 · 画像来源</p>
        <h1 class="mt-1 font-serif text-2xl font-bold tracking-tight text-ink sm:text-3xl">我的书架</h1>
        <p class="mt-2 max-w-2xl text-[13px] leading-relaxed text-ink-soft">
          当前用户 <span class="font-semibold text-ink">{{ me?.username }}</span> 的藏书。
          书架既是首页三路融合推荐的兴趣来源，也是 AI 导读舱生成推荐与隐私开关 <code class="rounded bg-ink/5 px-1">use_profile</code> 的依据。
        </p>
      </div>
      <div class="flex items-center gap-2">
        <RouterLink to="/" class="btn-ghost">去首页发现</RouterLink>
        <RouterLink to="/chat" class="btn-primary"><Sparkles class="h-4 w-4" /> 让 AI 荐书</RouterLink>
      </div>
    </div>

    <!-- 来源说明 -->
    <div class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-2xl border border-ink/5 bg-paper-card/70 px-4 py-3 text-[12px] text-ink-soft">
      <span class="inline-flex items-center gap-1.5 font-medium text-ink"><Info class="h-3.5 w-3.5 text-brand-600" /> 藏书来源徽章</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-2 w-2 rounded-full bg-brand-600" />历史收藏（seed）：真实高分记录的初始书架</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-2 w-2 rounded-full bg-amber-500" />手动收藏（manual）：页面上手动加入</span>
      <span class="inline-flex items-center gap-1.5"><span class="h-2 w-2 rounded-full bg-violet-500" />AI 助手添加（agent）：在导读舱对话中加入</span>
    </div>

    <!-- 筛选 -->
    <div class="mt-5 flex flex-wrap items-center gap-2">
      <button
        v-for="t in filterTabs"
        :key="t.key"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12.5px] font-medium transition-colors"
        :class="filter === t.key ? 'border-brand-600 bg-brand-700 text-white' : 'border-ink/10 bg-white/80 text-ink-soft hover:border-brand-300 hover:text-brand-700'"
        @click="filter = t.key"
      >
        <span class="h-1.5 w-1.5 rounded-full" :class="filter === t.key ? 'bg-white/80' : t.dot" />
        {{ t.label }}
        <span class="tabular-nums opacity-80">{{ t.count }}</span>
      </button>
      <span class="ml-auto text-[12px] text-ink-faint">
        共 <span class="font-semibold text-ink tabular-nums">{{ shelf.total }}</span> 本
        <template v-if="filter !== 'all'"> · 当前筛选 {{ filtered.length }} 本</template>
      </span>
    </div>

    <!-- 加载中 -->
    <div v-if="shelf.loading" class="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
      <div v-for="n in 4" :key="n" class="card flex animate-pulse gap-4 p-4">
        <div class="aspect-[2/3] w-24 shrink-0 rounded-lg bg-ink/10" />
        <div class="flex-1 space-y-2.5 pt-1">
          <div class="h-4 w-20 rounded bg-ink/10" />
          <div class="h-5 w-3/5 rounded bg-ink/10" />
          <div class="h-3 w-2/5 rounded bg-ink/5" />
          <div class="h-3 w-full rounded bg-ink/5" />
          <div class="h-3 w-4/5 rounded bg-ink/5" />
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
        desc="去首页「换一批」收藏几本感兴趣的书，或者到 AI 导读舱对导读员说“推荐两本推理小说，把第二本加到书架”。"
      >
        <div class="flex flex-wrap items-center justify-center gap-2">
          <RouterLink to="/" class="btn-primary">去首页发现</RouterLink>
          <RouterLink to="/chat" class="btn-ghost"><Sparkles class="h-4 w-4" /> 去 AI 导读舱</RouterLink>
        </div>
      </EmptyState>
    </div>

    <!-- 筛选为空 -->
    <div v-else-if="!filtered.length" class="card mt-4">
      <EmptyState
        :icon="Bookmark"
        :title="`还没有「${filterTabs.find((t) => t.key === filter)?.label}」的书`"
        desc="换一个来源看看，或在首页 / 导读舱里把书加进来。"
      >
        <button type="button" class="btn-primary" @click="filter = 'all'">查看全部藏书</button>
      </EmptyState>
    </div>

    <!-- 藏书列表 -->
    <div v-else class="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
      <article v-for="item in filtered" :key="item.book_id" class="card card-hover flex gap-4 p-4">
        <button
          type="button"
          class="shrink-0 self-start rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400"
          :aria-label="`查看《${item.book.title}》详情`"
          @click="openBook(item.book.id)"
        >
          <BookCover :book="item.book" size="md" />
        </button>

        <div class="flex min-w-0 flex-1 flex-col">
          <div class="flex flex-wrap items-center gap-1.5">
            <span
              class="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-semibold"
              :class="sourceTone[item.source]?.badge"
            >
              <component :is="sourceTone[item.source]?.icon || Bookmark" class="h-3 w-3" />
              {{ SHELF_SOURCE_META[item.source]?.label || item.source }}
            </span>
            <span class="text-[11px] text-ink-faint tabular-nums">{{ item.added_at }}</span>
            <span class="ml-auto text-[11px] text-ink-faint tabular-nums">#{{ item.book.id }}</span>
          </div>

          <h3
            class="mt-1.5 cursor-pointer font-serif text-[16px] font-bold leading-snug text-ink transition-colors line-clamp-2 hover:text-brand-700"
            @click="openBook(item.book.id)"
          >
            {{ item.book.title }}
          </h3>
          <p class="mt-1 truncate text-xs text-ink-faint">
            {{ item.book.author }} · {{ item.book.publisher || '出版不详' }}
            <template v-if="item.book.publish_year"> · {{ item.book.publish_year }}</template>
          </p>
          <div class="mt-1.5 flex flex-wrap items-center gap-2">
            <StarRating :value="item.book.rating" size="sm" :count="item.book.rating_count" />
            <span class="rounded bg-ink/5 px-1.5 py-0.5 text-[10.5px] font-medium text-ink-soft">{{ item.book.category }}</span>
          </div>

          <p class="mt-2 text-[12.5px] leading-relaxed text-ink-soft line-clamp-2">{{ item.book.summary }}</p>

          <div class="mt-auto flex items-center gap-2 pt-3">
            <button type="button" class="btn-ghost !px-3 !py-1.5 text-[12px]" @click="openBook(item.book.id)">
              查看详情与短评 <ArrowRight class="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              class="btn !ml-auto !px-2.5 !py-1.5 text-[12px] text-danger-500 hover:bg-danger-50"
              :disabled="removingId === item.book_id"
              @click="remove(item)"
            >
              <Loader2 v-if="removingId === item.book_id" class="h-3.5 w-3.5 animate-spin" />
              <Trash2 v-else class="h-3.5 w-3.5" />
              {{ removingId === item.book_id ? '移除中…' : '移出书架' }}
            </button>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>
