export const API_BASE = `${window.location.origin}/api`
export const SERVER_BASE = `${window.location.origin}`

// Helper: Headers mit API-Key und Mobile-Token
export function apiHeaders(extra = {}) {
  const headers = { ...extra }
  const mobileToken = localStorage.getItem('mobile_token')
  if (mobileToken) {
    headers['X-Mobile-Token'] = mobileToken
  }
  return headers
}

// Helper: fetch mit API-Key und Mobile-Token
export async function apiFetch(url, options = {}) {
  const headers = { ...apiHeaders(), ...options.headers }
  const res = await fetch(url, { ...options, headers })
  return res
}
