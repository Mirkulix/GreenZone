import { useState, useEffect, useRef } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { api } from '../api'

export default function TabQRCode() {
  const [mitarbeiter, setMitarbeiter] = useState([])
  const [selectedMA, setSelectedMA] = useState('')
  const [tokens, setTokens] = useState([])
  const [generated, setGenerated] = useState(null)
  const [loading, setLoading] = useState(false)
  const qrRef = useRef(null)

  // Mitarbeiter-Formular
  const [newName, setNewName] = useState('')
  const [newEmail, setNewEmail] = useState('')
  const [newTelefon, setNewTelefon] = useState('')
  const [editId, setEditId] = useState(null)
  const [editName, setEditName] = useState('')
  const [editEmail, setEditEmail] = useState('')
  const [editTelefon, setEditTelefon] = useState('')
  const [expandedToken, setExpandedToken] = useState(null)
  const [editTokenId, setEditTokenId] = useState(null)
  const [editTokenName, setEditTokenName] = useState('')

  useEffect(() => {
    loadMitarbeiter()
    loadTokens()
  }, [])

  const loadMitarbeiter = () => {
    api.getMitarbeiter().then(setMitarbeiter).catch(console.error)
  }

  const loadTokens = () => {
    api.listQRTokens().then(setTokens).catch(console.error)
  }

  const handleAddMA = async (e) => {
    e.preventDefault()
    if (!newName.trim()) return
    try {
      await api.createMitarbeiter({ name: newName.trim(), email: newEmail.trim(), telefon: newTelefon.trim() })
      setNewName('')
      setNewEmail('')
      setNewTelefon('')
      loadMitarbeiter()
    } catch (err) {
      alert('Fehler: ' + err.message)
    }
  }

  const handleEditMA = async (id) => {
    try {
      await api.updateMitarbeiter(id, { name: editName.trim(), email: editEmail.trim(), telefon: editTelefon.trim() })
      setEditId(null)
      loadMitarbeiter()
    } catch (err) {
      alert('Fehler: ' + err.message)
    }
  }

  const handleDeleteMA = async (id, name) => {
    if (!confirm(`"${name}" wirklich löschen?`)) return
    try {
      await api.deleteMitarbeiter(id)
      loadMitarbeiter()
    } catch (err) {
      alert('Fehler: ' + err.message)
    }
  }

  const startEdit = (m) => {
    setEditId(m.id)
    setEditName(m.name)
    setEditEmail(m.email || '')
    setEditTelefon(m.telefon || '')
  }

  const handleGenerate = async () => {
    if (!selectedMA) return
    setLoading(true)
    try {
      const data = await api.generateQR(parseInt(selectedMA), 'mobile')
      setGenerated(data)
      loadTokens()
    } catch (err) {
      alert('Fehler: ' + err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleGenerateDashboard = async () => {
    setLoading(true)
    try {
      const data = await api.generateQR(0, 'dashboard')
      setGenerated(data)
      loadTokens()
    } catch (err) {
      alert('Fehler: ' + err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleSaveTokenName = async (id) => {
    if (!editTokenName.trim()) return
    try {
      await api.updateQRToken(id, editTokenName.trim())
      setEditTokenId(null)
      loadTokens()
    } catch (err) {
      alert('Fehler: ' + err.message)
    }
  }

  const handleRevoke = async (id) => {
    if (!confirm('Token wirklich widerrufen?')) return
    try {
      await api.revokeQRToken(id)
      loadTokens()
    } catch (err) {
      alert('Fehler: ' + err.message)
    }
  }

  const handlePrint = () => {
    const content = qrRef.current
    if (!content) return
    const win = window.open('', '_blank')
    win.document.write(`
      <html><head><title>QR-Code</title>
      <style>body{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;font-family:sans-serif;}</style>
      </head><body>
        <h2>${generated.mitarbeiter_name}</h2>
        ${content.innerHTML}
        <p style="margin-top:1rem;font-size:0.75rem;color:#666;">${generated.url}</p>
      </body></html>
    `)
    win.document.close()
    win.print()
  }

  return (
    <div className="tab-content">
      {/* Mitarbeiter-Verwaltung */}
      <div className="card">
        <div className="card-header">
          <h2>Mitarbeiter verwalten</h2>
        </div>
        <div className="card-body">
          {/* Neuen Mitarbeiter anlegen */}
          <form onSubmit={handleAddMA} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
            <input
              type="text"
              className="form-input"
              placeholder="Name *"
              value={newName}
              onChange={e => setNewName(e.target.value)}
              required
              style={{ flex: '2 1 150px' }}
            />
            <input
              type="email"
              className="form-input"
              placeholder="E-Mail"
              value={newEmail}
              onChange={e => setNewEmail(e.target.value)}
              style={{ flex: '2 1 150px' }}
            />
            <input
              type="text"
              className="form-input"
              placeholder="Telefon"
              value={newTelefon}
              onChange={e => setNewTelefon(e.target.value)}
              style={{ flex: '1 1 120px' }}
            />
            <button type="submit" className="btn btn-primary">
              Hinzufügen
            </button>
          </form>

          {/* Mitarbeiter-Liste */}
          {mitarbeiter.length === 0 ? (
            <p style={{ color: '#9ca3af' }}>Noch keine Mitarbeiter angelegt.</p>
          ) : (
            <div style={{ overflowX: 'auto' }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>E-Mail</th>
                    <th>Telefon</th>
                    <th>Aktionen</th>
                  </tr>
                </thead>
                <tbody>
                  {mitarbeiter.map(m => (
                    <tr key={m.id}>
                      {editId === m.id ? (
                        <>
                          <td><input className="form-input" value={editName} onChange={e => setEditName(e.target.value)} /></td>
                          <td><input className="form-input" value={editEmail} onChange={e => setEditEmail(e.target.value)} /></td>
                          <td><input className="form-input" value={editTelefon} onChange={e => setEditTelefon(e.target.value)} /></td>
                          <td style={{ display: 'flex', gap: 4 }}>
                            <button className="btn btn-primary" style={{ padding: '2px 10px', fontSize: '0.8rem' }} onClick={() => handleEditMA(m.id)}>
                              Speichern
                            </button>
                            <button className="btn btn-secondary" style={{ padding: '2px 10px', fontSize: '0.8rem' }} onClick={() => setEditId(null)}>
                              Abbrechen
                            </button>
                          </td>
                        </>
                      ) : (
                        <>
                          <td>{m.name}</td>
                          <td>{m.email || '—'}</td>
                          <td>{m.telefon || '—'}</td>
                          <td style={{ display: 'flex', gap: 4 }}>
                            <button className="btn btn-secondary" style={{ padding: '2px 10px', fontSize: '0.8rem' }} onClick={() => startEdit(m)}>
                              Bearbeiten
                            </button>
                            <button className="btn btn-danger" style={{ padding: '2px 10px', fontSize: '0.8rem' }} onClick={() => handleDeleteMA(m.id, m.name)}>
                              Löschen
                            </button>
                          </td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* QR-Code generieren */}
      <div className="card" style={{ marginTop: '1.5rem' }}>
        <div className="card-header">
          <h2>QR-Code generieren</h2>
        </div>
        <div className="card-body">
          {/* Mobile QR */}
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
            <div style={{ flex: 1, minWidth: 200 }}>
              <label className="form-label">Mitarbeiter (Mobile App)</label>
              <select
                className="form-select"
                value={selectedMA}
                onChange={e => setSelectedMA(e.target.value)}
              >
                <option value="">-- Mitarbeiter wählen --</option>
                {mitarbeiter.filter(m => m.ist_aktiv).map(m => (
                  <option key={m.id} value={m.id}>{m.name}</option>
                ))}
              </select>
            </div>
            <button
              className="btn btn-primary"
              onClick={handleGenerate}
              disabled={!selectedMA || loading}
            >
              {loading ? 'Wird generiert...' : 'Mobile QR-Code'}
            </button>
          </div>

          {/* Dashboard QR */}
          <div style={{ marginTop: '1rem', paddingTop: '1rem', borderTop: '1px solid #ffffff10' }}>
            <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ flex: 1, fontSize: '0.9rem', color: '#d1d5db' }}>
                <strong>Dashboard-Zugang</strong>
                <span style={{ color: '#9ca3af', marginLeft: 6, fontSize: '0.8rem' }}>Superuser-Login per QR-Code</span>
              </div>
              <button
                className="btn btn-secondary"
                onClick={handleGenerateDashboard}
                disabled={loading}
              >
                {loading ? 'Wird generiert...' : 'Dashboard QR-Code'}
              </button>
            </div>
          </div>

          {generated && (
            <div style={{
              marginTop: '1.5rem',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '1rem',
            }}>
              <div ref={qrRef} style={{
                background: '#fff',
                padding: '1.5rem',
                borderRadius: 12,
                display: 'inline-block',
              }}>
                <QRCodeSVG value={generated.url} size={220} level="H" />
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontWeight: 600, fontSize: '1.1rem' }}>{generated.mitarbeiter_name}</div>
                <div style={{
                  fontSize: '0.75rem',
                  color: '#9ca3af',
                  marginTop: 4,
                  wordBreak: 'break-all',
                  maxWidth: 400,
                }}>{generated.url}</div>
              </div>
              <button className="btn btn-secondary" onClick={handlePrint}>
                Drucken
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Token-Liste mit QR-Codes */}
      <div className="card" style={{ marginTop: '1.5rem' }}>
        <div className="card-header">
          <h2>Gespeicherte QR-Codes</h2>
        </div>
        <div className="card-body">
          {tokens.length === 0 ? (
            <p style={{ color: '#9ca3af' }}>Noch keine QR-Codes generiert.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {tokens.map(t => {
                const isDashboard = t.token_type === 'dashboard'
                const url = isDashboard
                  ? `${window.location.origin}/dashboard/?token=${t.token}`
                  : `${window.location.origin}/mobile/?token=${t.token}`
                const isExpanded = expandedToken === t.id
                return (
                  <div key={t.id} style={{
                    border: '1px solid',
                    borderColor: t.is_active ? '#1f3a2e' : '#3b1c1c',
                    borderRadius: 10,
                    background: t.is_active ? '#111c17' : '#1a1111',
                    opacity: t.is_active ? 1 : 0.6,
                    overflow: 'hidden',
                  }}>
                    {/* Header-Zeile – klickbar */}
                    <div
                      onClick={() => setExpandedToken(isExpanded ? null : t.id)}
                      style={{
                        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                        padding: '0.75rem 1rem', cursor: 'pointer', gap: '0.75rem', flexWrap: 'wrap',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flex: 1, minWidth: 0 }}>
                        <span style={{ fontSize: '1.25rem' }}>{isExpanded ? '▾' : '▸'}</span>
                        <div style={{ flex: 1, minWidth: 0 }}>
                          {editTokenId === t.id ? (
                            <div style={{ display: 'flex', gap: 4, alignItems: 'center' }} onClick={e => e.stopPropagation()}>
                              <input
                                className="form-input"
                                value={editTokenName}
                                onChange={e => setEditTokenName(e.target.value)}
                                onKeyDown={e => { if (e.key === 'Enter') { handleSaveTokenName(t.id); } if (e.key === 'Escape') { setEditTokenId(null); } }}
                                autoFocus
                                style={{ padding: '3px 8px', fontSize: '0.9rem' }}
                              />
                              <button className="btn btn-primary" style={{ padding: '2px 10px', fontSize: '0.8rem' }} onClick={() => handleSaveTokenName(t.id)}>
                                Speichern
                              </button>
                              <button className="btn btn-secondary" style={{ padding: '2px 10px', fontSize: '0.8rem' }} onClick={() => setEditTokenId(null)}>
                                Abbrechen
                              </button>
                            </div>
                          ) : (
                            <>
                              <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                                {t.mitarbeiter_name}
                                {t.is_active && (
                                  <span
                                    style={{ fontSize: '0.75rem', color: '#9ca3af', cursor: 'pointer' }}
                                    title="Name bearbeiten"
                                    onClick={e => { e.stopPropagation(); setEditTokenId(t.id); setEditTokenName(t.mitarbeiter_name) }}
                                  >&#9998;</span>
                                )}
                              </div>
                              <div style={{ fontSize: '0.75rem', color: '#9ca3af' }}>
                                {new Date(t.created_at).toLocaleString('de-DE')}
                              </div>
                            </>
                          )}
                        </div>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <span style={{
                          padding: '2px 8px', borderRadius: 9999, fontSize: '0.75rem', fontWeight: 600,
                          background: isDashboard ? '#1e3a5f' : '#1a2e1a',
                          color: isDashboard ? '#93c5fd' : '#86efac',
                        }}>
                          {isDashboard ? 'Dashboard' : 'Mobile'}
                        </span>
                        <span style={{
                          padding: '2px 8px', borderRadius: 9999, fontSize: '0.75rem', fontWeight: 600,
                          background: t.is_active ? '#065f46' : '#7f1d1d',
                          color: t.is_active ? '#6ee7b7' : '#fca5a5',
                        }}>
                          {t.is_active ? 'Aktiv' : 'Widerrufen'}
                        </span>
                        {t.is_active && (
                          <button
                            className="btn btn-danger"
                            style={{ padding: '2px 10px', fontSize: '0.8rem' }}
                            onClick={(e) => { e.stopPropagation(); handleRevoke(t.id) }}
                          >
                            Widerrufen
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Aufgeklappter Bereich mit QR-Code */}
                    {isExpanded && (
                      <div style={{
                        borderTop: '1px solid #ffffff10',
                        padding: '1.25rem',
                        display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.75rem',
                      }}>
                        <div id={`qr-print-${t.id}`} style={{ background: '#fff', padding: '1rem', borderRadius: 10, display: 'inline-block' }}>
                          <QRCodeSVG value={url} size={180} level="H" />
                        </div>
                        <div style={{ fontWeight: 600 }}>{t.mitarbeiter_name}</div>
                        <div style={{ fontSize: '0.7rem', color: '#9ca3af', wordBreak: 'break-all', maxWidth: 360, textAlign: 'center' }}>
                          {url}
                        </div>
                        <div style={{ display: 'flex', gap: '0.5rem' }}>
                          <button className="btn btn-secondary" style={{ fontSize: '0.8rem' }} onClick={() => {
                            const qrContainer = document.getElementById(`qr-print-${t.id}`)
                            const svgHtml = qrContainer ? qrContainer.innerHTML : ''
                            const win = window.open('', '_blank')
                            win.document.write(`<html><head><title>QR-Code – ${t.mitarbeiter_name}</title>
                              <style>body{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;font-family:sans-serif;}</style>
                              </head><body><h2>${t.mitarbeiter_name}</h2><div style="padding:1rem">${svgHtml}</div>
                              <p style="margin-top:1rem;font-size:0.75rem;color:#666;">${url}</p></body></html>`)
                            win.document.close()
                            win.print()
                          }}>
                            Drucken
                          </button>
                          <button className="btn btn-secondary" style={{ fontSize: '0.8rem' }} onClick={() => {
                            navigator.clipboard.writeText(url)
                            alert('URL kopiert!')
                          }}>
                            URL kopieren
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
