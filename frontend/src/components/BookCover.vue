<script setup>
import { computed, ref, watch } from 'vue'
import { categoryTheme } from '@/utils/category'
import { formatStar } from '@/utils/format'
import { extractCoverColor } from '@/utils/coverColor'

const props = defineProps({
  book: { type: Object, required: true },
  // xxs: 榜单行 48 | xs: 相似书 56 | sm: 书卡 88 | shelf: 书架层板 84~96 | md: 96 | rank: 领奖台 108~120 | lg: 详情 120~136 | featured: 今日书单 124~150 | xl: 大封面
  size: { type: String, default: 'sm' },
  // 首屏前几张封面用 eager + high，减少感知延迟（真实封面接入后生效）
  eager: { type: Boolean, default: false },
})

const emit = defineEmits(['cover-color'])

const failed = ref(false)
const loaded = ref(false)

async function onImgLoad() {
  loaded.value = true
  // 真实封面加载成功 → 提取主色交给卡片光晕 / 详情色晕；失败自动回落到类目色
  const color = await extractCoverColor(coverUrl.value)
  if (color) emit('cover-color', color)
}

watch(
  () => props.book?.cover_url,
  () => {
    failed.value = false
    loaded.value = false
  },
)

const theme = computed(() => categoryTheme(props.book?.category))
const coverUrl = computed(() => props.book?.cover_url || '')

const sizeClass = computed(() => {
  switch (props.size) {
    case 'xxs':
      return 'w-12 rounded-r-[4px] rounded-l-[2px]'
    case 'xs':
      return 'w-14 rounded-r-[5px] rounded-l-[2px]'
    case 'sm':
      return 'w-[88px] rounded-r-md rounded-l-[3px]'
    case 'shelf':
      return 'w-[84px] rounded-r-md rounded-l-[3px] sm:w-[96px]'
    case 'md':
      return 'w-24 rounded-r-lg rounded-l-[3px]'
    case 'rank':
      return 'w-[108px] rounded-r-lg rounded-l-[3px] sm:w-[120px]'
    case 'lg':
      return 'w-[120px] rounded-r-xl rounded-l-[4px] sm:w-[136px]'
    case 'featured':
      return 'w-[124px] rounded-r-xl rounded-l-[4px] sm:w-[150px]'
    case 'xl':
      return 'w-44 rounded-r-2xl rounded-l-md sm:w-52'
    default:
      return 'w-[88px] rounded-r-md rounded-l-[3px]'
  }
})

const titleClass = computed(
  () =>
    ({
      xxs: 'text-[8px] leading-[1.15]',
      xs: 'text-[10px] leading-[1.15]',
      sm: 'text-[11.5px] leading-[1.2]',
      shelf: 'text-[13px] leading-[1.2]',
      md: 'text-[14px] leading-[1.2]',
      rank: 'text-[15px] leading-[1.22]',
      lg: 'text-[17px] leading-[1.25]',
      featured: 'text-[19px] leading-[1.25]',
      xl: 'text-xl leading-[1.3]',
    })[props.size] || 'text-[11.5px]',
)

const authorClass = computed(
  () =>
    ({
      xxs: 'hidden',
      xs: 'hidden',
      sm: 'text-[8px]',
      shelf: 'text-[9.5px]',
      md: 'text-[10px]',
      rank: 'text-[11px]',
      lg: 'text-xs',
      featured: 'text-[13px]',
      xl: 'text-sm',
    })[props.size] || 'text-[8px]',
)

const ratingClass = computed(
  () =>
    ({
      xxs: 'hidden',
      xs: 'text-[8px]',
      sm: 'text-[9.5px]',
      shelf: 'text-[10.5px]',
      md: 'text-[11px]',
      rank: 'text-[13px]',
      lg: 'text-sm',
      featured: 'text-base',
      xl: 'text-base',
    })[props.size] || 'text-[9.5px]',
)

const brandClass = computed(() => (['md', 'rank', 'lg', 'featured', 'xl'].includes(props.size) ? 'text-[9px]' : 'hidden'))

const showFallback = computed(() => failed.value || !coverUrl.value)
</script>

<template>
  <div
    class="relative aspect-[2/3] shrink-0 select-none overflow-hidden shadow-[0_10px_24px_-12px_rgba(31,41,51,0.42),0_2px_4px_rgba(31,41,51,0.16)] ring-1 ring-black/5"
    :class="sizeClass"
    :style="!showFallback ? { backgroundColor: theme.from } : undefined"
  >
    <!-- 1. 真实封面：类目色占位 → 加载完淡入，失败则走精装兜底 -->
    <template v-if="!showFallback">
      <img
        :src="coverUrl"
        :alt="`《${book.title}》封面`"
        :loading="eager ? 'eager' : 'lazy'"
        :fetchpriority="eager ? 'high' : undefined"
        decoding="async"
        class="h-full w-full object-cover transition-opacity duration-300 ease-smooth"
        :class="loaded ? 'opacity-100' : 'opacity-0'"
        @load="onImgLoad"
        @error="failed = true"
      />
      <!-- 书脊立体阴影（真实封面也叠一层，保持“精装书”观感统一） -->
      <div class="pointer-events-none absolute inset-y-0 left-0 w-[9%] bg-gradient-to-r from-black/30 via-black/8 to-transparent" />
    </template>

    <!-- 2. 精装书封兜底（断网 / 缺图 / 图片 404 时） -->
    <div
      v-else
      class="absolute inset-0 flex flex-col"
      :style="{
        background: `linear-gradient(150deg, ${theme.from} 0%, ${theme.to} 94%)`,
        color: theme.ink,
      }"
    >
      <!-- 纸面细颗粒 -->
      <div class="cover-grain pointer-events-none absolute inset-0 opacity-[0.22]" />

      <!-- 书脊：深色条 + 高光 + 折痕过渡 -->
      <div class="pointer-events-none absolute inset-y-0 left-0 w-[7%] bg-black/25" />
      <div class="pointer-events-none absolute inset-y-0 left-[7%] w-px bg-white/30" />
      <div class="pointer-events-none absolute inset-y-0 left-[7%] w-[6%] bg-gradient-to-r from-white/10 to-transparent" />

      <!-- 压印细框 -->
      <div
        class="pointer-events-none absolute bottom-[5%] left-[12%] right-[5.5%] top-[5%] rounded-[2px] border opacity-30"
        :style="{ borderColor: theme.accent }"
      />

      <!-- 右上角柔光 -->
      <div
        class="pointer-events-none absolute -right-[22%] -top-[14%] aspect-square w-2/3 rounded-full opacity-[0.16]"
        :style="{ background: `radial-gradient(circle at 35% 35%, ${theme.accent}, transparent 68%)` }"
      />

      <!-- 底部暗角（已减淡，避免多本并排发黑） -->
      <div class="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/25 to-transparent" />

      <div class="relative flex h-full flex-col pb-[8%] pl-[17%] pr-[9%] pt-[11%]">
        <span
          class="font-serif font-bold leading-[1.22] tracking-tight line-clamp-3"
          :class="titleClass"
          :style="{ textShadow: '0 1px 2px rgba(0, 0, 0, 0.22)' }"
        >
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
