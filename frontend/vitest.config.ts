import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

const projectRoot = fileURLToPath(new URL('..', import.meta.url))

export default defineConfig({
  root: projectRoot,
  cacheDir: fileURLToPath(new URL('./node_modules/.vite', import.meta.url)),
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      vue: fileURLToPath(new URL('./node_modules/vue', import.meta.url)),
      '@vue/test-utils': fileURLToPath(new URL('./node_modules/@vue/test-utils', import.meta.url)),
    },
  },
  server: {
    fs: {
      allow: [projectRoot],
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    include: ['tests/frontend/**/*.spec.ts'],
    clearMocks: true,
    restoreMocks: true,
  },
})