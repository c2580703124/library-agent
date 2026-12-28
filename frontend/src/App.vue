<script setup>
import { onMounted } from 'vue'
import { Loader2, AlertCircle, RefreshCw } from 'lucide-vue-next'
import AppHeader from '@/components/AppHeader.vue'
import AppFooter from '@/components/AppFooter.vue'
import BookDetailModal from '@/components/BookDetailModal.vue'
import ToastHost from '@/components/ToastHost.vue'
import { store, initStore } from '@/store/app'

onMounted(() => {
  initStore()
})

function retry() {
  store.error = ''
  store.ready = false
  store.loading = false
  initStore()
}
</script>

<template>
  <div class="flex min-h-screen flex-col">
    <AppHeader />

    <main class="flex-1">
      <!-- 初始加载中 -->
      <div v-if="!store.ready && !store.error" class="page-shell flex flex-col items-center justify-center gap-3 py-32 text-ink-faint">
        <Loader2 class="h-7 w-7 animate-spin text-brand-600" />
        <p class="text-sm">正在打开馆藏大门…</p>
      </div>

      <!-- 初始化失败（例如关闭 Mock 但后端未启动） -->
      <div v-else-if="store.error" class="page-shell py-24">
        <div class="card mx-auto max-w-md p-8 text-center">
          <span class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-danger-50 text-danger-500">
            <AlertCircle class="h-6 w-6" />
          </span>
          <h1 class="mt-4 font-serif text-lg font-bold text-ink">无法连接数据服务</h1>
          <p class="mt-2 text-[13px] leading-relaxed text-ink-soft">{{ store.error }}</p>
          <p class="mt-3 rounded-xl bg-paper px-3 py-2 text-left text-[12px] leading-relaxed text-ink-faint">
            若后端尚未启动，可在 <code class="rounded bg-ink/5 px-1">frontend/.env</code> 中设置
            <code class="rounded bg-ink/5 px-1">VITE_USE_MOCK=true</code> 使用 Mock 数据预览。
          </p>
          <button type="button" class="btn-primary mt-5" @click="retry">
            <RefreshCw class="h-4 w-4" /> 重新加载
          </button>
        </div>
      </div>

      <!-- 正常页面 -->
      <RouterView v-else v-slot="{ Component }">
        <Transition name="fade-slide" mode="out-in">
          <component :is="Component" :key="$route.path" />
        </Transition>
      </RouterView>
    </main>

    <AppFooter />
    <BookDetailModal />
    <ToastHost />
  </div>
</template>
