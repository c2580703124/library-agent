<script setup>
import { onMounted, ref, watch } from 'vue'
import { Trophy, Star, Flame, AlertCircle } from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, openBook } from '@/store/app'
import { formatStar, friendlyError } from '@/utils/format'
import BookCover from '@/components/BookCover.vue'
import SkeletonCard from '@/components/SkeletonCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import CategoryPicker from '@/components/CategoryPicker.vue'

const tabs = [
  { key: 'weighted', label: '综合口碑榜', icon: Trophy, hint: '综合读者评分与评分人数排序，口碑稳定、值得一读。' },
  { key: 'rating', label: '高分榜', icon: Star, hint: '按读者平均星级排序，仅展示有一定评分数量的书。' },
  { key: 'popular', label: '热度榜', icon: Flame, hint: '按阅读与评分热度排序，看看大家最近都在读什么。' },
]

// 前三名：金 / 银 / 铜
const podiumTone = ['text-amber-500', 'text-[#8a94a0]', 'text-[#b0703c]']

const activeTab = ref('weighted')
const category = ref('')
const ranking = ref({ loading: true, error: '', books: [] })

async function loadRankings() {
  ranking.value = { loading: true, error: '', books: [] }
  try {
    const data = await api.getRankings({
      type: activeTab.value,
      category: category.value || null,
      limit: 18,
      user_id: store.currentUserId,
    })
    ranking.value = { loading: false, error: '', books: data.books || [] }
  } catch (err) {
    ranking.value = { loading: false, error: friendlyError(err, '榜单加载', '请点下方按钮重新加载'), books: [] }
  }
}

onMounted(loadRankings)
watch([activeTab, category, () => store.currentUserId], loadRankings)
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">发现好书</p>
        <h1 class="page-title">馆藏榜单</h1>
        <p class="mt-2 max-w-2xl text-sub leading-relaxed text-ink-soft">
          看看大家最近都在读什么。榜单根据读者的真实评分与阅读热度更新。
        </p>
      </div>
      <RouterLink to="/search" class="btn-ghost h-9 !px-3.5 text-[13px]">去搜索更多书</RouterLink>
    </div>

    <!-- 榜单 Tab（下划线滑动指示器）+ 类目弹出筛选 -->
    <div class="mt-5 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-ink/10">
      <div class="flex items-center gap-5 sm:gap-7" role="tablist" aria-label="榜单类型">
        <button
          v-for="t in tabs"
          :key="t.key"
          type="button"
          role="tab"
          :aria-selected="activeTab === t.key"
          class="relative -mb-px flex items-center gap-1.5 pb-3 pt-1 text-sub font-medium transition-colors duration-150"
          :class="activeTab === t.key ? 'text-brand-800' : 'text-ink-faint hover:text-ink'"
          @click="activeTab = t.key"
        >
          <component :is="t.icon" class="h-4 w-4" />
          {{ t.label }}
          <span
            class="absolute inset-x-0 -bottom-px h-[2px] origin-left rounded-full bg-brand-700 transition-all duration-220 ease-smooth"
            :class="activeTab === t.key ? 'scale-x-100 opacity-100' : 'scale-x-0 opacity-0'"
          />
        </button>
      </div>
      <CategoryPicker v-model="category" class="mb-2.5" aria-label="按类目筛选" />
    </div>

    <p class="mt-3 text-caption leading-relaxed text-ink-faint">
      {{ tabs.find((t) => t.key === activeTab)?.hint }}
      <span v-if="category"> 当前只看「{{ category }}」类。</span>
    </p>

    <!-- 加载骨架 -->
    <div v-if="ranking.loading" class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true">
      <SkeletonCard v-for="n in 6" :key="n" />
    </div>

    <!-- 错误 -->
    <div
      v-else-if="ranking.error"
      class="mt-4 flex flex-col items-center gap-3 rounded-2xl border border-dashed border-ink/10 px-6 py-10 text-center"
    >
      <AlertCircle class="h-6 w-6 text-danger-500" />
      <p class="text-sm text-ink-soft">{{ ranking.error }}</p>
      <button type="button" class="btn-primary" @click="loadRankings">重新加载榜单</button>
    </div>

    <!-- 空 -->
    <EmptyState
      v-else-if="!ranking.books.length"
      :icon="Trophy"
      class="mt-2"
      title="这个类目暂时没有上榜图书"
      desc="换一个类目，或切换到其他榜单试试。"
    />

    <template v-else>
      <!-- Top 3：领奖台式展示 -->
      <div class="mt-5 grid gap-4 md:grid-cols-3" aria-label="前三名">
        <button
          v-for="(b, i) in ranking.books.slice(0, 3)"
          :key="b.id"
          type="button"
          class="group relative flex flex-col items-center rounded-2xl bg-paper-card px-4 pb-5 pt-6 text-center shadow-card ring-1 ring-ink/5 transition duration-200 ease-smooth hover:-translate-y-1 hover:shadow-lift"
          @click="openBook(b.id)"
        >
          <span
            class="absolute left-4 top-3 font-serif text-[40px] font-bold leading-none tabular-nums"
            :class="podiumTone[i]"
          >{{ i + 1 }}</span>
          <BookCover
            :book="b"
            size="rank"
            :eager="i === 0"
            class="mt-2 transition-transform duration-300 ease-smooth group-hover:scale-[1.03]"
          />
          <h3 class="mt-4 w-full font-serif text-h3 font-bold leading-snug text-ink transition-colors group-hover:text-brand-700 line-clamp-2">
            {{ b.title }}
          </h3>
          <p class="mt-1 w-full truncate text-caption text-ink-faint">{{ b.author }}</p>
          <div class="mt-2 flex items-center gap-1 text-caption">
            <Star class="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            <span class="font-semibold text-ink tabular-nums">{{ formatStar(b.rating) }}</span>
            <span v-if="b.rating_count" class="text-ink-faint tabular-nums">· {{ b.rating_count }} 人评</span>
          </div>
        </button>
      </div>

      <!-- 第 4 名之后：紧凑横向行 -->
      <div class="mt-5 grid gap-2.5 md:grid-cols-2">
        <button
          v-for="(b, i) in ranking.books.slice(3)"
          :key="b.id"
          type="button"
          class="flex w-full items-center gap-3 rounded-xl bg-paper-card px-3 py-2.5 text-left shadow-card ring-1 ring-ink/5 transition duration-150 ease-smooth hover:-translate-y-0.5 hover:shadow-lift hover:ring-brand-200"
          @click="openBook(b.id)"
        >
          <span class="w-6 shrink-0 text-center font-serif text-[15px] font-bold text-ink-faint tabular-nums">{{ i + 4 }}</span>
          <BookCover :book="b" size="xxs" />
          <span class="min-w-0 flex-1">
            <span class="block truncate font-serif text-[14px] font-bold text-ink">{{ b.title }}</span>
            <span class="mt-0.5 block truncate text-caption text-ink-faint">{{ b.author }}</span>
          </span>
          <span class="flex shrink-0 items-center gap-1 text-caption">
            <Star class="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            <span class="font-semibold text-ink tabular-nums">{{ formatStar(b.rating) }}</span>
          </span>
        </button>
      </div>
    </template>
  </div>
</template>
