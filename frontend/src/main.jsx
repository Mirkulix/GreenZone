import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'
import { API_KEY } from './config'

// Globaler fetch-Wrapper: Fügt API-Key automatisch zu allen API-Requests hinzu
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

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
