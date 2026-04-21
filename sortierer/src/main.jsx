import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'

const API_KEY = import.meta.env.VITE_API_KEY || ''
const _orig = window.fetch
window.fetch = function(url, opts = {}) {
  const u = typeof url === 'string' ? url : url.url || ''
  if (u.includes('/api/')) {
    const h = opts.headers instanceof Headers ? opts.headers : new Headers(opts.headers || {})
    if (API_KEY && !h.has('X-API-Key')) h.set('X-API-Key', API_KEY)
    return _orig(url, { ...opts, headers: h })
  }
  return _orig(url, opts)
}

createRoot(document.getElementById('root')).render(
  <StrictMode><App /></StrictMode>
)
