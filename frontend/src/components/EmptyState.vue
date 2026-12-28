<script setup>
import { Inbox } from 'lucide-vue-next'

defineProps({
  icon: { type: [Object, Function], default: () => Inbox },
  title: { type: String, default: '这里还没有内容' },
  desc: { type: String, default: '' },
})
</script>

<template>
  <div class="flex flex-col items-center justify-center px-6 py-14 text-center">
    <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
      <component :is="icon" class="h-6 w-6" />
    </span>
    <h3 class="mt-4 font-serif text-base font-bold text-ink">{{ title }}</h3>
    <p v-if="desc" class="mt-1.5 max-w-sm text-[13px] leading-relaxed text-ink-faint">{{ desc }}</p>
    <div class="mt-4">
      <slot />
    </div>
  </div>
</template>
