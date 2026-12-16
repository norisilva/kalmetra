/// <reference types="vitest/config" />
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, 'src'),
      'kalmetra-sdk': path.resolve(import.meta.dirname, '../sdk/typescript/src/index.ts'), // the kit, from source
    },
  },
  build: {
    // Into the dashboard program's own package, which ships it, so users never need Node. Not kept in the repository.
    outDir: path.resolve(import.meta.dirname, 'server/kalmetra_dashboard/site'),
    emptyOutDir: true,
  },
  server: {
    proxy: { '/v1': 'http://127.0.0.1:8720' },
    fs: { allow: ['.', '../sdk/typescript/src'] }, // the kit lives outside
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
