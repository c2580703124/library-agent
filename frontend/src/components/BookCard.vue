<script setup>
import { computed, ref } from 'vue'
import { Plus, Check, Sparkles } from 'lucide-vue-next'
import BookCover from './BookCover.vue'
import StarRating from './StarRating.vue'
import { categoryTheme } from '@/utils/category'
import { store, addBookToShelf, openBook, showToast } from '@/store/app'

const props = defineProps({
  book: { type: Object, required: true },
  // AI 导读舱内嵌书卡的 #1 #2 #3 编号角标
  badgeIndex: { type: Number, default: null },
  showReason: { type: Boolean, default: true },
  showWeighted: { type: Boolean, default: false },
})

const adding = ref(false)
const theme = computed(() => categoryTheme(props.book.category))
const inShelf = computed(() => store.shelfIds.includes(Number(props.book.id)))

async function add() {
  if (adding.value) return
  adding.value = true
  try {
    await addBookToShelf(props.book.id, 'manual')
  } catch (err) {
    showToast(err?.message || '加入书架失败，请稍后再试', 'error')
  } finally {
    adding.value = false
  }
}

function open() {
  openBook(props.book.id)
}
</script>

<template>
  <article class="card card-hover flex flex-col p-4">
    <div class="flex gap-3.5">
      <button
        type="button"
        class="relative shrink-0 self-start rounded-md focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400"
        :aria-label="`查看《${book.title}》详情`"
        @click="open"
      >
        <BookCover :book="book" size="sm" />
        <span
          v-if="badgeIndex"
          class="absolute -left-2 -top-2 flex h-6 min-w-6 items-center justify-center rounded-full bg-brand-700 px-1 text-[11px] font-bold text-white shadow-md ring-2 ring-white"
        >
          #{{ badgeIndex }}
        </span>
      </button>

      <div class="flex min-w-0 flex-1 flex-col">
        <div class="flex items-center gap-1.5">
          <span
            class="inline-flex items-center rounded-md px-1.5 py-0.5 text-[11px] font-semibold"
            :style="{ backgroundColor: theme.soft, color: theme.text }"
          >
            {{ book.category }}
          </span>
          <span v-if="showWeighted" class="ml-auto text-[10px] font-medium text-amber-600 tabular-nums">
            加权 {{ Number(book.weighted_score || 0).toFixed(2) }}
          </span>
          <span v-else-if="book.match_score" class="ml-auto text-[10px] font-medium text-ink-faint tabular-nums">
            匹配 {{ Math.round(book.match_score * 100) }}%
          </span>
        </div>

        <h3
          class="mt-1.5 cursor-pointer font-serif text-[15px] font-bold leading-snug text-ink transition-colors line-clamp-2 hover:text-brand-700"
          :title="book.title"
          @click="open"
        >
          {{ book.title }}
        </h3>
        <p class="mt-1 truncate text-xs text-ink-faint">
          {{ book.author || '未知作者' }}· {{ book.publisher || '出版不详' }}<template v-if="book.publish_year"> · {{ book.publish_year }}</template>
        </p>
        <div class="mt-1.5">
          <StarRating :value="book.rating" size="sm" :count="book.rating_count" />
        </div>
      </div>
    </div>

    <p class="mt-3 text-[13px] leading-relaxed text-ink-soft line-clamp-2">{{ book.summary }}</p>

    <div
      v-if="showReason && book.reason"
      class="mt-3 flex items-start gap-1.5 rounded-xl bg-brand-50 px-3 py-2 text-xs leading-relaxed text-brand-800"
    >
      <Sparkles class="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <span>{{ book.reason }}</span>
    </div>

    <div class="mt-auto flex items-center gap-2 pt-3.5">
      <button
        v-if="!inShelf"
        type="button"
        class="btn-primary flex-1 !py-2 text-[13px]"
        :disabled="adding"
        @click="add"
      >
        <Plus class="h-4 w-4" />
        {{ adding ? '加入中…' : '加入书架' }}
      </button>
      <span
        v-else
        class="btn flex-1 cursor-default border border-brand-200 bg-brand-50 !py-2 text-[13px] text-brand-700"
      >
        <Check class="h-4 w-4" />
        已在书架
      </span>
      <button type="button" class="btn-ghost !px-3 !py-2 text-[13px]" @click="open">详情</button>
    </div>
  </article>
</template>
