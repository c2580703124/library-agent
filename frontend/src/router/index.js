import { store, initStore, clearReader } from '@/store/app'
import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  ...[['login', '登录'], ['register', '注册'], ['forgot-password', '找回密码']].map(([name, title]) => ({
    path: '/' + name, name, meta: { title, auth: true },
    component: () => import('@/views/AuthView.vue'),
  })),
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: '首页发现' },
  },
  {
    path: '/rankings',
    name: 'rankings',
    component: () => import('@/views/RankingsView.vue'),
    meta: { title: '榜单' },
  },
  {
    path: '/search',
    name: 'search',
    component: () => import('@/views/SearchView.vue'),
    meta: { title: '智能搜索' },
  },
  {
    path: '/shelf',
    name: 'shelf',
    component: () => import('@/views/ShelfView.vue'),
    meta: { title: '我的书架' },
  },
  {
    path: '/chat',
    name: 'chat',
    component: () => import('@/views/ChatView.vue'),
    meta: { title: 'AI 导读' },
  },
  {
    path: '/algorithm',
    name: 'algorithm',
    component: () => import('@/views/AlgorithmView.vue'),
    meta: { title: '推荐是怎样产生的', immersive: true },
  },
  {
    // 答辩演示专用：PySpark / ALS 数据与算法视图，不在普通读者主导航中
    path: '/analytics',
    name: 'analytics',
    component: () => import('@/views/AnalyticsView.vue'),
    meta: { title: '数据与算法' },
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  if (!store.ready) await initStore()
  if (store.currentUserId) return to.meta.auth ? '/' : true
  if (!to.meta.auth) {
    return { name: 'login', query: to.name && to.name !== 'home' ? { next: to.name } : {}, replace: true }
  }
})

window.addEventListener('shiye:session-invalid', () => {
  clearReader()
  router.replace({ name: 'login' })
})

router.afterEach((to) => {
  document.title = to.meta?.title ? `${to.meta.title} · 拾页智能图书馆` : '拾页 · 智能图书馆'
})

export default router
