import { useState, useEffect, useMemo, useCallback } from 'react'
import { Search, Download, Save, RotateCcw, Trash2, Database, Edit3, Eye } from 'lucide-react'
import { api } from '../api'

const EDIT_TABLES = [
  { key: 'kunden', label: 'Kunden' },
  { key: 'liegenschaften', label: 'Liegenschaften' },
  { key: 'leistungen', label: 'Leistungen' },
  { key: 'kontakte', label: 'Kontakte' },
]

const EXPLORER_TABLES = [
  { key: 'kunden', label: 'Kunden' },
  { key: 'liegenschaften', label: 'Liegenschaften' },
  { key: 'leistungen', label: 'Leistungen' },
  { key: 'kontakte', label: 'Kontakte' },
  { key: 'arbeitsprotokolle', label: 'Arbeitsprotokolle' },
  { key: 'mitarbeiter_profile', label: 'Mitarbeiter' },
  { key: 'mail_vorlagen', label: 'Mail-Vorlagen' },
  { key: 'mail_historie', label: 'Mail-Historie' },
]

// ─── Bearbeiten View ───
function BearbeitenView() {
  const [activeTable, setActiveTable] = useState('kunden')
  const [rows, setRows] = useState([])
  const [original, setOriginal] = useState([])
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState(null)

  const fetchTable = useCallback((table) => {
    setLoading(true)
    setMessage(null)
    api
      .getRawTable(table)
      .then((data) => {
        const arr = Array.isArray(data) ? data : data.rows || data.data || []
        setRows(JSON.parse(JSON.stringify(arr)))
        setOriginal(JSON.parse(JSON.stringify(arr)))
      })
      .catch((err) => {
        setMessage({ type: 'error', text: `Fehler beim Laden: ${err.message}` })
        setRows([])
        setOriginal([])
      })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    fetchTable(activeTable)
  }, [activeTable, fetchTable])

  const columns = useMemo(() => {
    if (rows.length === 0) return []
    return Object.keys(rows[0])
  }, [rows])

  function handleCellChange(rowIdx, col, value) {
    setRows((prev) => {
      const next = [...prev]
      next[rowIdx] = { ...next[rowIdx], [col]: value }
      return next
    })
  }

  function handleReset() {
    setRows(JSON.parse(JSON.stringify(original)))
    setMessage(null)
  }

  async function handleSave() {
    setSaving(true)
    setMessage(null)
    let errors = 0
    let saved = 0

    for (let i = 0; i < rows.length; i++) {
      const row = rows[i]
      const orig = original.find((o) => o.id === row.id)
      if (!orig) continue

      const changed = columns.some((c) => String(row[c] ?? '') !== String(orig[c] ?? ''))
      if (!changed) continue

      try {
        const updates = {}
        columns.forEach((c) => {
          if (c !== 'id') updates[c] = row[c]
        })
        await api.updateRow(activeTable, row.id, updates)
        saved++
      } catch {
        errors++
      }
    }

    if (errors > 0) {
      setMessage({ type: 'error', text: `${errors} Fehler beim Speichern. ${saved} gespeichert.` })
    } else if (saved > 0) {
      setMessage({ type: 'success', text: `${saved} Zeile(n) gespeichert.` })
      fetchTable(activeTable)
    } else {
      setMessage({ type: 'info', text: 'Keine Änderungen vorhanden.' })
    }
    setSaving(false)
  }

  async function handleDeleteRow(row) {
    if (!window.confirm(`Zeile mit ID ${row.id} wirklich löschen?`)) return
    try {
      await api.deleteRow(activeTable, row.id)
      setMessage({ type: 'success', text: `Zeile ${row.id} gelöscht.` })
      fetchTable(activeTable)
    } catch (err) {
      setMessage({ type: 'error', text: `Löschen fehlgeschlagen: ${err.message}` })
    }
  }

  const hasChanges = useMemo(() => {
    return JSON.stringify(rows) !== JSON.stringify(original)
  }, [rows, original])

  return (
    <div>
      {/* Table selector pills */}
      <div className="pill-group">
        {EDIT_TABLES.map((t) => (
          <button
            key={t.key}
            className={`pill${activeTable === t.key ? ' active' : ''}`}
            onClick={() => setActiveTable(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {message && (
        <div className={`alert alert-${message.type}`} style={{ marginBottom: 12 }}>
          {message.text}
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        <button className="btn btn-primary" onClick={handleSave} disabled={saving || !hasChanges}>
          <Save size={14} /> {saving ? 'Speichert...' : 'Speichern'}
        </button>
        <button className="btn btn-secondary" onClick={handleReset} disabled={!hasChanges}>
          <RotateCcw size={14} /> Zurücksetzen
        </button>
      </div>

      {loading ? (
        <div className="empty-state">
          <div className="spinner" />
          <p style={{ marginTop: 12 }}>Lade Tabelle...</p>
        </div>
      ) : rows.length === 0 ? (
        <div className="empty-state">Keine Daten in Tabelle "{activeTable}"</div>
      ) : (
        <div className="data-table-wrapper" style={{ maxHeight: 560 }}>
          <table className="data-table">
            <thead>
              <tr>
                {columns.map((c) => (
                  <th key={c}>{c}</th>
                ))}
                <th style={{ width: 50 }}>Aktion</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={row.id ?? ri}>
                  {columns.map((c) => (
                    <td key={c}>
                      {c === 'id' ? (
                        <span style={{ color: 'var(--text-muted)' }}>{row[c]}</span>
                      ) : (
                        <input
                          value={row[c] ?? ''}
                          onChange={(e) => handleCellChange(ri, c, e.target.value)}
                        />
                      )}
                    </td>
                  ))}
                  <td>
                    <button
                      className="btn btn-danger btn-sm"
                      onClick={() => handleDeleteRow(row)}
                      title="Zeile löschen"
                      style={{ padding: '4px 8px' }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ─── Explorer View ───
function ExplorerView() {
  const [activeTable, setActiveTable] = useState('kunden')
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')

  useEffect(() => {
    setLoading(true)
    setSearch('')
    api
      .getRawTable(activeTable)
      .then((data) => {
        const arr = Array.isArray(data) ? data : data.rows || data.data || []
        setRows(arr)
      })
      .catch(() => setRows([]))
      .finally(() => setLoading(false))
  }, [activeTable])

  const columns = useMemo(() => {
    if (rows.length === 0) return []
    return Object.keys(rows[0])
  }, [rows])

  const filtered = useMemo(() => {
    if (!search) return rows
    const q = search.toLowerCase()
    return rows.filter((r) =>
      Object.values(r).some((v) => String(v ?? '').toLowerCase().includes(q))
    )
  }, [rows, search])

  function exportCSV() {
    if (columns.length === 0) return
    const header = columns.join(';')
    const body = filtered
      .map((r) => columns.map((c) => `"${String(r[c] ?? '').replace(/"/g, '""')}"`).join(';'))
      .join('\n')
    const csv = header + '\n' + body
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${activeTable}_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', marginBottom: 16 }}>
        <select
          className="form-select"
          style={{ maxWidth: 220 }}
          value={activeTable}
          onChange={(e) => setActiveTable(e.target.value)}
        >
          {EXPLORER_TABLES.map((t) => (
            <option key={t.key} value={t.key}>{t.label}</option>
          ))}
        </select>

        <div className="search-wrapper" style={{ marginBottom: 0, flex: '1 1 220px' }}>
          <Search size={14} />
          <input
            className="search-input"
            placeholder="Tabelle durchsuchen..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <button className="btn btn-primary" onClick={exportCSV} disabled={filtered.length === 0}>
          <Download size={14} /> CSV Export
        </button>
      </div>

      <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>
        {filtered.length} von {rows.length} Eintr{rows.length === 1 ? 'ag' : 'agen'}
      </div>

      {loading ? (
        <div className="empty-state">
          <div className="spinner" />
          <p style={{ marginTop: 12 }}>Lade Tabelle...</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">Keine Daten gefunden</div>
      ) : (
        <div className="data-table-wrapper" style={{ maxHeight: 560 }}>
          <table className="data-table">
            <thead>
              <tr>
                {columns.map((c) => (
                  <th key={c}>{c}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((row, ri) => (
                <tr key={row.id ?? ri}>
                  {columns.map((c) => (
                    <td key={c}>{row[c] ?? '–'}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ─── Main TabDatenbank ───
export default function TabDatenbank() {
  const [view, setView] = useState('bearbeiten')

  return (
    <div>
      <div className="pill-group" style={{ marginBottom: 20 }}>
        <button
          className={`pill${view === 'bearbeiten' ? ' active' : ''}`}
          onClick={() => setView('bearbeiten')}
        >
          <Edit3 size={13} style={{ marginRight: 4, verticalAlign: 'middle' }} />
          Bearbeiten
        </button>
        <button
          className={`pill${view === 'explorer' ? ' active' : ''}`}
          onClick={() => setView('explorer')}
        >
          <Eye size={13} style={{ marginRight: 4, verticalAlign: 'middle' }} />
          Explorer
        </button>
      </div>

      <div className="card">
        {view === 'bearbeiten' ? <BearbeitenView /> : <ExplorerView />}
      </div>
    </div>
  )
}
