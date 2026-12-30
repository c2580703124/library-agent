<script setup>
import { Inbox } from 'lucide-vue-next'
import BrandMark from './BrandMark.vue'

defineProps({
  icon: { type: [Object, Function], default: () => Inbox },
  title: { type: String, default: '这里还没有内容' },
  desc: { type: String, default: '' },
})
</script>

<template>
  <div class="flex flex-col items-center justify-center px-6 py-14 text-center">
    <!-- 拾页品牌插画：翻页书本 + 场景图标角标 -->
    <div class="relative flex h-20 w-24 items-center justify-center" aria-hidden="true">
      <span class="absolute inset-x-3 bottom-1.5 h-3 rounded-full bg-brand-200/60 blur-[6px]" />
      <span class="relative flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-50 text-brand-600 shadow-card ring-1 ring-brand-100">
        <BrandMark class="h-9 w-9" />
      </span>
      <span class="absolute right-1 top-0 flex h-7 w-7 items-center justify-center rounded-full bg-paper-card text-ink-faint shadow-card ring-1 ring-ink/5">
        <component :is="icon" class="h-3.5 w-3.5" />
      </span>
    </div>
    <h3 class="mt-5 font-serif text-[17px] font-bold text-ink">{{ title }}</h3>
    <p v-if="desc" class="mt-1.5 max-w-sm text-sub leading-relaxed text-ink-faint">{{ desc }}</p>
    <div class="mt-5">
      <slot />
    </div>
  </div>
</template>
