<script setup>
import { computed } from 'vue'
import { formatStar } from '@/utils/format'

const props = defineProps({
  value: { type: Number, default: 0 },
  // sm: 卡片 / md: 详情 / lg: 大数字旁
  size: { type: String, default: 'sm' },
  showValue: { type: Boolean, default: true },
  count: { type: Number, default: null },
  countLabel: { type: String, default: '人评' },
})

const starSize = computed(() => ({ sm: 13, md: 16, lg: 20 }[props.size] || 13))
const textSize = computed(() => ({ sm: 'text-xs', md: 'text-sm', lg: 'text-base' }[props.size] || 'text-xs'))
const percent = computed(() => `${Math.max(0, Math.min(1, Number(props.value) / 5 || 0)) * 100}%`)
</script>

<template>
  <span class="inline-flex items-center gap-1.5 align-middle" :class="textSize">
    <span class="relative inline-flex shrink-0" :aria-label="`评分 ${formatStar(value)} / 5`">
      <!-- 底：5 颗灰星 -->
      <span class="flex" :style="{ gap: `${starSize * 0.16}px` }">
        <svg
          v-for="n in 5"
          :key="`bg-${n}`"
          :width="starSize"
          :height="starSize"
          viewBox="0 0 24 24"
          fill="currentColor"
          class="text-ink/10"
        >
          <path
            d="M12 2.6l2.83 5.95 6.52.86-4.77 4.52 1.2 6.47L12 17.3l-5.78 3.1 1.2-6.47L2.65 9.41l6.52-.86L12 2.6z"
          />
        </svg>
      </span>
      <!-- 覆盖层：按分数裁剪的金星 -->
      <span
        class="pointer-events-none absolute inset-0 flex overflow-hidden"
        :style="{ width: percent, gap: `${starSize * 0.16}px` }"
      >
        <svg
          v-for="n in 5"
          :key="`fg-${n}`"
          :width="starSize"
          :height="starSize"
          viewBox="0 0 24 24"
          fill="currentColor"
          class="shrink-0 text-amber-400"
        >
          <path
            d="M12 2.6l2.83 5.95 6.52.86-4.77 4.52 1.2 6.47L12 17.3l-5.78 3.1 1.2-6.47L2.65 9.41l6.52-.86L12 2.6z"
          />
        </svg>
      </span>
    </span>
    <span v-if="showValue" class="font-semibold text-ink tabular-nums">{{ formatStar(value) }}</span>
    <span v-if="count !== null && count !== undefined" class="text-ink-faint">
      <span class="tabular-nums">{{ count }}</span>
      {{ countLabel }}
    </span>
  </span>
</template>
