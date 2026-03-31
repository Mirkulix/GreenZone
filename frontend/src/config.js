export const API_BASE = `${window.location.origin}/api`
export const SERVER_BASE = `${window.location.origin}`

// Helper: Headers mit API-Key
export function apiHeaders(extra = {}) {
  return {
    ...extra,
  }
}

// Helper: fetch mit API-Key (Key wird global in main.jsx gesetzt)
export async function apiFetch(url, options = {}) {
  const headers = { ...apiHeaders(), ...options.headers }
  const res = await fetch(url, { ...options, headers })
  return res
}
