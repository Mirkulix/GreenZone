import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { ThemeProvider } from './theme.jsx'

// API-Key wird beim Build eingebettet (nicht mehr vom Server geladen)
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

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </StrictMode>,
)
