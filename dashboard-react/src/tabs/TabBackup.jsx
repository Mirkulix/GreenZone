import { useState, useEffect, useCallback } from 'react'
import { api } from '../api'

const SUB_TABS = ['Erstellen', 'Verwalten', 'DB-Status']

export default function TabBackup() {
  const [sub, setSub] = useState('Erstellen')

  return (
    <div>
      <div className="pill-group">
        {SUB_TABS.map(t => (
          <button key={t} className={`pill${sub === t ? ' active' : ''}`} onClick={() => setSub(t)}>
            {t}
          </button>
        ))}
      </div>

      {sub === 'Erstellen' && <SubErstellen />}
      {sub === 'Verwalten' && <SubVerwalten />}
      {sub === 'DB-Status' && <SubDbStatus />}
    </div>
  )
}

/* ── Erstellen ───────────────────────────────────────── */
function SubErstellen() {
  const [includePhotos, setIncludePhotos] = useState(false)
  const [note, setNote] = useState('')
  const [creating, setCreating] = useState(false)
  const [alert, setAlert] = useState(null)

  const create = async () => {
    setCreating(true)
    setAlert(null)
    try {
      const r = await api.createBackup(includePhotos, note)
      setAlert({ type: 'success', msg: r.message || `Backup erstellt: ${r.filename || 'OK'}` })
      setNote('')
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    } finally {
      setCreating(false)
    }
  }

  return (
    <div>
      {alert && <div className={`alert ${alert.type === 'success' ? 'alert-success' : 'alert-error'}`}>{alert.msg}</div>}

      <div className="card">
        <h3>Neues Backup erstellen</h3>

        <div className="form-group">
          <label className="form-checkbox">
            <input type="checkbox" checked={includePhotos} onChange={e => setIncludePhotos(e.target.checked)} />
            Fotos einschließen
          </label>
        </div>

        <div className="form-group">
          <label className="form-label">Notiz</label>
          <input className="form-input" value={note} onChange={e => setNote(e.target.value)} placeholder="Optionale Notiz zum Backup..." />
        </div>

        <button className="btn btn-primary" onClick={create} disabled={creating}>
          {creating ? 'Erstelle Backup...' : 'Backup erstellen'}
        </button>
      </div>
    </div>
  )
}

/* ── Verwalten ───────────────────────────────────────── */
function SubVerwalten() {
  const [backups, setBackups] = useState([])
  const [expanded, setExpanded] = useState(null)
  const [alert, setAlert] = useState(null)
  const [verifying, setVerifying] = useState(null)

  const load = useCallback(() => {
    api.listBackups()
      .then(data => setBackups(Array.isArray(data) ? data : data.backups || []))
      .catch(e => setAlert({ type: 'error', msg: e.message }))
  }, [])

  useEffect(() => { load() }, [load])

  const toggle = (i) => setExpanded(prev => prev === i ? null : i)

  const verify = async (filename) => {
    setVerifying(filename)
    setAlert(null)
    try {
      const r = await api.verifyBackup(filename)
      setAlert({ type: 'success', msg: r.message || `Backup "${filename}" ist gültig.` })
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    } finally {
      setVerifying(null)
    }
  }

  const remove = async (filename) => {
    if (!window.confirm(`Backup "${filename}" wirklich löschen?`)) return
    setAlert(null)
    try {
      await api.deleteBackup(filename)
      setAlert({ type: 'success', msg: 'Backup gelöscht!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const restore = () => {
    window.alert('Wiederherstellung ist noch nicht implementiert.')
  }

  return (
    <div>
      {alert && <div className={`alert ${alert.type === 'success' ? 'alert-success' : 'alert-error'}`}>{alert.msg}</div>}

      {backups.length === 0 && <p style={{ textAlign: 'center', opacity: 0.6 }}>Keine Backups vorhanden</p>}

      {backups.map((b, i) => (
        <div key={b.filename || i} className={`card expandable${expanded === i ? ' open' : ''}`}>
          <div className="expandable-header" onClick={() => toggle(i)}>
            <span><strong>{b.filename}</strong></span>
            <span>{b.datum || ''}</span>
          </div>
          {expanded === i && (
            <div className="expandable-body">
              <div className="metrics-grid">
                <div className="metric-card">
                  <div className="metric-value">{b.size_mb != null ? `${b.size_mb} MB` : '–'}</div>
                  <div className="metric-label">Größe</div>
                </div>
                <div className="metric-card">
                  <div className="metric-value">{b.foto_count != null ? b.foto_count : '–'}</div>
                  <div className="metric-label">Fotos</div>
                </div>
              </div>
              {b.note && <p><strong>Notiz:</strong> {b.note}</p>}
              <div className="form-row">
                <button className="btn btn-secondary" onClick={() => verify(b.filename)} disabled={verifying === b.filename}>
                  {verifying === b.filename ? 'Prüfe...' : 'Prüfen'}
                </button>
                <button className="btn btn-secondary" onClick={restore}>Wiederherstellen</button>
                <button className="btn btn-danger" onClick={() => remove(b.filename)}>Löschen</button>
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

/* ── DB-Status ───────────────────────────────────────── */
function SubDbStatus() {
  const [stats, setStats] = useState(null)
  const [alert, setAlert] = useState(null)

  useEffect(() => {
    api.getDbStats()
      .then(setStats)
      .catch(e => setAlert({ type: 'error', msg: e.message }))
  }, [])

  if (alert) return <div className="alert alert-error">{alert.msg}</div>
  if (!stats) return <p style={{ textAlign: 'center', opacity: 0.6 }}>Lade Datenbank-Status...</p>

  const tables = stats.tables || stats.tabellen || []

  return (
    <div>
      <div className="metrics-grid">
        <div className="metric-card">
          <div className="metric-value">{stats.db_size_mb != null ? `${stats.db_size_mb} MB` : stats.db_size || '–'}</div>
          <div className="metric-label">Datenbank-Größe</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{stats.foto_count != null ? stats.foto_count : stats.photo_count || '–'}</div>
          <div className="metric-label">Fotos</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{stats.foto_size_mb != null ? `${stats.foto_size_mb} MB` : stats.photo_size || '–'}</div>
          <div className="metric-label">Foto-Größe</div>
        </div>
      </div>

      {tables.length > 0 && (
        <>
          <h3>Tabellen</h3>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                <th style={{ textAlign: 'left', padding: '8px 12px', borderBottom: '2px solid var(--border, #ddd)' }}>Tabelle</th>
                <th style={{ textAlign: 'right', padding: '8px 12px', borderBottom: '2px solid var(--border, #ddd)' }}>Einträge</th>
              </tr>
            </thead>
            <tbody>
              {tables.map((t, i) => (
                <tr key={i}>
                  <td style={{ padding: '6px 12px', borderBottom: '1px solid var(--border, #eee)' }}>{t.name || t.table_name || t.tabelle}</td>
                  <td style={{ textAlign: 'right', padding: '6px 12px', borderBottom: '1px solid var(--border, #eee)' }}>{t.count != null ? t.count : t.row_count != null ? t.row_count : t.eintraege}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  )
}
