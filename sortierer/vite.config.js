import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  base: '/sortierer/',
  server: {
    port: 5175,
    host: '0.0.0.0',
    allowedHosts: ['greenzone.hopto.org']
  },
  preview: {
    port: 5175,
    host: '0.0.0.0',
    allowedHosts: ['greenzone.hopto.org']
  }
})
