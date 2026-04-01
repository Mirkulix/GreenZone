import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  base: '/dashboard/',
  server: {
    port: 5174,
    host: '0.0.0.0',
    allowedHosts: ['greenzone.hopto.org'],
    hmr: {
      protocol: 'wss',
      host: 'greenzone.hopto.org',
      clientPort: 443,
      path: '/dashboard/',
    }
  }
})
