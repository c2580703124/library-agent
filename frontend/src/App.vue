<script setup>
import AppSidebar from '@/components/AppSidebar.vue'
import AppFooter from '@/components/AppFooter.vue'
import BookDetailModal from '@/components/BookDetailModal.vue'
import ToastHost from '@/components/ToastHost.vue'
import { store } from '@/store/app'
</script>

<template>
  <RouterView v-if="$route.meta.auth" />
  <div v-else-if="!store.ready || !store.currentUserId" class="grid min-h-screen place-items-center text-ink-soft" role="status">正在打开拾页…</div>
  <RouterView v-else-if="$route.meta.immersive" />
  <div v-else class="flex min-h-screen flex-col lg:flex-row">
    <a class="skip-link" href="#main-content">跳到主要内容</a>

    <AppSidebar />

    <div class="flex min-h-screen min-w-0 flex-1 flex-col">
      <main id="main-content" tabindex="-1" class="flex-1 outline-none">
        <RouterView v-slot="{ Component }">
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
