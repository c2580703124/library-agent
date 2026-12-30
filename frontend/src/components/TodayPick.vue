<script setup>
import { computed, ref, watch } from 'vue'
import { Check, Plus, Quote } from 'lucide-vue-next'
import BookCover from './BookCover.vue'
import { store, addBookToShelf, openBook, showToast } from '@/store/app'
import { formatStar, friendlyError } from '@/utils/format'
import { categoryTheme } from '@/utils/category'
import { withAlpha } from '@/utils/coverColor'
import { createFlyHandle, flyHandleToShelf } from '@/utils/flyToShelf'

const props = defineProps({
  book: { type: Object, required: true },
  // 来自「最近一本在读书（书架最新一本）」还是 @today 的编辑推荐
  fromShelf: { type: Boolean, default: false },
})

const coverRef = ref(null)
const adding = ref(false)
const justAdded = ref(false)
const pickedColor = ref('')
const inShelf = computed(() => store.shelfIds.includes(Number(props.book.id)))
const theme = computed(() => categoryTheme(props.book.category))
const glowColor = computed(() => withAlpha(pickedColor.value || theme.value.accent || '#2f7e6d', 0.42))
const haloStyle = computed(() => ({ background: withAlpha(pickedColor.value || theme.value.from, 0.16) }))

// 一句编辑推荐：优先用书卡已有的推荐理由，否则按类目/口碑拼一句
const editorial = computed(() => {
  const b = props.book
  if (!b) return ''
  if (b.reason) return b.reason
  const r = Number(b.rating || 0)
  const words = r >= 4.5 ? '是馆藏里口碑最稳的一档' : r >= 4 ? '读者口碑一直很扎实' : '适合安静地慢慢读'
  const count = b.rating_count ? `，已有 ${b.rating_count} 位读者打出 ${r.toFixed(1)} 星` : ''
  return `来自「${b.category || '馆藏'}」的${words}${count}。`
})

watch(
  () => props.book?.id,
  () => {
    pickedColor.value = ''
    justAdded.value = false
  },
)

function open() {
  const rect = coverRef.value?.getBoundingClientRect()
  openBook(props.book.id, rect || null)
}

async function add() {
  if (adding.value) return
  adding.value = true
  const flyHandle = createFlyHandle(coverRef.value)
  try {
    const res = await addBookToShelf(props.book.id, 'manual')
    if (res?.action === 'added') {
      justAdded.value = true
      flyHandleToShelf(flyHandle)
      setTimeout(() => (justAdded.value = false), 1400)
    }
  } catch (err) {
    showToast(friendlyError(err, '加入书架', '请稍后再试'), 'error')
  } finally {
    adding.value = false
  }
}
</script>

<template>
  <article
    class="today-pick group relative overflow-hidden rounded-panel bg-paper-card p-5 shadow-card ring-1 ring-ink/5 transition duration-200 ease-smooth sm:p-6"
    :style="{ '--glow': glowColor }"
  >
    <!-- 封面主色柔光 -->
    <div
      class="pointer-events-none absolute -left-10 top-1/2 h-48 w-48 -translate-y-1/2 rounded-full blur-3xl"
      :style="haloStyle"
      aria-hidden="true"
    />

    <div class="relative flex flex-col items-center gap-5 sm:flex-row sm:items-center sm:gap-7">
      <button
        ref="coverRef"
        type="button"
        class="shrink-0 rounded-xl"
        :aria-label="`查看《${book.title}》详情`"
        @click="open"
      >
        <BookCover
          :book="book"
          size="featured"
          :eager="true"
          class="transition-transform duration-300 ease-smooth group-hover:scale-[1.03]"
          @cover-color="pickedColor = $event"
        />
      </button>

      <div class="min-w-0 flex-1 text-center sm:text-left">
        <p class="eyebrow inline-flex items-center gap-1.5">
          <span class="h-1.5 w-1.5 rounded-full bg-amber-500" />
          {{ fromShelf ? '今日书单 · 最近在读' : '今日书单 · 今日推荐' }}
        </p>
        <h3
          class="mt-1.5 cursor-pointer text-balance font-serif text-[22px] font-bold leading-snug text-ink transition-colors duration-150 group-hover:text-brand-700 sm:text-[26px]"
          @click="open"
        >
          {{ book.title }}
        </h3>
        <p class="mt-1.5 text-caption text-ink-faint">
          {{ book.author || '未知作者' }} · {{ book.category }}
          <template v-if="book.rating > 0"> · ★ {{ formatStar(book.rating) }}</template>
        </p>
        <p class="mt-2.5 text-sub leading-relaxed text-ink-soft line-clamp-2">{{ book.summary }}</p>

        <p class="mt-3 flex items-start justify-center gap-2 text-sub leading-relaxed text-ink sm:justify-start">
          <Quote class="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
          <span class="text-balance">
            <span class="font-semibold text-brand-700">编辑荐语</span>
            <span class="text-ink-soft"> · {{ editorial }}</span>
          </span>
        </p>

        <div class="mt-4 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
          <button
            v-if="!inShelf"
            type="button"
            class="btn-primary h-9 !px-4 text-[13px]"
            :disabled="adding"
            @click="add"
          >
            <Plus class="h-4 w-4" />
            {{ adding ? '加入中…' : '加入书架' }}
          </button>
          <span
            v-else
            class="btn h-9 cursor-default border !px-4 text-[13px] transition-colors duration-200"
            :class="justAdded ? 'border-success-200 bg-success-50 text-success-700' : 'border-brand-200 bg-brand-50 text-brand-700'"
          >
            <Check class="h-4 w-4" />
            {{ justAdded ? '已加入' : '已在书架' }}
          </span>
          <button type="button" class="btn-ghost h-9 !px-4 text-[13px]" @click="open">
            查看详情与短评
          </button>
        </div>
      </div>
    </div>
  </article>
</template>

<style scoped>
.today-pick:hover {
  box-shadow: 0 2px 6px rgba(31, 41, 51, 0.06), 0 22px 48px -24px var(--glow);
}
</style>
