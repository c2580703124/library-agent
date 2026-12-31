<script setup>
import { onMounted } from 'vue'
import { Loader2, AlertCircle, RefreshCw } from 'lucide-vue-next'
import AppSidebar from '@/components/AppSidebar.vue'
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
  <RouterView v-if="$route.meta.immersive" />
  <div v-else class="flex min-h-screen flex-col lg:flex-row">
    <a class="skip-link" href="#main-content">跳到主要内容</a>

    <AppSidebar />

    <div class="flex min-h-screen min-w-0 flex-1 flex-col">
      <main id="main-content" tabindex="-1" class="flex-1 outline-none">
        <!-- 初始加载中 -->
        <div v-if="!store.ready && !store.error" class="flex flex-col items-center justify-center gap-3 py-32 text-ink-faint">
          <Loader2 class="h-7 w-7 animate-spin text-brand-600" />
          <p class="text-sm">正在打开馆藏大门…</p>
        </div>

        <!-- 初始化失败 -->
        <div v-else-if="store.error" class="px-4 py-24">
          <div class="card mx-auto max-w-md p-8 text-center">
            <span class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-danger-50 text-danger-500">
              <AlertCircle class="h-6 w-6" />
            </span>
            <h1 class="mt-4 font-serif text-lg font-bold text-ink">暂时无法连接书架服务</h1>
            <p class="mt-2 text-sub leading-relaxed text-ink-soft">请稍候再试，或刷新页面重新加载。</p>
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
    </div>

    <BookDetailModal />
    <ToastHost />
  </div>
</template>
