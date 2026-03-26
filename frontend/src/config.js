export const API_BASE = `http://${window.location.hostname}:8510/api`
export const SERVER_BASE = `http://${window.location.hostname}:8510`
export const API_KEY = '_e5UbYEqjSrcVhJsisG61weptwVD8eBMLx-vPf42OVY'

// Helper: Headers mit API-Key
export function apiHeaders(extra = {}) {
  return {
    'X-API-Key': API_KEY,
    ...extra,
  }
}

// Helper: fetch mit API-Key
export async function apiFetch(url, options = {}) {
  const headers = { ...apiHeaders(), ...options.headers }
  const res = await fetch(url, { ...options, headers })
  return res
}
