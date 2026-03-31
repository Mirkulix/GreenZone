import { useState, useEffect, useMemo, useCallback } from 'react'
import { Search, Download, Save, RotateCcw, Trash2, Database, Edit3, Eye, Table2, CheckCircle, XCircle, AlertTriangle, Lock, Unlock, HardDrive, Info } from 'lucide-react'
import { api } from '../api'

const ALL_TABLES = [
  { key: 'kunden', label: 'Kunden', editable: true },
  { key: 'liegenschaften', label: 'Liegenschaften', editable: true },
  { key: 'leistungen', label: 'Leistungen', editable: true },
  { key: 'kontakte', label: 'Kontakte', editable: true },
  { key: 'arbeitsprotokolle', label: 'Arbeitsprotokolle', editable: false },
  { key: 'mitarbeiter_profile', label: 'Mitarbeiter', editable: false },
  { key: 'mail_vorlagen', label: 'Mail-Vorlagen', editable: false },
  { key: 'mail_historie', label: 'Mail-Historie', editable: false },
  { key: 'fotos', label: 'Fotos', editable: false },
  { key: 'dashboard_users', label: 'Dashboard-Benutzer', editable: false },
  { key: 'mobile_tokens', label: 'Mobile Tokens', editable: false },
]

const TYPE_COLORS = {
  INTEGER: '#3b82f6', REAL: '#8b5cf6', TEXT: '#10b981',
  BLOB: '#f59e0b', TIMESTAMP: '#ec4899', '': '#6b7280',
}

