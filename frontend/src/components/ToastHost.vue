<script setup>
import { CheckCircle2, AlertCircle, Info } from 'lucide-vue-next'
import { store, hideToast } from '@/store/app'

const iconMap = { success: CheckCircle2, error: AlertCircle, info: Info }
const toneMap = {
  success: 'toast-success border-brand-200 bg-brand-800 text-white',
  error: 'toast-error border-danger-500/30 bg-danger-600 text-white',
  info: 'toast-info border-ink/10 bg-ink text-white',
}
</script>

<template>
  <div class="pointer-events-none fixed inset-x-0 bottom-6 z-[70] flex justify-center px-4">
    <transition
      enter-active-class="transition duration-200 ease-out"
      enter-from-class="translate-y-3 opacity-0"
      enter-to-class="translate-y-0 opacity-100"
      leave-active-class="transition duration-150 ease-in"
      leave-from-class="opacity-100"
      leave-to-class="translate-y-2 opacity-0"
    >
      <button
        v-if="store.toast.visible"
        type="button"
        class="pointer-events-auto flex max-w-[92vw] items-center gap-2 rounded-full border px-4 py-2.5 text-[13px] font-medium shadow-lift"
        :class="toneMap[store.toast.type] || toneMap.info"
        @click="hideToast"
      >
        <component :is="iconMap[store.toast.type] || Info" class="h-4 w-4 shrink-0" />
        <span class="truncate">{{ store.toast.message }}</span>
      </button>
    </transition>
  </div>
</template>
