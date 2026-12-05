import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: `npm run dev` on :5173 proxies the sockets to the Python server on :8080.
const api = process.env.API || 'http://localhost:8080'
export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 }, // audio worklets must load as real files, not data: URIs
  server: {
    proxy: {
      '/ws': { target: api, ws: true },
      '/nurse/ws': { target: api, ws: true },
    },
  },
})
