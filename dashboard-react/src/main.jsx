import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

// API-Key für alle Backend-Requests
const API_KEY = '_e5UbYEqjSrcVhJsisG61weptwVD8eBMLx-vPf42OVY'

const _originalFetch = window.fetch
window.fetch = function(url, options = {}) {
  const urlStr = typeof url === 'string' ? url : url.url || ''
  if (urlStr.includes(':8510')) {
    const headers = options.headers instanceof Headers
      ? options.headers
      : new Headers(options.headers || {})
    if (!headers.has('X-API-Key')) {
      headers.set('X-API-Key', API_KEY)
    }
    return _originalFetch(url, { ...options, headers })
  }
  return _originalFetch(url, options)
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
