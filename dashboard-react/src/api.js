const BASE = `${window.location.origin}/api`

async function request(path, options = {}) {
  const token = sessionStorage.getItem('dashboard_token')
  const headers = { ...options.headers }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  const res = await fetch(`${BASE}${path}`, { ...options, headers })
  if (res.status === 401 && path !== '/auth/login') {
    sessionStorage.removeItem('dashboard_token')
    window.location.reload()
    return
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Fehler ${res.status}`)
  }
  return res.json()
}

export const api = {
  // Auth
  login: (username, password, totp_code = '') => request('/auth/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password, totp_code })
  }),
  verifyToken: () => request('/auth/verify'),
  get2FAStatus: () => request('/auth/2fa/status'),
  setup2FA: () => request('/auth/2fa/setup', { method: 'POST' }),
  verifySetup2FA: (secret, code) => request('/auth/2fa/verify-setup', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ secret, code })
  }),
  disable2FA: (code) => request('/auth/2fa/disable', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code })
  }),
  listUsers: () => request('/auth/users'),
  createUser: (username, password, display_name) => request('/auth/users', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password, display_name })
  }),
  updateUser: (id, data) => request(`/auth/users/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  deleteUser: (id) => request(`/auth/users/${id}`, { method: 'DELETE' }),
  resetUser2FA: (id) => request(`/auth/users/${id}/reset-2fa`, { method: 'POST' }),

  // QR-Codes
  generateQR: (mitarbeiterId, tokenType = 'mobile') => request('/qr/generate', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mitarbeiter_id: mitarbeiterId, token_type: tokenType })
  }),
  tokenLogin: (token) => request('/auth/token-login?token=' + encodeURIComponent(token)),
  listQRTokens: () => request('/qr/list'),
  updateQRToken: (tokenId, mitarbeiterName) => request(`/qr/${tokenId}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mitarbeiter_name: mitarbeiterName })
  }),
  revokeQRToken: (tokenId) => request(`/qr/${tokenId}`, { method: 'DELETE' }),

  // Kunden & Liegenschaften
  getCustomers: () => request('/customers'),
  getProperties: (kundeId) => request(`/properties/${kundeId}`),
  getTasks: (propId) => request(`/tasks/${propId}`),
  getContacts: (kundeId, propId) =>
    request(`/contacts/${kundeId}${propId ? `?liegenschaft_id=${propId}` : ''}`),
  getContactsFull: (kundeId, liegId) =>
    request(`/contacts_full/${kundeId}${liegId ? '?liegenschaft_id=' + liegId : ''}`),
  createContact: (data) => request('/contacts', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  updateContact: (id, data) => request(`/contacts/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  deleteContact: (id) => request(`/contacts/${id}`, { method: 'DELETE' }),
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
  getOAuthConfig: () => request('/mail/oauth/config'),
  saveOAuthConfig: (cfg) => request('/mail/oauth/config', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg)
  }),
  getOAuthStatus: () => request('/mail/oauth/status'),
  startOAuth: () => request('/mail/oauth/microsoft/start', { method: 'POST' }),
  pollOAuth: (flowId) => request(`/mail/oauth/microsoft/poll/${flowId}`, { method: 'POST' }),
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

  // Audit
  getAuditLog: (limit = 100) => request(`/audit_log?limit=${limit}`),

  // Monitoring
  monitoringAll: () => request('/monitoring/all'),
  monitoringOverview: () => request('/monitoring/overview'),
  monitoringRequests: (limit = 100) => request(`/monitoring/requests?limit=${limit}`),
  monitoringErrors: (limit = 100) => request(`/monitoring/errors?limit=${limit}`),
  monitoringTopEndpoints: () => request('/monitoring/top-endpoints'),
  monitoringActiveTokens: () => request('/monitoring/active-tokens'),
  monitoringNginx: () => request('/monitoring/nginx'),
  monitoringSecurity: () => request('/monitoring/security'),
  monitoringServices: () => request('/monitoring/services'),

  // Sortierung (DataMasterSort)
  sortInit: () => request('/sort/init', { method: 'POST' }),
  sortTree: () => request('/sort/tree'),
  sortMove: (type, id, new_parent_id) => request('/sort/move', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type, id, new_parent_id })
  }),
  sortCheck: () => request('/sort/check'),
  sortDiff: () => request('/sort/diff'),
  sortCreate: (type, parent_id, fields) => request('/sort/create', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type, parent_id, fields })
  }),
  sortBulkEdit: (kategorie, aufgabe, kunden_id, fields) => request('/sort/bulk-edit', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ kategorie, aufgabe, kunden_id, fields })
  }),
  sortEdit: (type, id, fields) => request('/sort/edit', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type, id, fields })
  }),
  sortDelete: (type, id) => request(`/sort/delete?type=${type}&id=${id}`, { method: 'DELETE' }),
  sortApply: () => request('/sort/apply', { method: 'POST' }),
  sortReset: () => request('/sort/reset', { method: 'POST' }),

  // Map Annotations
  getMapAnnotations: (lid) => request(`/map_annotations/${lid}`),
  getMapAnnotationsBulk: (kundenId) => request(`/map_annotations_bulk${kundenId ? '?kunden_id=' + kundenId : ''}`),
  createMapAnnotation: (data) => request('/map_annotations', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  updateMapAnnotation: (id, data) => request(`/map_annotations/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  deleteMapAnnotation: (id) => request(`/map_annotations/${id}`, { method: 'DELETE' }),
  updatePropertyPosition: (lid, lat, lng) => request(`/map_property_position/${lid}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ latitude: lat, longitude: lng })
  }),

  // Direct DB queries (via backend)
  getDbSchema: () => request('/db/schema'),
  getRawTable: (table) => request(`/raw_table/${table}`),
  updateRow: (table, id, data) => request(`/raw_table/${table}/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
  }),
  deleteRow: (table, id) => request(`/raw_table/${table}/${id}`, { method: 'DELETE' }),
}
