import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/mobile/',
  server: {
    port: 5173,
    host: '0.0.0.0',
    allowedHosts: ['greenzone.hopto.org'],
    hmr: {
      protocol: 'wss',
      host: 'greenzone.hopto.org',
      clientPort: 443,
      path: '/mobile/',
    }
  },
})
