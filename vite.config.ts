import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
export default defineConfig({ base: './', plugins: [react()], build: { target: 'es2022', chunkSizeWarningLimit: 800, assetsInlineLimit: 0, rollupOptions: { input: { main: 'index.html', admin: 'admin.html' } } }, worker: { format: 'es' },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } }, test: { include: ['tests/unit/**/*.test.ts'], environment: 'node' } });
