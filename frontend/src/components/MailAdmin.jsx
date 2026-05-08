import { useState, useEffect } from 'react'
import { API_BASE, apiFetch } from '../config'

export default function MailAdmin() {
  const [activeSection, setActiveSection] = useState('config') // config | vorlagen
  const [config, setConfig] = useState(null)
  const [vorlagen, setVorlagen] = useState([])
  const [editVorlage, setEditVorlage] = useState(null)
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState(false)
  const [message, setMessage] = useState(null)

  // Config laden
  useEffect(() => {
    apiFetch(`${API_BASE}/mail/config`)
      .then(r => r.json())
      .then(data => setConfig(data))
      .catch(() => setMessage({ type: 'error', text: 'Config konnte nicht geladen werden.' }))
  }, [])

  // Vorlagen laden
  useEffect(() => {
    loadVorlagen()
  }, [])

  const loadVorlagen = () => {
    apiFetch(`${API_BASE}/mail/vorlagen`)
      .then(r => r.json())
      .then(data => setVorlagen(data))
      .catch(() => {})
  }

  const showMsg = (type, text) => {
    setMessage({ type, text })
    setTimeout(() => setMessage(null), 4000)
  }

  // ── Config speichern ──
  const saveConfig = async () => {
    setSaving(true)
    try {
      const res = await apiFetch(`${API_BASE}/mail/config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config)
      })
      const data = await res.json()
      showMsg('success', data.message)
    } catch {
      showMsg('error', 'Fehler beim Speichern.')
    }
    setSaving(false)
  }

  // ── SMTP testen ──
  const testConnection = async () => {
    setTesting(true)
    try {
      const res = await apiFetch(`${API_BASE}/mail/test`, { method: 'POST' })
      const data = await res.json()
      showMsg(data.status === 'success' ? 'success' : 'error', data.message)
    } catch {
      showMsg('error', 'Server nicht erreichbar.')
    }
    setTesting(false)
  }

  // ── Vorlage speichern ──
  const saveVorlage = async () => {
    if (!editVorlage.name || !editVorlage.betreff || !editVorlage.text_body) {
      showMsg('error', 'Bitte alle Felder ausfuellen.')
      return
    }
    setSaving(true)
    try {
      const isNew = !editVorlage.id
      const url = isNew
        ? `${API_BASE}/mail/vorlagen`
        : `${API_BASE}/mail/vorlagen/${editVorlage.id}`
      const res = await apiFetch(url, {
        method: isNew ? 'POST' : 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editVorlage)
      })
      const data = await res.json()
      showMsg('success', data.message)
      setEditVorlage(null)
      loadVorlagen()
    } catch {
      showMsg('error', 'Fehler beim Speichern der Vorlage.')
    }
    setSaving(false)
  }

  // ── Vorlage loeschen ──
  const deleteVorlage = async (id, name) => {
    if (!confirm(`Vorlage "${name}" wirklich loeschen?`)) return
    try {
      const res = await apiFetch(`${API_BASE}/mail/vorlagen/${id}`, { method: 'DELETE' })
      const data = await res.json()
      showMsg('success', data.message)
      loadVorlagen()
    } catch {
      showMsg('error', 'Fehler beim Loeschen.')
    }
  }

  const PLATZHALTER = [
    { key: '{empfaenger_name}', desc: 'Name des Empfaengers' },
    { key: '{kunde_name}', desc: 'Kundenname' },
    { key: '{belegenheit}', desc: 'Liegenschaftsname' },
    { key: '{adresse}', desc: 'Adresse + Stadtteil' },
    { key: '{stadtteil}', desc: 'Stadtteil' },
    { key: '{arbeiten_liste}', desc: 'Auflistung der Arbeiten' },
    { key: '{mitarbeiter}', desc: 'Name des Mitarbeiters' },
    { key: '{signatur}', desc: 'Signatur aus Config' },
    { key: '{datum}', desc: 'Heutiges Datum' },
  ]

  return (
    <div className="page-content">
      {/* Section Toggle */}
      <div className="mail-admin-tabs">
        <button
          className={`mail-admin-tab ${activeSection === 'config' ? 'mail-admin-tab--active' : ''}`}
          onClick={() => setActiveSection('config')}
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
          SMTP-Server
        </button>
        <button
          className={`mail-admin-tab ${activeSection === 'vorlagen' ? 'mail-admin-tab--active' : ''}`}
          onClick={() => { setActiveSection('vorlagen'); setEditVorlage(null) }}
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM4 13a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6z" />
          </svg>
          Vorlagen
        </button>
      </div>

      {/* Message */}
      {message && (
        <div className={`mail-result mail-result--${message.type}`} style={{ marginBottom: 12 }}>
          {message.type === 'success' ? '✓ ' : '✗ '}{message.text}
        </div>
      )}

      {/* ── SMTP Config Section ── */}
      {activeSection === 'config' && config && (
        <div className="mail-admin-section animate-slideUp">
          <h3 className="mail-admin-title">
            <svg className="w-5 h-5 text-blue-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2" />
            </svg>
            Mailserver-Einstellungen
          </h3>

          <div className="mail-admin-form">
            <div className="mail-form-row">
              <div className="mail-form-group mail-form-group--wide">
                <label>SMTP-Server</label>
                <input type="text" value={config.smtp_host || ''} placeholder="smtp.gmail.com"
                  onChange={e => setConfig({ ...config, smtp_host: e.target.value })} />
              </div>
              <div className="mail-form-group">
                <label>Port</label>
                <input type="number" value={config.smtp_port || 587}
                  onChange={e => setConfig({ ...config, smtp_port: parseInt(e.target.value) || 587 })} />
              </div>
            </div>

            <div className="mail-form-row">
              <div className="mail-form-group mail-form-group--wide">
                <label>Benutzername / E-Mail</label>
                <input type="text" value={config.smtp_user || ''} placeholder="user@example.com"
                  onChange={e => setConfig({ ...config, smtp_user: e.target.value })} />
              </div>
              <div className="mail-form-group">
                <label>Passwort</label>
                <input type="password" value={config.smtp_pass || ''} placeholder={config.smtp_pass_set ? '********' : 'Passwort'}
                  onChange={e => setConfig({ ...config, smtp_pass: e.target.value })} />
              </div>
            </div>

            <div className="mail-form-group">
              <label>Absender-Adresse (From)</label>
              <input type="text" value={config.smtp_from || ''} placeholder="noreply@firma.de"
                onChange={e => setConfig({ ...config, smtp_from: e.target.value })} />
            </div>

            <div className="mail-form-group">
              <label>Absender-Name</label>
              <input type="text" value={config.absender_name || ''} placeholder="Gartenpflege-Team"
                onChange={e => setConfig({ ...config, absender_name: e.target.value })} />
            </div>

            <div className="mail-form-group">
              <label>Standard-Signatur</label>
              <textarea rows="2" value={config.signatur || ''} placeholder="Mit freundlichen Gruessen"
                onChange={e => setConfig({ ...config, signatur: e.target.value })} />
            </div>

            <label className="mail-checkbox" style={{ marginTop: 8 }}>
              <input type="checkbox" checked={!!config.smtp_tls}
                onChange={e => setConfig({ ...config, smtp_tls: e.target.checked ? 1 : 0 })} />
              <span className="mail-checkbox-mark">
                {config.smtp_tls ? (
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                ) : null}
              </span>
              <span>TLS/STARTTLS verwenden</span>
            </label>

            <div className="mail-admin-actions">
              <button onClick={saveConfig} disabled={saving}
                className="mail-send-btn mail-send-btn--active" style={{ flex: 1 }}>
                {saving ? <div className="mail-spinner" /> : (
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                )}
                <span>Speichern</span>
              </button>
              <button onClick={testConnection} disabled={testing}
                className="mail-test-btn">
                {testing ? <div className="mail-spinner" /> : (
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
                  </svg>
                )}
                <span>Testen</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Vorlagen Section ── */}
      {activeSection === 'vorlagen' && !editVorlage && (
        <div className="mail-admin-section animate-slideUp">
          <div className="mail-admin-title-row">
            <h3 className="mail-admin-title">
              <svg className="w-5 h-5 text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              Mail-Vorlagen
            </h3>
            <button className="mail-add-btn" onClick={() => setEditVorlage({
              name: '', betreff: '', text_body: '', kategorie: 'Allgemein', ist_standard: 0
            })}>
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2.5">
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
              </svg>
              Neue Vorlage
            </button>
          </div>

          {vorlagen.length === 0 ? (
            <p className="text-sm text-slate-500 mt-4">Keine Vorlagen vorhanden.</p>
          ) : (
            <div className="mail-vorlagen-list">
              {vorlagen.map(v => (
                <div key={v.id} className="mail-vorlage-card">
                  <div className="mail-vorlage-header">
                    <div>
                      <span className="mail-vorlage-name">{v.name}</span>
                      {v.ist_standard ? <span className="mail-vorlage-badge">Standard</span> : null}
                    </div>
                    <span className="mail-vorlage-kat">{v.kategorie}</span>
                  </div>
                  <p className="mail-vorlage-betreff">{v.betreff}</p>
                  <p className="mail-vorlage-preview">{v.text_body.substring(0, 120)}...</p>
                  <div className="mail-vorlage-actions">
                    <button onClick={() => setEditVorlage({ ...v })} className="mail-vorlage-btn mail-vorlage-btn--edit">
                      Bearbeiten
                    </button>
                    <button onClick={() => deleteVorlage(v.id, v.name)} className="mail-vorlage-btn mail-vorlage-btn--delete">
                      Loeschen
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Vorlage Editor ── */}
      {activeSection === 'vorlagen' && editVorlage && (
        <div className="mail-admin-section animate-slideUp">
          <h3 className="mail-admin-title">
            <svg className="w-5 h-5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
              <path strokeLinecap="round" strokeLinejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
            </svg>
            {editVorlage.id ? 'Vorlage bearbeiten' : 'Neue Vorlage'}
          </h3>

          <div className="mail-admin-form">
            <div className="mail-form-row">
              <div className="mail-form-group mail-form-group--wide">
                <label>Name</label>
                <input type="text" value={editVorlage.name} placeholder="z.B. Arbeitsankuendigung"
                  onChange={e => setEditVorlage({ ...editVorlage, name: e.target.value })} />
              </div>
              <div className="mail-form-group">
                <label>Kategorie</label>
                <input type="text" value={editVorlage.kategorie} placeholder="Allgemein"
                  onChange={e => setEditVorlage({ ...editVorlage, kategorie: e.target.value })} />
              </div>
            </div>

            <div className="mail-form-group">
              <label>Betreff</label>
              <input type="text" value={editVorlage.betreff} placeholder="Betreff mit {belegenheit} Platzhaltern"
                onChange={e => setEditVorlage({ ...editVorlage, betreff: e.target.value })} />
            </div>

            <div className="mail-form-group">
              <label>Mailtext</label>
              <textarea rows="10" value={editVorlage.text_body}
                placeholder="Mailtext mit Platzhaltern..."
                onChange={e => setEditVorlage({ ...editVorlage, text_body: e.target.value })} />
            </div>

            {/* Platzhalter-Referenz */}
            <div className="mail-platzhalter-box">
              <p className="mail-platzhalter-title">Verfuegbare Platzhalter:</p>
              <div className="mail-platzhalter-grid">
                {PLATZHALTER.map(p => (
                  <button key={p.key} className="mail-platzhalter-chip"
                    onClick={() => {
                      const textarea = document.querySelector('.mail-admin-form textarea')
                      if (textarea) {
                        const start = textarea.selectionStart
                        const before = editVorlage.text_body.substring(0, start)
                        const after = editVorlage.text_body.substring(start)
                        setEditVorlage({ ...editVorlage, text_body: before + p.key + after })
                      }
                    }}
                  >
                    <code>{p.key}</code>
                    <span>{p.desc}</span>
                  </button>
                ))}
              </div>
            </div>

            <label className="mail-checkbox" style={{ marginTop: 8 }}>
              <input type="checkbox" checked={!!editVorlage.ist_standard}
                onChange={e => setEditVorlage({ ...editVorlage, ist_standard: e.target.checked ? 1 : 0 })} />
              <span className="mail-checkbox-mark">
                {editVorlage.ist_standard ? (
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                ) : null}
              </span>
              <span>Als Standard-Vorlage verwenden</span>
            </label>

            <div className="mail-admin-actions">
              <button onClick={saveVorlage} disabled={saving}
                className="mail-send-btn mail-send-btn--active" style={{ flex: 1 }}>
                {saving ? <div className="mail-spinner" /> : (
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                )}
                <span>Speichern</span>
              </button>
              <button onClick={() => setEditVorlage(null)} className="mail-test-btn">
                <span>Abbrechen</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
