import { useState, useEffect } from 'react'

import { API_BASE, apiFetch } from '../config'

const ARBEITEN = [
  'Gehölzschnitt',
  'Heckenschnitt',
  'Rasenmähen',
  'Laub',
  'Krauten'
]

export default function MailNotify({ customerId, propertyId, customerName, propertyName, propertyDistrict, workerName, photos = [] }) {
  const [selected, setSelected] = useState(new Set())
  const [contacts, setContacts] = useState([])
  const [chosenContact, setChosenContact] = useState('')
  const [manualEmail, setManualEmail] = useState('')
  const [manualName, setManualName] = useState('')
  const [vorlagen, setVorlagen] = useState([])
  const [chosenVorlage, setChosenVorlage] = useState('')
  const [sending, setSending] = useState(false)
  const [result, setResult] = useState(null)
  const [showExtras, setShowExtras] = useState(false)
  const [cc, setCc] = useState('')
  const [bcc, setBcc] = useState('')
  const [attachPhotos, setAttachPhotos] = useState(false)
  const [propertyPhotos, setPropertyPhotos] = useState([])
  const [smtpStatus, setSmtpStatus] = useState(null) // 'ok', 'sandbox', 'error', null
  const [smtpConfig, setSmtpConfig] = useState({})
  const [editBetreff, setEditBetreff] = useState('')
  const [editBody, setEditBody] = useState('')
  const [editMode, setEditMode] = useState(false)

  // SMTP-Status und Config laden
  useEffect(() => {
    apiFetch(`${API_BASE}/mail/config`)
      .then(r => {
        if (!r.ok) throw new Error('not ok')
        return r.json()
      })
      .then(cfg => {
        setSmtpConfig(cfg)
        if (cfg.smtp_host && cfg.smtp_host.includes('mailtrap')) {
          setSmtpStatus('sandbox')
        } else if (cfg.smtp_host && (cfg.smtp_pass_set || cfg.smtp_pass_masked)) {
          setSmtpStatus('ok')
        } else if (cfg.smtp_host) {
          setSmtpStatus('ok')
        } else {
          setSmtpStatus('error')
        }
      })
      .catch(() => setSmtpStatus(null))
  }, [])

  // Kontakte laden
  useEffect(() => {
    if (!customerId) return
    const url = propertyId
      ? `${API_BASE}/contacts/${customerId}?liegenschaft_id=${propertyId}`
      : `${API_BASE}/contacts/${customerId}`
    apiFetch(url)
      .then(r => r.json())
      .then(data => {
        setContacts(data)
        setChosenContact('')
      })
      .catch(() => setContacts([]))
  }, [customerId, propertyId])

  // Vorlagen laden
  useEffect(() => {
    apiFetch(`${API_BASE}/mail/vorlagen`)
      .then(r => r.json())
      .then(data => {
        setVorlagen(data)
        const std = data.find(v => v.ist_standard)
        if (std) setChosenVorlage(std.id.toString())
      })
      .catch(() => setVorlagen([]))
  }, [])

  // Fotos der Liegenschaft laden
  useEffect(() => {
    if (!propertyId) return
    apiFetch(`${API_BASE}/photos/${propertyId}`)
      .then(r => r.json())
      .then(data => setPropertyPhotos(data))
      .catch(() => setPropertyPhotos([]))
  }, [propertyId])

  const toggleArbeit = (arbeit) => {
    const next = new Set(selected)
    next.has(arbeit) ? next.delete(arbeit) : next.add(arbeit)
    setSelected(next)
  }

  const handleSend = async () => {
    if (selected.size === 0) return
    const contact = chosenContact
      ? contacts.find(c => c.email === chosenContact)
      : (manualEmail && manualEmail.includes('@'))
        ? { name: manualName || manualEmail.split('@')[0], email: manualEmail }
        : null
    if (!contact) return

    setSending(true)
    setResult(null)

    // Foto-IDs fuer Anhaenge
    const fotoIds = attachPhotos ? propertyPhotos.map(p => p.id) : []

    try {
      const res = await apiFetch(`${API_BASE}/send_mail`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          kunde_name: customerName,
          belegenheit: propertyName,
          stadtteil: propertyDistrict || '',
          empfaenger_email: contact.email,
          empfaenger_name: contact.name,
          arbeiten: Array.from(selected),
          mitarbeiter: workerName,
          vorlage_id: chosenVorlage ? parseInt(chosenVorlage) : null,
          cc: cc.trim(),
          bcc: bcc.trim(),
          anhang_foto_ids: fotoIds,
          liegenschaft_id: propertyId ? parseInt(propertyId) : null,
          custom_betreff: editBetreff,
          custom_body: editBody
        })
      })
      const data = await res.json()

      if (data.status === 'preview' && data.mailto) {
        window.open(data.mailto, '_blank')
        setResult({ type: 'info', text: 'Mail-Client wird geoeffnet...' })
      } else if (data.status === 'sent') {
        setResult({ type: 'success', text: data.message })
      } else {
        setResult({ type: 'error', text: data.detail || 'Unbekannter Fehler' })
      }
    } catch (e) {
      setResult({ type: 'error', text: 'Verbindungsfehler zum Server.' })
    } finally {
      setSending(false)
    }
  }

  const hasEmail = chosenContact || (manualEmail && manualEmail.includes('@'))
  const canSend = selected.size > 0 && hasEmail
  const selectedContact = chosenContact
    ? contacts.find(c => c.email === chosenContact)
    : (manualEmail && manualEmail.includes('@'))
      ? { name: manualName || manualEmail.split('@')[0], email: manualEmail, rolle: 'Manuell' }
      : null
  const selectedVorlage = vorlagen.find(v => v.id.toString() === chosenVorlage)

  // Mail-Text aus Vorlage generieren
  const generateMailContent = () => {
    const arbeitenListe = Array.from(selected).map(a => `- ${a}`).join('\n')
    const contactName = selectedContact?.name || 'Kunde'
    const ort = `${propertyName || ''}${propertyDistrict ? `, ${propertyDistrict}` : ''}`

    let betreff = `Arbeitsankuendigung - ${propertyName || ''}`
    let body = `Sehr geehrte/r ${contactName},\n\nwir sind heute bei Ihnen,\n${ort}\n\nund erbringen heute folgende Arbeiten:\n${arbeitenListe}\n\nMit freundlichen Gruessen\n${workerName || ''}`

    if (selectedVorlage) {
      const replacePlaceholders = (text) => {
        if (!text) return ''
        return text
          .replace(/\{empfaenger_name\}/g, contactName)
          .replace(/\{belegenheit\}/g, propertyName || '')
          .replace(/\{stadtteil\}/g, propertyDistrict || '')
          .replace(/\{adresse\}/g, ort)
          .replace(/\{arbeiten_liste\}/g, arbeitenListe)
          .replace(/\{mitarbeiter\}/g, workerName || '')
          .replace(/\{kunde_name\}/g, customerName || '')
          .replace(/\{datum\}/g, new Date().toLocaleDateString('de-DE'))
          .replace(/\{signatur\}/g, smtpConfig.signatur || 'Mit freundlichen Gruessen')
          .replace(/\{firmenname\}/g, smtpConfig.firmenname || '')
          .replace(/\{firmen_telefon\}/g, smtpConfig.firmen_telefon || '')
          .replace(/\{firmen_website\}/g, smtpConfig.firmen_website || '')
      }
      betreff = replacePlaceholders(selectedVorlage.betreff)
      body = replacePlaceholders(selectedVorlage.text_body)
    }

    return { betreff, body }
  }

  // Vorschau generieren wenn Email vorhanden
  useEffect(() => {
    if (hasEmail && !editMode) {
      const { betreff, body } = generateMailContent()
      setEditBetreff(betreff)
      setEditBody(body)
    }
  }, [selected, chosenContact, manualEmail, manualName, chosenVorlage, hasEmail,
      propertyName, propertyDistrict, workerName, customerName, smtpConfig, selectedVorlage])

  return (
    <div className="mail-notify">
      <div className="mail-notify-header">
        <svg className="w-5 h-5 text-blue-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
          <path strokeLinecap="round" strokeLinejoin="round" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
        </svg>
        <span>Kundenbenachrichtigung</span>
        {smtpStatus === 'sandbox' && <span className="mail-status-badge mail-status--sandbox">🧪 Testmodus</span>}
        {smtpStatus === 'ok' && <span className="mail-status-badge mail-status--ok">✓ Live</span>}
        {smtpStatus === 'error' && <span className="mail-status-badge mail-status--error">⚠ SMTP fehlt</span>}
      </div>

      {/* Sandbox-Hinweis */}
      {smtpStatus === 'sandbox' && (
        <div className="mail-sandbox-notice">
          🧪 Sandbox aktiv — Mails werden <strong>nicht</strong> versendet, sondern landen in Mailtrap.
        </div>
      )}

      {/* SMTP-Warnung */}
      {smtpStatus === 'error' && (
        <div className="mail-smtp-warning">
          ⚠ Kein SMTP-Server konfiguriert. Bitte in Streamlit unter Mail-Verwaltung einrichten.
        </div>
      )}

      {/* Vorlage Auswahl */}
      {vorlagen.length > 0 && (
        <div className="mail-recipient" style={{ marginBottom: 12 }}>
          <label className="mail-section-label">Vorlage:</label>
          <select
            className="mail-contact-select"
            value={chosenVorlage}
            onChange={e => setChosenVorlage(e.target.value)}
          >
            <option value="">Standard (ohne Vorlage)</option>
            {vorlagen.map(v => (
              <option key={v.id} value={v.id.toString()}>
                {v.name} {v.ist_standard ? '(Standard)' : ''} — {v.kategorie}
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Arbeiten-Checkboxen */}
      <div className="mail-arbeiten">
        <label className="mail-section-label">Heutige Arbeiten:</label>
        <div className="mail-checkbox-grid">
          {ARBEITEN.map(arbeit => (
            <label key={arbeit} className={`mail-checkbox ${selected.has(arbeit) ? 'mail-checkbox--checked' : ''}`}>
              <input
                type="checkbox"
                checked={selected.has(arbeit)}
                onChange={() => toggleArbeit(arbeit)}
              />
              <span className="mail-checkbox-mark">
                {selected.has(arbeit) && (
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                )}
              </span>
              <span>{arbeit}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Empfaenger-Auswahl */}
      <div className="mail-recipient">
        <label className="mail-section-label">Empfaenger:</label>
        {contacts.length > 0 && (
          <select
            className="mail-contact-select"
            value={chosenContact}
            onChange={e => {
              setChosenContact(e.target.value)
              if (e.target.value) {
                setManualEmail('')
                setManualName('')
              }
            }}
          >
            <option value="">Kontakt auswaehlen...</option>
            {contacts.map((c, i) => (
              <option key={i} value={c.email}>
                {c.name} — {c.email} ({c.rolle})
              </option>
            ))}
          </select>
        )}

        {contacts.length > 0 && !chosenContact && (
          <div className="mail-or-divider">oder manuell eingeben:</div>
        )}
        {contacts.length === 0 && (
          <div className="mail-or-divider" style={{ marginTop: 0 }}>E-Mail-Adresse eingeben:</div>
        )}

        {!chosenContact && (
          <div className="mail-manual-input">
            <input
              type="email"
              className="mail-edit-input"
              placeholder="empfaenger@beispiel.de"
              value={manualEmail}
              onChange={e => setManualEmail(e.target.value)}
            />
            <input
              type="text"
              className="mail-edit-input"
              placeholder="Name (optional)"
              value={manualName}
              onChange={e => setManualName(e.target.value)}
              style={{ marginTop: 6 }}
            />
          </div>
        )}
      </div>

      {/* Erweiterte Optionen Toggle */}
      <button
        className="mail-extras-toggle"
        onClick={() => setShowExtras(!showExtras)}
      >
        <svg className={`w-4 h-4 transition-transform ${showExtras ? 'rotate-90' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
        </svg>
        <span>Erweiterte Optionen</span>
        {(cc || bcc || attachPhotos) && <span className="mail-extras-badge">aktiv</span>}
      </button>

      {showExtras && (
        <div className="mail-extras">
          <div className="mail-extras-row">
            <label className="mail-section-label">CC:</label>
            <input
              type="text"
              className="mail-extras-input"
              placeholder="cc@beispiel.de, cc2@beispiel.de"
              value={cc}
              onChange={e => setCc(e.target.value)}
            />
          </div>
          <div className="mail-extras-row">
            <label className="mail-section-label">BCC:</label>
            <input
              type="text"
              className="mail-extras-input"
              placeholder="bcc@beispiel.de"
              value={bcc}
              onChange={e => setBcc(e.target.value)}
            />
          </div>
          {propertyPhotos.length > 0 && (
            <label className={`mail-checkbox ${attachPhotos ? 'mail-checkbox--checked' : ''}`} style={{ marginTop: 8 }}>
              <input
                type="checkbox"
                checked={attachPhotos}
                onChange={() => setAttachPhotos(!attachPhotos)}
              />
              <span className="mail-checkbox-mark">
                {attachPhotos && (
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                )}
              </span>
              <span>{propertyPhotos.length} Foto(s) anhaengen</span>
            </label>
          )}
        </div>
      )}

      {/* Editierbare Vorschau */}
      {hasEmail && (
        <div className="mail-preview">
          <div className="mail-preview-header">
            <p className="mail-preview-label">
              {editMode ? '✏️ Mail bearbeiten' : 'Vorschau'}{selectedVorlage ? ` (${selectedVorlage.name})` : ''}
            </p>
            <button
              className="mail-edit-toggle"
              onClick={() => {
                if (!editMode) {
                  const { betreff, body } = generateMailContent()
                  setEditBetreff(betreff)
                  setEditBody(body)
                }
                setEditMode(!editMode)
              }}
            >
              {editMode ? '👁️ Vorschau' : '✏️ Bearbeiten'}
            </button>
          </div>

          <div className="mail-preview-body">
            <p>An: {selectedContact?.name} &lt;{selectedContact?.email}&gt;</p>
            {cc && <p style={{ fontSize: '0.75rem', color: '#64748b' }}>CC: {cc}</p>}
            {bcc && <p style={{ fontSize: '0.75rem', color: '#64748b' }}>BCC: {bcc}</p>}

            <hr style={{ border: 'none', borderTop: '1px solid rgba(255,255,255,0.08)', margin: '8px 0' }} />

            {editMode ? (
              <>
                <label className="mail-edit-label">Betreff:</label>
                <input
                  type="text"
                  className="mail-edit-input"
                  value={editBetreff}
                  onChange={e => setEditBetreff(e.target.value)}
                />
                <label className="mail-edit-label" style={{ marginTop: 8 }}>Nachricht:</label>
                <textarea
                  className="mail-edit-textarea"
                  value={editBody}
                  onChange={e => setEditBody(e.target.value)}
                  rows={10}
                />
              </>
            ) : (
              <>
                <p style={{ color: '#93c5fd', marginTop: 4 }}>Betreff: {editBetreff}</p>
                <hr style={{ border: 'none', borderTop: '1px solid rgba(255,255,255,0.08)', margin: '8px 0' }} />
                <div className="mail-preview-text">
                  {editBody.split('\n').map((line, i) => (
                    <p key={i}>{line || '\u00A0'}</p>
                  ))}
                </div>
              </>
            )}

            {attachPhotos && propertyPhotos.length > 0 && (
              <p style={{ marginTop: 8, fontSize: '0.75rem', color: '#60a5fa' }}>
                + {propertyPhotos.length} Foto-Anhang(e)
              </p>
            )}
          </div>
        </div>
      )}

      {/* Senden-Button */}
      <button
        onClick={handleSend}
        disabled={!canSend || sending}
        className={`mail-send-btn ${canSend && !sending ? 'mail-send-btn--active' : 'mail-send-btn--disabled'}`}
      >
        {sending ? (
          <div className="mail-spinner" />
        ) : (
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
          </svg>
        )}
        <span>{sending ? 'Wird gesendet...' : 'Mail senden'}</span>
        {selected.size > 0 && !sending && (
          <span className="mail-send-count">{selected.size}</span>
        )}
      </button>

      {/* Ergebnis */}
      {result && (
        <div className={`mail-result mail-result--${result.type}`}>
          {result.type === 'success' && '✓ '}
          {result.type === 'error' && '✗ '}
          {result.type === 'info' && 'i '}
          {result.text}
        </div>
      )}
    </div>
  )
}
