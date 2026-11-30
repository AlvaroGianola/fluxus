import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

// En Docker la API es http://api:8000; fuera de Docker, localhost.
const apiTarget = process.env.VITE_API_PROXY ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    // Archivos montados desde Windows: WSL2 no propaga los eventos (riesgo R5).
    watch: { usePolling: process.env.VITE_POLLING === 'true', interval: 300 },
    proxy: { '/api': { target: apiTarget, changeOrigin: true } },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/setupTests.ts'],
  },
})
