import { useState, useEffect, useMemo } from 'react'
import { Search, Download, ClipboardList, Users, CalendarDays, Hash } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { api } from '../api'

export default function TabProtokolle() {
  const [history, setHistory] = useState([])
  const [stats, setStats] = useState({ total_year: 0, total_today: 0, per_customer: [], per_worker: [] })
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [kundeFilter, setKundeFilter] = useState('')
  const [mitarbeiterFilter, setMitarbeiterFilter] = useState('')

  useEffect(() => {
    setLoading(true)
    Promise.all([api.getHistoryAll(), api.getStats()])
      .then(([h, s]) => {
        setHistory(h)
        setStats(s)
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const kundenList = useMemo(
    () => [...new Set(history.map((r) => r.kunde).filter(Boolean))].sort(),
    [history]
  )

  const mitarbeiterList = useMemo(
    () => [...new Set(history.map((r) => r.mitarbeiter).filter(Boolean))].sort(),
    [history]
  )

  const filtered = useMemo(() => {
    const q = search.toLowerCase()
    return history.filter((r) => {
      if (kundeFilter && r.kunde !== kundeFilter) return false
      if (mitarbeiterFilter && r.mitarbeiter !== mitarbeiterFilter) return false
      if (q) {
        const hay = [r.datum, r.kunde, r.belegenheit, r.aufgabe, r.mitarbeiter, r.status, r.notiz, r.kategorie, r.stadtteil]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [history, search, kundeFilter, mitarbeiterFilter])

  const chartData = useMemo(() => {
    if (!stats.per_customer || stats.per_customer.length === 0) return []
    return stats.per_customer.map((c) => ({
      name: c.kunde || c.name || c[0] || 'Unbekannt',
      count: c.count || c.anzahl || c[1] || 0,
    }))
  }, [stats.per_customer])

  function exportCSV() {
    const headers = ['Datum', 'Kunde', 'Belegenheit', 'Aufgabe', 'Mitarbeiter', 'Status', 'Notiz']
    const rows = filtered.map((r) => [
      r.datum || '',
      r.kunde || '',
      r.belegenheit || '',
      r.aufgabe || '',
      r.mitarbeiter || '',
      r.status || '',
      (r.notiz || '').replace(/"/g, '""'),
    ])
    const csv = [headers.join(';'), ...rows.map((r) => r.map((c) => `"${c}"`).join(';'))].join('\n')
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `arbeitsprotokolle_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading) {
    return (
      <div className="empty-state">
        <div className="spinner" />
        <p style={{ marginTop: 12 }}>Lade Protokolle...</p>
      </div>
    )
  }

  return (
    <div>
      {/* Metric Cards */}
      <div className="metrics-grid">
        <div className="metric-card">
          <div className="metric-value green">{stats.total_today ?? 0}</div>
          <div className="metric-label">Heute</div>
        </div>
        <div className="metric-card">
          <div className="metric-value indigo">{stats.total_year ?? 0}</div>
          <div className="metric-label">Dieses Jahr</div>
        </div>
        <div className="metric-card">
          <div className="metric-value orange">{history.length}</div>
          <div className="metric-label">Gesamt</div>
        </div>
        <div className="metric-card">
          <div className="metric-value green">{mitarbeiterList.length}</div>
          <div className="metric-label">Mitarbeiter</div>
        </div>
      </div>

      {/* Chart */}
      {chartData.length > 0 && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-header">
            <ClipboardList size={16} /> Arbeiten pro Kunde
          </div>
          <ResponsiveContainer width="100%" height={Math.max(200, chartData.length * 36)}>
            <BarChart data={chartData} layout="vertical" margin={{ left: 20, right: 20, top: 5, bottom: 5 }}>
              <XAxis type="number" tick={{ fill: '#64748b', fontSize: 12 }} axisLine={false} tickLine={false} />
              <YAxis
                type="category"
                dataKey="name"
                width={140}
                tick={{ fill: '#e2e8f0', fontSize: 12 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  background: '#1e293b',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: 8,
                  fontSize: 13,
                  color: '#e2e8f0',
                }}
              />
              <Bar dataKey="count" name="Arbeiten" radius={[0, 6, 6, 0]} barSize={22}>
                {chartData.map((_, i) => (
                  <Cell key={i} fill="#10b981" />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Filters */}
      <div className="card">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', marginBottom: 16 }}>
          <div className="search-wrapper" style={{ marginBottom: 0, flex: '1 1 220px' }}>
            <Search size={14} />
            <input
              className="search-input"
              placeholder="Suche in Protokollen..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select
            className="form-select"
            style={{ maxWidth: 200 }}
            value={kundeFilter}
            onChange={(e) => setKundeFilter(e.target.value)}
          >
            <option value="">Alle Kunden</option>
            {kundenList.map((k) => (
              <option key={k} value={k}>{k}</option>
            ))}
          </select>
          <select
            className="form-select"
            style={{ maxWidth: 200 }}
            value={mitarbeiterFilter}
            onChange={(e) => setMitarbeiterFilter(e.target.value)}
          >
            <option value="">Alle Mitarbeiter</option>
            {mitarbeiterList.map((m) => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
          <button className="btn btn-primary" onClick={exportCSV}>
            <Download size={14} /> CSV Export
          </button>
        </div>

        <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>
          {filtered.length} Eintr{filtered.length === 1 ? 'ag' : 'age'} gefunden
        </div>

        <div className="data-table-wrapper" style={{ maxHeight: 520 }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Datum</th>
                <th>Kunde</th>
                <th>Belegenheit</th>
                <th>Aufgabe</th>
                <th>Mitarbeiter</th>
                <th>Status</th>
                <th>Notiz</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: 32 }}>
                    Keine Eintr\u00e4ge gefunden
                  </td>
                </tr>
              ) : (
                filtered.map((r) => (
                  <tr key={r.id}>
                    <td>{r.datum || '–'}</td>
                    <td>{r.kunde || '–'}</td>
                    <td>{r.belegenheit || '–'}</td>
                    <td>{r.aufgabe || '–'}</td>
                    <td>{r.mitarbeiter || '–'}</td>
                    <td>
                      <span
                        className={`badge ${
                          r.status === 'erledigt'
                            ? 'badge-success'
                            : r.status === 'offen'
                            ? 'badge-warning'
                            : 'badge-info'
                        }`}
                      >
                        {r.status || '–'}
                      </span>
                    </td>
                    <td title={r.notiz || ''}>{r.notiz || '–'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
