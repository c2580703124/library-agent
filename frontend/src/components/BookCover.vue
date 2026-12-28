<script setup>
import { computed, ref, watch } from 'vue'
import { categoryTheme } from '@/utils/category'
import { formatStar } from '@/utils/format'

const props = defineProps({
  book: { type: Object, required: true },
  // xs: 相似书/评论区缩略 | sm: 卡片 | md: 列表 | lg: 详情弹层 | xl: 详情页主封面
  size: { type: String, default: 'sm' },
})

const failed = ref(false)

watch(
  () => props.book?.cover_url,
  () => {
    failed.value = false
  },
)

const theme = computed(() => categoryTheme(props.book?.category))
const coverUrl = computed(() => props.book?.cover_url || '')

const sizeClass = computed(() => {
  switch (props.size) {
    case 'xs':
      return 'w-11 rounded-r-[4px] rounded-l-[2px]'
    case 'sm':
      return 'w-20 rounded-r-md rounded-l-sm'
    case 'md':
      return 'w-24 rounded-r-lg rounded-l-[3px]'
    case 'lg':
      return 'w-36 sm:w-40 rounded-r-xl rounded-l-[5px]'
    case 'xl':
      return 'w-44 sm:w-52 rounded-r-2xl rounded-l-md'
    default:
      return 'w-20 rounded-r-md rounded-l-sm'
  }
})

const titleClass = computed(
  () =>
    ({
      xs: 'text-[8px] leading-[1.15]',
      sm: 'text-[11px] leading-[1.2]',
      md: 'text-[13px] leading-[1.2]',
      lg: 'text-lg leading-[1.25]',
      xl: 'text-xl leading-[1.3]',
    })[props.size] || 'text-[11px]',
)

const authorClass = computed(
  () =>
    ({
      xs: 'hidden',
      sm: 'text-[8px]',
      md: 'text-[10px]',
      lg: 'text-xs',
      xl: 'text-sm',
    })[props.size] || 'text-[8px]',
)

const ratingClass = computed(
  () =>
    ({
      xs: 'hidden',
      sm: 'text-[9px]',
      md: 'text-[11px]',
      lg: 'text-sm',
      xl: 'text-base',
    })[props.size] || 'text-[9px]',
)

const brandClass = computed(() => (props.size === 'xs' ? 'hidden' : 'text-[8px] sm:text-[9px]'))

const showFallback = computed(() => failed.value || !coverUrl.value)
</script>

<template>
  <div
    class="relative aspect-[2/3] shrink-0 select-none overflow-hidden shadow-[0_10px_24px_-10px_rgba(31,41,51,0.45),0_2px_4px_rgba(31,41,51,0.18)] ring-1 ring-black/5"
    :class="sizeClass"
  >
    <!-- 1. 优先真实封面 -->
    <img
      v-if="!showFallback"
      :src="coverUrl"
      :alt="book.title"
      loading="lazy"
      class="h-full w-full object-cover"
      @error="failed = true"
    />
    <!-- 封面书脊的立体阴影（真实封面与兜底封面都叠一层） -->
    <div
      v-if="!showFallback"
      class="pointer-events-none absolute inset-y-0 left-0 w-[9%] bg-gradient-to-r from-black/35 via-black/10 to-transparent"
    />

    <!-- 2. 精装书封兜底（断网 / 缺图 / 图片 404 时） -->
    <div
      v-if="showFallback"
      class="absolute inset-0 flex flex-col"
      :style="{
        background: `linear-gradient(150deg, ${theme.from} 0%, ${theme.to} 92%)`,
        color: theme.ink,
      }"
    >
      <!-- 书脊折痕 -->
      <div class="absolute inset-y-0 left-[7%] w-[1.5px] bg-white/25" />
      <div class="absolute inset-y-0 left-0 w-[7%] bg-black/25" />
      <!-- 点缀圆环 -->
      <div
        class="pointer-events-none absolute -right-[25%] -top-[16%] aspect-square w-3/4 rounded-full opacity-20"
        :style="{ background: `radial-gradient(circle at 35% 35%, ${theme.accent}, transparent 68%)` }"
      />
      <div
        class="pointer-events-none absolute -bottom-[20%] -left-[16%] aspect-square w-2/3 rounded-full opacity-10"
        :style="{ background: theme.accent }"
      />
      <!-- 底部暗角，压住文字 -->
      <div class="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-black/35 to-transparent" />

      <div class="relative flex h-full flex-col pl-[17%] pr-[9%] pt-[11%] pb-[8%]">
        <span class="font-serif font-bold tracking-tight line-clamp-3" :class="titleClass" :style="{ textShadow: '0 1px 2px rgba(0,0,0,0.25)' }">
          {{ book.title }}
        </span>
        <div class="mt-auto">
          <div class="mb-[7%] h-px w-1/2 opacity-40" :style="{ background: theme.accent }" />
          <p class="truncate opacity-85" :class="authorClass">{{ book.author || '未知作者' }}</p>
          <div class="mt-[5%] flex items-center justify-between">
            <span class="font-semibold tabular-nums opacity-95" :class="ratingClass">
              ★ {{ formatStar(book.rating) }}
            </span>
            <span class="font-serif uppercase tracking-[0.2em] opacity-55" :class="brandClass">拾页</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
