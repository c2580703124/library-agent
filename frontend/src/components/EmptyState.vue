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
    <span class="relative flex h-16 w-16 items-center justify-center rounded-full bg-brand-50 text-brand-600">
      <span class="pointer-events-none absolute -inset-1.5 rounded-full border border-dashed border-brand-200" />
      <component :is="icon" class="h-6 w-6" />
    </span>
    <h3 class="mt-5 font-serif text-[17px] font-bold text-ink">{{ title }}</h3>
    <p v-if="desc" class="mt-1.5 max-w-sm text-sub leading-relaxed text-ink-faint">{{ desc }}</p>
    <div class="mt-5">
      <slot />
    </div>
  </div>
</template>
