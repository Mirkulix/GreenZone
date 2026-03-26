const BASE = `http://${window.location.hostname}:8510/api`

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, options)
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Fehler ${res.status}`)
  }
  return res.json()
}

export const api = {
  // Kunden & Liegenschaften
  getCustomers: () => request('/customers'),
  getProperties: (kundeId) => request(`/properties/${kundeId}`),
  getTasks: (propId) => request(`/tasks/${propId}`),
  getContacts: (kundeId, propId) =>
    request(`/contacts/${kundeId}${propId ? `?liegenschaft_id=${propId}` : ''}`),
  getPhotos: (propId) => request(`/photos/${propId}`),
  getMapProperties: () => request('/map_properties'),
  getHistory: (propId) => request(`/history/${propId}`),
  getHistoryAll: () => request('/history_all'),
  getStats: () => request('/stats'),

  // Mail
  getMailConfig: () => request('/mail/config'),
  saveMailConfig: (cfg) => request('/mail/config', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg)
  }),
  testMail: () => request('/mail/test', { method: 'POST' }),
  getProviders: () => request('/mail/providers'),
  selectProvider: (key) => request(`/mail/provider/${key}`, { method: 'POST' }),
  getVorlagen: () => request('/mail/vorlagen'),
  createVorlage: (v) => request('/mail/vorlagen', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(v)
  }),
  updateVorlage: (id, v) => request(`/mail/vorlagen/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(v)
  }),
  deleteVorlage: (id) => request(`/mail/vorlagen/${id}`, { method: 'DELETE' }),
  getHistorie: () => request('/mail/historie?limit=200'),
  sendTestMail: (data) => request('/send_mail', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),

  // Mitarbeiter
  getMitarbeiter: () => request('/mitarbeiter/all'),
  createMitarbeiter: (m) => request('/mitarbeiter', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(m)
  }),
  updateMitarbeiter: (id, m) => request(`/mitarbeiter/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(m)
  }),
  deleteMitarbeiter: (id) => request(`/mitarbeiter/${id}`, { method: 'DELETE' }),

  // OAuth
  getOAuthStatus: () => request('/mail/oauth/status'),
  refreshOAuth: () => request('/mail/oauth/refresh', { method: 'POST' }),
  disconnectOAuth: () => request('/mail/oauth/disconnect', { method: 'POST' }),

  // Backup
  createBackup: (includePhotos, note) =>
    request(`/backup/create?include_photos=${includePhotos}&note=${encodeURIComponent(note)}`, { method: 'POST' }),
  listBackups: () => request('/backup/list'),
  verifyBackup: (fn) => request(`/backup/verify/${fn}`),
  deleteBackup: (fn) => request(`/backup/${fn}`, { method: 'DELETE' }),
  getDbStats: () => request('/backup/db-stats'),

  // Healthcheck
  healthcheck: () => request('/healthcheck'),

  // Direct DB queries (via backend)
  getRawTable: (table) => request(`/raw_table/${table}`),
  updateRow: (table, id, data) => request(`/raw_table/${table}/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  deleteRow: (table, id) => request(`/raw_table/${table}/${id}`, { method: 'DELETE' }),
}