export default function TabDatenbank() {
  const [activeTable, setActiveTable] = useState('kunden')
  const [rows, setRows] = useState([])
  const [original, setOriginal] = useState([])
  const [columns, setColumns] = useState([])
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')
  const [editMode, setEditMode] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState(null)
  const [saveResults, setSaveResults] = useState([])
  const [showSchema, setShowSchema] = useState(false)
  const [schema, setSchema] = useState(null)
  const [schemaLoading, setSchemaLoading] = useState(false)

  const tableInfo = ALL_TABLES.find(t => t.key === activeTable)
  const canEdit = tableInfo?.editable || false

  const fetchTable = useCallback((table) => {
    setLoading(true)
    setMessage(null)
    setSaveResults([])
    api.getRawTable(table)
      .then(data => {
        const arr = data.rows || data.data || (Array.isArray(data) ? data : [])
        setRows(JSON.parse(JSON.stringify(arr)))
        setOriginal(JSON.parse(JSON.stringify(arr)))
        setColumns(data.columns || (arr.length > 0 ? Object.keys(arr[0]).map(k => ({ name: k, type: '' })) : []))
      })
      .catch(err => {
        setMessage({ type: 'error', text: `Fehler beim Laden: ${err.message}` })
        setRows([])
        setOriginal([])
        setColumns([])
      })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    setEditMode(false)
    setSearch('')
    setSaveResults([])
    setMessage(null)
    fetchTable(activeTable)
  }, [activeTable, fetchTable])

  const loadSchema = async () => {
    if (schema) { setShowSchema(!showSchema); return }
    setSchemaLoading(true)
    try {
      const data = await api.getDbSchema()
      setSchema(data)
      setShowSchema(true)
    } catch (e) {
      setMessage({ type: 'error', text: `Schema laden fehlgeschlagen: ${e.message}` })
    } finally {
      setSchemaLoading(false)
    }
  }

  const colNames = useMemo(() => columns.map(c => c.name), [columns])

  const filtered = useMemo(() => {
    if (!search) return rows
    const q = search.toLowerCase()
    return rows.filter(r => Object.values(r).some(v => String(v ?? '').toLowerCase().includes(q)))
  }, [rows, search])

  const hasChanges = useMemo(() => JSON.stringify(rows) !== JSON.stringify(original), [rows, original])

  function handleCellChange(rowIdx, col, value) {
    const realIdx = rows.indexOf(filtered[rowIdx])
    if (realIdx < 0) return
    setRows(prev => {
      const next = [...prev]
      next[realIdx] = { ...next[realIdx], [col]: value }
      return next
    })
  }

  function enterEditMode() {
    if (!canEdit) return
    if (window.confirm('Bearbeitungsmodus aktivieren?\n\nAchtung: Änderungen werden direkt in die Datenbank geschrieben.')) {
      setEditMode(true)
      setMessage({ type: 'info', text: 'Bearbeitungsmodus aktiv. Änderungen werden nach "Speichern" in die Datenbank geschrieben.' })
    }
  }

  function leaveEditMode() {
    if (hasChanges && !window.confirm('Ungespeicherte Änderungen verwerfen?')) return
    setEditMode(false)
    setRows(JSON.parse(JSON.stringify(original)))
    setSaveResults([])
    setMessage(null)
  }

  async function handleSave() {
    setSaving(true)
    setMessage(null)
    const results = []

    for (let i = 0; i < rows.length; i++) {
      const row = rows[i]
      const orig = original.find(o => o.id === row.id)
      if (!orig) continue
      const changed = colNames.some(c => String(row[c] ?? '') !== String(orig[c] ?? ''))
      if (!changed) continue

      const updates = {}
      colNames.forEach(c => { if (c !== 'id') updates[c] = row[c] })

      try {
        const res = await api.updateRow(activeTable, row.id, updates)
        results.push({
          id: row.id,
          ok: res.ok,
          verified: res.verified,
          mismatches: res.mismatches || [],
          db_path: res.db_path,
          storage: res.storage,
        })
      } catch (e) {
        results.push({ id: row.id, ok: false, error: e.message })
      }
    }

    setSaveResults(results)
    setSaving(false)

    const errors = results.filter(r => !r.ok)
    const unverified = results.filter(r => r.ok && !r.verified)
    const success = results.filter(r => r.ok && r.verified)

    if (results.length === 0) {
      setMessage({ type: 'info', text: 'Keine Änderungen vorhanden.' })
    } else if (errors.length > 0) {
      setMessage({ type: 'error', text: `${errors.length} Fehler, ${success.length} erfolgreich geschrieben.` })
    } else if (unverified.length > 0) {
      setMessage({ type: 'warning', text: `${success.length} verifiziert, ${unverified.length} mit Abweichungen. Prüfen Sie die Details unten.` })
    } else {
      setMessage({ type: 'success', text: `${success.length} Zeile(n) in Datenbank geschrieben und verifiziert.` })
      fetchTable(activeTable)
      setEditMode(false)
    }
  }

  async function handleDeleteRow(row) {
    if (!window.confirm(`Zeile ID ${row.id} wirklich löschen? Diese Aktion kann nicht rückgängig gemacht werden.`)) return
    try {
      await api.deleteRow(activeTable, row.id)
      setMessage({ type: 'success', text: `Zeile ${row.id} gelöscht.` })
      fetchTable(activeTable)
    } catch (err) {
      setMessage({ type: 'error', text: `Löschen fehlgeschlagen: ${err.message}` })
    }
  }

  function exportCSV() {
    if (colNames.length === 0) return
    const header = colNames.join(';')
    const body = filtered.map(r => colNames.map(c => `"${String(r[c] ?? '').replace(/"/g, '""')}"`).join(';')).join('\n')
    const blob = new Blob(['\uFEFF' + header + '\n' + body], { type: 'text/csv;charset=utf-8;' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${activeTable}_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
  }

  const msgColors = { success: ['#064e3b', '#6ee7b7'], error: ['#7f1d1d', '#fca5a5'], warning: ['#78350f', '#fbbf24'], info: ['#1e3a5f', '#93c5fd'] }

  return (
    <div>
      {/* Header: Tabelle + Modus */}
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', marginBottom: 16, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Database size={18} color="#10b981" />
          <select value={activeTable} onChange={e => setActiveTable(e.target.value)}
            style={{ padding: '7px 12px', borderRadius: 6, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', fontSize: 14 }}>
            {ALL_TABLES.map(t => (
              <option key={t.key} value={t.key}>{t.label} {t.editable ? '' : '(nur lesen)'}</option>
            ))}
          </select>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '5px 12px', borderRadius: 6,
          background: editMode ? '#7f1d1d' : '#1f2937', border: `1px solid ${editMode ? '#ef4444' : '#374151'}` }}>
          {editMode ? <Unlock size={14} color="#fca5a5" /> : <Lock size={14} color="#6b7280" />}
          <span style={{ color: editMode ? '#fca5a5' : '#6b7280', fontSize: 12, fontWeight: 600 }}>
            {editMode ? 'BEARBEITUNGSMODUS' : 'NUR LESEN'}
          </span>
        </div>

        <div style={{ flex: 1 }} />

        <div style={{ display: 'flex', alignItems: 'center', gap: 6, position: 'relative', flex: '0 1 220px' }}>
          <Search size={14} color="#6b7280" style={{ position: 'absolute', left: 10 }} />
          <input placeholder="Suchen..." value={search} onChange={e => setSearch(e.target.value)}
            style={{ width: '100%', padding: '7px 10px 7px 32px', borderRadius: 6, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', fontSize: 13 }} />
        </div>

        <button onClick={exportCSV} disabled={filtered.length === 0}
          style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '7px 12px', borderRadius: 6, border: '1px solid #4b5563', background: '#374151', color: '#e5e7eb', cursor: 'pointer', fontSize: 12 }}>
          <Download size={13} /> CSV
        </button>

        <button onClick={loadSchema}
          style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '7px 12px', borderRadius: 6, border: '1px solid #4b5563', background: '#374151', color: '#e5e7eb', cursor: 'pointer', fontSize: 12 }}>
          <Table2 size={13} /> {schemaLoading ? 'Lade...' : 'Schema'}
        </button>
      </div>

      {/* Schema Ansicht */}
      {showSchema && schema && (
        <div style={{ background: '#1f2937', borderRadius: 8, border: '1px solid #374151', padding: 16, marginBottom: 16 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 14, display: 'flex', alignItems: 'center', gap: 8 }}>
              <HardDrive size={16} /> Datenbankschema
            </div>
            <div style={{ color: '#6b7280', fontSize: 11 }}>
              {schema.db_path} ({schema.db_size_kb} KB)
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 12 }}>
            {Object.entries(schema.tables).map(([name, info]) => (
              <div key={name} style={{
                background: name === activeTable ? '#111827' : '#0f172a', borderRadius: 6,
                border: `1px solid ${name === activeTable ? '#10b981' : '#1e293b'}`, padding: 12,
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                  <span style={{ color: name === activeTable ? '#10b981' : '#e5e7eb', fontWeight: 600, fontSize: 13, fontFamily: 'monospace' }}>
                    {name}
                  </span>
                  <span style={{ color: '#6b7280', fontSize: 11 }}>{info.row_count} Zeilen</span>
                </div>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
                  <tbody>
                    {info.columns.map(col => (
                      <tr key={col.name} style={{ borderBottom: '1px solid #1e293b' }}>
                        <td style={{ padding: '3px 6px', color: col.pk ? '#f59e0b' : '#d1d5db', fontFamily: 'monospace' }}>
                          {col.pk ? '🔑 ' : ''}{col.name}
                        </td>
                        <td style={{ padding: '3px 6px' }}>
                          <span style={{
                            padding: '1px 6px', borderRadius: 3, fontSize: 10,
                            background: (TYPE_COLORS[col.type] || '#6b7280') + '22',
                            color: TYPE_COLORS[col.type] || '#6b7280',
                          }}>{col.type || 'ANY'}</span>
                        </td>
                        <td style={{ padding: '3px 6px', color: '#6b7280', fontSize: 10 }}>
                          {col.notnull ? 'NOT NULL' : ''} {col.default ? `= ${col.default}` : ''}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Message */}
      {message && (
        <div style={{
          padding: '10px 14px', borderRadius: 6, marginBottom: 12, fontSize: 13,
          background: (msgColors[message.type] || msgColors.info)[0],
          color: (msgColors[message.type] || msgColors.info)[1],
          display: 'flex', alignItems: 'center', gap: 8,
        }}>
          {message.type === 'success' && <CheckCircle size={16} />}
          {message.type === 'error' && <XCircle size={16} />}
          {message.type === 'warning' && <AlertTriangle size={16} />}
          {message.type === 'info' && <Info size={16} />}
          {message.text}
        </div>
      )}

      {/* Save Results (Verifikation) */}
      {saveResults.length > 0 && (
        <div style={{ background: '#1f2937', borderRadius: 8, border: '1px solid #374151', padding: 12, marginBottom: 12 }}>
          <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 13, marginBottom: 8 }}>
            Schreib-Verifikation
          </div>
          {saveResults.map((r, i) => (
            <div key={i} style={{
              display: 'flex', alignItems: 'center', gap: 8, padding: '6px 8px', marginBottom: 4,
              borderRadius: 4, background: '#111827', fontSize: 12,
            }}>
              {r.ok && r.verified ? (
                <CheckCircle size={14} color="#22c55e" />
              ) : r.ok ? (
                <AlertTriangle size={14} color="#f59e0b" />
              ) : (
                <XCircle size={14} color="#ef4444" />
              )}
              <span style={{ color: '#9ca3af' }}>ID {r.id}:</span>
              {r.ok && r.verified && (
                <span style={{ color: '#22c55e' }}>In Datenbank geschrieben und verifiziert</span>
              )}
              {r.ok && !r.verified && (
                <span style={{ color: '#f59e0b' }}>
                  Geschrieben, aber Abweichungen: {r.mismatches.map(m => `${m.field}: erwartet "${m.expected}", ist "${m.actual}"`).join(', ')}
                </span>
              )}
              {!r.ok && (
                <span style={{ color: '#ef4444' }}>Fehler: {r.error}</span>
              )}
              {r.storage && (
                <span style={{ color: '#6b7280', marginLeft: 'auto', fontSize: 10 }}>
                  {r.storage}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Action Buttons */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        {!editMode ? (
          canEdit && (
            <button onClick={enterEditMode}
              style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 16px', borderRadius: 6, border: '1px solid #f59e0b', background: '#1c1917', color: '#fbbf24', cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
              <Edit3 size={14} /> Bearbeitung aktivieren
            </button>
          )
        ) : (
          <>
            <button onClick={handleSave} disabled={saving || !hasChanges}
              style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 16px', borderRadius: 6, border: 'none', background: hasChanges ? '#10b981' : '#374151', color: '#fff', cursor: hasChanges ? 'pointer' : 'default', fontSize: 13, fontWeight: 600 }}>
              <Save size={14} /> {saving ? 'Schreibe in DB...' : 'In Datenbank speichern'}
            </button>
            <button onClick={() => { setRows(JSON.parse(JSON.stringify(original))); setSaveResults([]) }} disabled={!hasChanges}
              style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 14px', borderRadius: 6, border: '1px solid #4b5563', background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 13 }}>
              <RotateCcw size={14} /> Zurücksetzen
            </button>
            <button onClick={leaveEditMode}
              style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 14px', borderRadius: 6, border: '1px solid #4b5563', background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 13 }}>
              <Lock size={14} /> Bearbeitung beenden
            </button>
          </>
        )}

        <div style={{ flex: 1 }} />
        <span style={{ color: '#6b7280', fontSize: 12, alignSelf: 'center' }}>
          {filtered.length} von {rows.length} Einträgen
        </span>
      </div>

      {/* Tabelle */}
      {loading ? (
        <div style={{ color: '#9ca3af', padding: 40, textAlign: 'center' }}>Lade Tabelle...</div>
      ) : filtered.length === 0 ? (
        <div style={{ color: '#9ca3af', padding: 40, textAlign: 'center' }}>Keine Daten gefunden</div>
      ) : (
        <div style={{ maxHeight: 560, overflow: 'auto', borderRadius: 8, border: '1px solid #374151' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
            <thead>
              <tr style={{ position: 'sticky', top: 0, background: '#1f2937', zIndex: 1 }}>
                {colNames.map(c => {
                  const colInfo = columns.find(col => col.name === c)
                  return (
                    <th key={c} style={{ padding: '8px 10px', textAlign: 'left', borderBottom: '2px solid #374151', whiteSpace: 'nowrap' }}>
                      <div style={{ color: '#e5e7eb', fontSize: 12 }}>{c}</div>
                      {colInfo?.type && (
                        <div style={{ color: TYPE_COLORS[colInfo.type] || '#6b7280', fontSize: 9, marginTop: 2 }}>{colInfo.type}</div>
                      )}
                    </th>
                  )
                })}
                {editMode && <th style={{ width: 50, padding: '8px', borderBottom: '2px solid #374151' }} />}
              </tr>
            </thead>
            <tbody>
              {filtered.map((row, ri) => {
                const origRow = original.find(o => o.id === row.id)
                return (
                  <tr key={row.id ?? ri} style={{ borderBottom: '1px solid #111827' }}>
                    {colNames.map(c => {
                      const isChanged = editMode && origRow && String(row[c] ?? '') !== String(origRow[c] ?? '')
                      return (
                        <td key={c} style={{
                          padding: editMode ? '2px 4px' : '6px 10px',
                          background: isChanged ? '#422006' : 'transparent',
                        }}>
                          {editMode && c !== 'id' ? (
                            <input
                              value={row[c] ?? ''}
                              onChange={e => handleCellChange(ri, c, e.target.value)}
                              style={{
                                width: '100%', padding: '4px 6px', borderRadius: 4, boxSizing: 'border-box',
                                border: isChanged ? '1px solid #f59e0b' : '1px solid #374151',
                                background: '#111827', color: '#e5e7eb', fontSize: 12,
                              }}
                            />
                          ) : (
                            <span style={{ color: c === 'id' ? '#6b7280' : '#d1d5db' }}>
                              {row[c] ?? '–'}
                            </span>
                          )}
                        </td>
                      )
                    })}
                    {editMode && (
                      <td style={{ padding: '4px' }}>
                        <button onClick={() => handleDeleteRow(row)} title="Löschen"
                          style={{ padding: '4px 8px', borderRadius: 4, border: 'none', background: '#7f1d1d', color: '#fca5a5', cursor: 'pointer' }}>
                          <Trash2 size={12} />
                        </button>
                      </td>
                    )}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
