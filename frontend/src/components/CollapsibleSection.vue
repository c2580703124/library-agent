<script setup>
import { ref } from 'vue'
import { ChevronDown } from 'lucide-vue-next'

const props = defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  badge: { type: String, default: '' },
  icon: { type: [Object, Function], default: null },
  defaultOpen: { type: Boolean, default: true },
})

const open = ref(props.defaultOpen)
</script>

<template>
  <section class="rounded-card bg-paper-card shadow-card ring-1 ring-ink/5">
    <button
      type="button"
      class="flex w-full items-center gap-3 px-4 py-3.5 text-left sm:px-5"
      :aria-expanded="open"
      @click="open = !open"
    >
      <span
        v-if="icon"
        class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700"
      >
        <component :is="icon" class="h-4 w-4" />
      </span>
      <span class="min-w-0 flex-1">
        <span class="flex flex-wrap items-center gap-2">
          <span class="font-serif text-[15.5px] font-bold text-ink">{{ title }}</span>
          <span v-if="badge" class="rounded-full bg-paper-soft px-2 py-0.5 text-micro font-medium text-ink-soft ring-1 ring-ink/5">
            {{ badge }}
          </span>
        </span>
        <span v-if="subtitle" class="mt-0.5 block text-caption leading-snug text-ink-faint">{{ subtitle }}</span>
      </span>
      <ChevronDown
        class="h-4 w-4 shrink-0 text-ink-faint transition-transform duration-200 ease-smooth"
        :class="{ 'rotate-180': open }"
      />
    </button>

    <div
      class="grid transition-[grid-template-rows] duration-300 ease-smooth"
      :class="open ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]'"
      :inert="!open ? '' : undefined"
    >
      <div class="overflow-hidden">
        <div class="border-t border-ink/5 px-4 pb-5 pt-4 sm:px-5">
          <slot />
        </div>
      </div>
    </div>
  </section>
</template>
