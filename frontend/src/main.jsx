import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'

// API-Key wird beim Build eingebettet
const API_KEY = import.meta.env.VITE_API_KEY || ''

const _originalFetch = window.fetch
window.fetch = function(url, options = {}) {
  const urlStr = typeof url === 'string' ? url : url.url || ''
  if (urlStr.includes('/api/') || urlStr.includes('/uploads/')) {
    const headers = options.headers instanceof Headers
      ? options.headers
      : new Headers(options.headers || {})
    if (API_KEY && !headers.has('X-API-Key')) {
      headers.set('X-API-Key', API_KEY)
    }
    return _originalFetch(url, { ...options, headers })
  }
  return _originalFetch(url, options)
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)

// Service Worker registrieren (PWA)
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/mobile/sw.js', { scope: '/mobile/' })
      .catch(() => {})
  })
}
