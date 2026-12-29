<script setup>
import { computed, ref, watch } from 'vue'
import { Plus, Check, Sparkles, Star } from 'lucide-vue-next'
import BookCover from './BookCover.vue'
import { store, addBookToShelf, openBook, showToast } from '@/store/app'
import { formatStar, highlightParts } from '@/utils/format'

const props = defineProps({
  book: { type: Object, required: true },
  // AI 导读内嵌书卡的 #1 #2 #3 编号角标
  badgeIndex: { type: Number, default: null },
  showReason: { type: Boolean, default: true },
  // 搜索页命中高亮：由查询词 + 命中的类目词拼成（空格分隔）
  highlight: { type: String, default: '' },
  // 首屏前几张封面 eager 加载
  eager: { type: Boolean, default: false },
})

const adding = ref(false)
const justAdded = ref(false)
const inShelf = computed(() => store.shelfIds.includes(Number(props.book.id)))

const titleParts = computed(() => highlightParts(props.book.title, props.highlight))
const metaParts = computed(() =>
  highlightParts(`${props.book.author || '未知作者'} · ${props.book.category || ''}`, props.highlight),
)

watch(
  () => props.book.id,
  () => {
    justAdded.value = false
  },
)

async function add() {
  if (adding.value) return
  adding.value = true
  try {
    const res = await addBookToShelf(props.book.id, 'manual')
    if (res?.action === 'added') {
      justAdded.value = true
      setTimeout(() => (justAdded.value = false), 1400)
    }
  } catch (err) {
    showToast(err?.message || '加入书架失败，请稍后再试', 'error')
  } finally {
    adding.value = false
  }
}

function open() {
  openBook(props.book.id)
}

function onCardClick(e) {
  if (e.target.closest('button, a')) return
  open()
}
</script>

<template>
  <article
    class="group relative flex cursor-pointer flex-col rounded-card bg-paper-card p-4 shadow-card ring-1 ring-ink/5 transition duration-200 ease-smooth hover:-translate-y-0.5 hover:shadow-lift active:scale-[0.995]"
    @click="onCardClick"
  >
    <div class="flex gap-3.5">
      <button
        type="button"
        class="relative shrink-0 self-start rounded-md"
        :aria-label="`查看《${book.title}》详情`"
        @click.stop="open"
      >
        <BookCover
          :book="book"
          size="sm"
          :eager="eager"
          class="transition-transform duration-300 ease-smooth group-hover:scale-[1.03]"
        />
        <span
          v-if="badgeIndex"
          class="absolute -right-2 -top-2 z-10 flex h-6 min-w-6 items-center justify-center rounded-full bg-brand-700 px-1 text-micro font-bold text-white shadow-md ring-2 ring-white"
        >
          #{{ badgeIndex }}
        </span>
      </button>

      <div class="flex min-w-0 flex-1 flex-col">
        <h3
          class="font-serif text-[15.5px] font-bold leading-snug text-ink transition-colors duration-150 group-hover:text-brand-700 line-clamp-2"
          :title="book.title"
        >
          <template v-for="(p, i) in titleParts" :key="i">
            <mark v-if="p.hit" class="rounded bg-amber-100 px-0.5 text-amber-900">{{ p.text }}</mark>
            <template v-else>{{ p.text }}</template>
          </template>
        </h3>
        <p class="mt-1 truncate text-caption text-ink-faint">
          <template v-for="(p, i) in metaParts" :key="i">
            <mark v-if="p.hit" class="rounded bg-amber-100 px-0.5 text-amber-900">{{ p.text }}</mark>
            <template v-else>{{ p.text }}</template>
          </template>
        </p>

        <div class="mt-1.5 flex items-center gap-1 text-caption">
          <template v-if="book.rating > 0">
            <Star class="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            <span class="font-semibold text-ink tabular-nums">{{ formatStar(book.rating) }}</span>
            <span v-if="book.rating_count" class="text-ink-faint tabular-nums">· {{ book.rating_count }} 人评</span>
          </template>
          <span v-else class="text-ink-faint">暂无评分</span>
        </div>

        <p
          v-if="showReason && book.reason"
          class="mt-2 flex items-start gap-1.5 text-[12.5px] leading-snug text-ink-soft"
          :title="book.reason"
        >
          <Sparkles class="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
          <span class="truncate">{{ book.reason }}</span>
        </p>
      </div>
    </div>

    <div class="mt-auto flex items-center gap-2 pt-3.5">
      <button
        v-if="!inShelf"
        type="button"
        class="btn-primary h-9 flex-1 !py-0 text-[13px]"
        :disabled="adding"
        @click.stop="add"
      >
        <Plus class="h-4 w-4" />
        {{ adding ? '加入中…' : '加入书架' }}
      </button>
      <span
        v-else
        class="btn h-9 flex-1 cursor-default !py-0 text-[13px] transition-colors duration-200"
        :class="justAdded ? 'border border-success-200 bg-success-50 text-success-700' : 'border border-brand-200 bg-brand-50 text-brand-700'"
      >
        <Check class="h-4 w-4" />
        {{ justAdded ? '已加入' : '已在书架' }}
      </span>
    </div>
  </article>
</template>
