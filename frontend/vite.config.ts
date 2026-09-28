import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const proxy = {
  '/api': { target: 'http://127.0.0.1:8000' },
  '/admin': { target: 'http://127.0.0.1:8000' },
  '/static': { target: 'http://127.0.0.1:8000' },
}

export default defineConfig({ plugins: [vue()], server: { proxy }, preview: { proxy } })
