import { useState, useEffect } from 'react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line, PieChart, Pie, Cell } from 'recharts'
import { TrendingUp, Users, MapPin, ClipboardCheck, Filter, Download, AlertTriangle, CheckCircle } from 'lucide-react'

const COLORS = ['#10b981', '#3b82f6', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#6366f1', '#84cc16']
const BASE = `${window.location.origin}/api`

export default function TabControlling() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [filters, setFilters] = useState({ von: '', bis: '', kunde_id: 0, mitarbeiter: '', kategorie: '' })
  const [activeFilters, setActiveFilters] = useState({})
  const [showDetails, setShowDetails] = useState(false)

  const loadData = async (f = activeFilters) => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (f.von) params.set('von', f.von)
      if (f.bis) params.set('bis', f.bis)
      if (f.kunde_id) params.set('kunde_id', f.kunde_id)
      if (f.mitarbeiter) params.set('mitarbeiter', f.mitarbeiter)
      if (f.kategorie) params.set('kategorie', f.kategorie)
      const res = await fetch(`${BASE}/controlling?${params}`, {
        headers: { 'Authorization': `Bearer ${sessionStorage.getItem('dashboard_token')}` }
      })
      setData(await res.json())
    } catch (e) {
      console.error('Controlling error:', e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadData({}) }, [])

  const applyFilters = () => {
    setActiveFilters({ ...filters })
    loadData(filters)
  }

  const resetFilters = () => {
    const empty = { von: '', bis: '', kunde_id: 0, mitarbeiter: '', kategorie: '' }
    setFilters(empty)
    setActiveFilters(empty)
    loadData(empty)
  }

  const exportCSV = () => {
    if (!data?.details) return
    const headers = ['Datum', 'Mitarbeiter', 'Kunde', 'Belegenheit', 'Stadtteil', 'Kategorie', 'Aufgabe', 'Status']
    const rows = data.details.map(r => [
      (r.datum || '').substring(0, 16), r.mitarbeiter, r.kunde, r.belegenheit, r.stadtteil, r.kategorie, r.aufgabe, r.status
    ])
    const csv = [headers, ...rows].map(r => r.map(c => `"${(c || '').replace(/"/g, '""')}"`).join(';')).join('\n')
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `controlling_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
  }

  if (loading && !data) {
    return <div style={{ color: '#9ca3af', padding: 40, textAlign: 'center' }}>Controlling wird geladen...</div>
  }

  const kpis = data?.kpis || {}
  const selectStyle = {
    padding: '6px 10px', borderRadius: 6, border: '1px solid #374151',
    background: '#111827', color: '#e5e7eb', fontSize: 13, minWidth: 140,
  }

  return (
    <div style={{ maxWidth: 1200, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2 style={{ color: '#e5e7eb', fontSize: 20, fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
          <TrendingUp size={22} /> Controlling
        </h2>
        <button onClick={exportCSV} style={{
          display: 'flex', alignItems: 'center', gap: 6, padding: '6px 14px', borderRadius: 6,
          background: '#374151', color: '#e5e7eb', border: '1px solid #4b5563', cursor: 'pointer', fontSize: 13,
        }}>
          <Download size={14} /> CSV Export
        </button>
      </div>

      {/* Filter */}
      <div style={{
        background: '#1f2937', borderRadius: 8, padding: 16, marginBottom: 16,
        border: '1px solid #374151',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#9ca3af', fontSize: 13, marginBottom: 10 }}>
          <Filter size={14} /> Filter
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'flex-end' }}>
          <div>
            <div style={{ color: '#6b7280', fontSize: 11, marginBottom: 3 }}>Von</div>
            <input type="date" value={filters.von} onChange={e => setFilters({ ...filters, von: e.target.value })}
              style={selectStyle} />
          </div>
          <div>
            <div style={{ color: '#6b7280', fontSize: 11, marginBottom: 3 }}>Bis</div>
            <input type="date" value={filters.bis} onChange={e => setFilters({ ...filters, bis: e.target.value })}
              style={selectStyle} />
          </div>
          <div>
            <div style={{ color: '#6b7280', fontSize: 11, marginBottom: 3 }}>Kunde</div>
            <select value={filters.kunde_id} onChange={e => setFilters({ ...filters, kunde_id: parseInt(e.target.value) || 0 })}
              style={selectStyle}>
              <option value="0">Alle Kunden</option>
              {(data?.filter_optionen?.kunden || []).map(k => (
                <option key={k.id} value={k.id}>{k.name}</option>
              ))}
            </select>
          </div>
          <div>
            <div style={{ color: '#6b7280', fontSize: 11, marginBottom: 3 }}>Mitarbeiter</div>
            <select value={filters.mitarbeiter} onChange={e => setFilters({ ...filters, mitarbeiter: e.target.value })}
              style={selectStyle}>
              <option value="">Alle</option>
              {(data?.filter_optionen?.mitarbeiter || []).map(m => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>
          <div>
            <div style={{ color: '#6b7280', fontSize: 11, marginBottom: 3 }}>Kategorie</div>
            <select value={filters.kategorie} onChange={e => setFilters({ ...filters, kategorie: e.target.value })}
              style={selectStyle}>
              <option value="">Alle</option>
              {(data?.filter_optionen?.kategorien || []).map(k => (
                <option key={k} value={k}>{k}</option>
              ))}
            </select>
          </div>
          <button onClick={applyFilters} style={{
            padding: '7px 18px', borderRadius: 6, border: 'none',
            background: '#10b981', color: '#fff', cursor: 'pointer', fontWeight: 600, fontSize: 13,
          }}>Anwenden</button>
          <button onClick={resetFilters} style={{
            padding: '7px 14px', borderRadius: 6, border: '1px solid #4b5563',
            background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 13,
          }}>Zurücksetzen</button>
        </div>
      </div>

      {/* KPI Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 16 }}>
        <KPICard icon={ClipboardCheck} label="Erledigte Aufgaben" value={kpis.erledigte_aufgaben}
          sub={`von ${kpis.soll_aufgaben} geplant`} color="#10b981" />
        <KPICard icon={CheckCircle} label="Erfüllungsquote" value={`${kpis.erfuellungsquote}%`}
          sub="Ist / Soll" color={kpis.erfuellungsquote > 50 ? '#10b981' : kpis.erfuellungsquote > 20 ? '#f59e0b' : '#ef4444'} />
        <KPICard icon={MapPin} label="Besuchte Objekte" value={`${kpis.besuchte_liegenschaften} / ${kpis.total_liegenschaften}`}
          sub={`${kpis.besuchsquote}% Abdeckung`} color="#3b82f6" />
        <KPICard icon={Users} label="Aktive Mitarbeiter" value={kpis.aktive_mitarbeiter}
          sub="im Zeitraum" color="#8b5cf6" />
      </div>

      {/* Charts Row 1 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        {/* Pro Kunde */}
        <ChartCard title="Aufgaben pro Kunde">
          {(data?.pro_kunde || []).length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={(data?.pro_kunde || []).slice(0, 10)} layout="vertical" margin={{ left: 10, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis type="number" tick={{ fill: '#9ca3af', fontSize: 11 }} />
                <YAxis type="category" dataKey="kunde" width={140} tick={{ fill: '#e5e7eb', fontSize: 11 }} />
                <Tooltip contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: 6, color: '#e5e7eb' }} />
                <Bar dataKey="count" fill="#10b981" radius={[0, 4, 4, 0]} name="Aufgaben" />
              </BarChart>
            </ResponsiveContainer>
          ) : <NoData />}
        </ChartCard>

        {/* Pro Mitarbeiter */}
        <ChartCard title="Aufgaben pro Mitarbeiter">
          {(data?.pro_mitarbeiter || []).length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={data?.pro_mitarbeiter || []} margin={{ left: 10, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="mitarbeiter" tick={{ fill: '#e5e7eb', fontSize: 11 }} />
                <YAxis tick={{ fill: '#9ca3af', fontSize: 11 }} />
                <Tooltip contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: 6, color: '#e5e7eb' }} />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} name="Aufgaben" />
              </BarChart>
            </ResponsiveContainer>
          ) : <NoData />}
        </ChartCard>
      </div>

      {/* Charts Row 2 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        {/* Zeitverlauf */}
        <ChartCard title="Zeitverlauf (Aufgaben pro Tag)">
          {(data?.zeitverlauf || []).length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={data?.zeitverlauf || []} margin={{ left: 10, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="datum" tick={{ fill: '#9ca3af', fontSize: 10 }}
                  tickFormatter={d => d ? d.substring(5) : ''} />
                <YAxis tick={{ fill: '#9ca3af', fontSize: 11 }} />
                <Tooltip contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: 6, color: '#e5e7eb' }}
                  labelFormatter={l => `Datum: ${l}`} />
                <Line type="monotone" dataKey="count" stroke="#10b981" strokeWidth={2}
                  dot={{ fill: '#10b981', r: 4 }} name="Aufgaben" />
              </LineChart>
            </ResponsiveContainer>
          ) : <NoData />}
        </ChartCard>

        {/* Pro Kategorie (Pie) */}
        <ChartCard title="Verteilung nach Kategorie">
          {(data?.pro_kategorie || []).length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={(data?.pro_kategorie || []).slice(0, 8)} dataKey="count" nameKey="kategorie"
                  cx="50%" cy="50%" outerRadius={90} label={({ kategorie, percent }) =>
                    `${(kategorie || '').substring(0, 15)} ${(percent * 100).toFixed(0)}%`
                  } labelLine={false}
                  style={{ fontSize: 10, fill: '#e5e7eb' }}>
                  {(data?.pro_kategorie || []).slice(0, 8).map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: 6, color: '#e5e7eb' }} />
              </PieChart>
            </ResponsiveContainer>
          ) : <NoData />}
        </ChartCard>
      </div>

      {/* Nicht besuchte Liegenschaften */}
      <ChartCard title={`Nicht besuchte Liegenschaften (${(data?.nicht_besucht || []).length})`} icon={AlertTriangle}>
        {(data?.nicht_besucht || []).length > 0 ? (
          <div style={{ maxHeight: 300, overflowY: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #374151', position: 'sticky', top: 0, background: '#1f2937' }}>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Kunde</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Belegenheit</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Stadtteil</th>
                  <th style={{ textAlign: 'right', padding: '6px 8px', color: '#9ca3af' }}>Soll-Aufgaben</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Letzter Besuch</th>
                </tr>
              </thead>
              <tbody>
                {(data?.nicht_besucht || []).map((r, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid #111827' }}>
                    <td style={{ padding: '5px 8px', color: '#e5e7eb' }}>{r.kunde}</td>
                    <td style={{ padding: '5px 8px', color: '#9ca3af', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.belegenheit}</td>
                    <td style={{ padding: '5px 8px', color: '#6b7280' }}>{r.stadtteil}</td>
                    <td style={{ padding: '5px 8px', color: '#f59e0b', textAlign: 'right', fontWeight: 600 }}>{r.soll_aufgaben}</td>
                    <td style={{ padding: '5px 8px', color: '#6b7280', fontSize: 11 }}>
                      {r.letzter_besuch ? r.letzter_besuch.substring(0, 10) : <span style={{ color: '#ef4444' }}>Nie</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ color: '#22c55e', fontSize: 13, padding: 12 }}>Alle Liegenschaften wurden im Zeitraum besucht!</div>
        )}
      </ChartCard>

      {/* Detail-Tabelle */}
      <ChartCard title={`Einzelaufstellungen (${(data?.details || []).length})`}>
        <div style={{ marginBottom: 8 }}>
          <button onClick={() => setShowDetails(!showDetails)} style={{
            padding: '5px 14px', borderRadius: 5, border: '1px solid #4b5563',
            background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 12,
          }}>{showDetails ? 'Ausblenden' : 'Alle Einträge anzeigen'}</button>
        </div>
        {showDetails && (
          <div style={{ maxHeight: 400, overflowY: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #374151', position: 'sticky', top: 0, background: '#1f2937' }}>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Datum</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Mitarbeiter</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Kunde</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Belegenheit</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Kategorie</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Aufgabe</th>
                </tr>
              </thead>
              <tbody>
                {(data?.details || []).map((r, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid #111827' }}>
                    <td style={{ padding: '4px 8px', color: '#6b7280', whiteSpace: 'nowrap' }}>{(r.datum || '').substring(0, 10)}</td>
                    <td style={{ padding: '4px 8px', color: '#e5e7eb' }}>{r.mitarbeiter}</td>
                    <td style={{ padding: '4px 8px', color: '#9ca3af' }}>{r.kunde}</td>
                    <td style={{ padding: '4px 8px', color: '#9ca3af', maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.belegenheit}</td>
                    <td style={{ padding: '4px 8px', color: '#8b5cf6' }}>{r.kategorie}</td>
                    <td style={{ padding: '4px 8px', color: '#e5e7eb' }}>{r.aufgabe}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </ChartCard>
    </div>
  )
}

function KPICard({ icon: Icon, label, value, sub, color }) {
  return (
    <div style={{
      background: '#1f2937', borderRadius: 8, padding: 16,
      border: '1px solid #374151',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
        <Icon size={16} color={color} />
        <span style={{ color: '#9ca3af', fontSize: 12 }}>{label}</span>
      </div>
      <div style={{ color, fontSize: 28, fontWeight: 700 }}>{value}</div>
      <div style={{ color: '#6b7280', fontSize: 11, marginTop: 2 }}>{sub}</div>
    </div>
  )
}

function ChartCard({ title, icon: Icon, children }) {
  return (
    <div style={{
      background: '#1f2937', borderRadius: 8, border: '1px solid #374151',
      marginBottom: 16, overflow: 'hidden',
    }}>
      <div style={{
        padding: '12px 16px', borderBottom: '1px solid #374151',
        color: '#e5e7eb', fontWeight: 600, fontSize: 14,
        display: 'flex', alignItems: 'center', gap: 8,
      }}>
        {Icon && <Icon size={16} color="#f59e0b" />}
        {title}
      </div>
      <div style={{ padding: 16 }}>{children}</div>
    </div>
  )
}

function NoData() {
  return <div style={{ color: '#6b7280', fontSize: 13, padding: 20, textAlign: 'center' }}>Keine Daten im gewählten Zeitraum</div>
}
