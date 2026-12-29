import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // 所有接口统一走相对路径 /api 与 /covers，由 Vite 代理到 FastAPI（不硬编码后端地址）
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
      '/covers': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
})
