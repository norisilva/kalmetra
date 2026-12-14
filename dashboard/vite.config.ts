/// <reference types="vitest/config" />
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  build: {
    // Shipped inside the Python package, so users never need Node.
    outDir: path.resolve(import.meta.dirname, '../kalmetra/adapters/inbound/http_api/dashboard'),
    emptyOutDir: true,
  },
  server: {
    proxy: { '/v1': 'http://127.0.0.1:8720' },
    fs: { allow: ['.', '../kalmetra/locales', '../kalmetra/games'] }, // the language files live in the Python package
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.tsx'],
    restoreMocks: true,
    unstubGlobals: true,
    pool: 'vmThreads',
    maxWorkers: 2, // gentle on the computer the game runs on
  },
})
