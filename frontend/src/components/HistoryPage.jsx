import { useState, useEffect } from 'react'

import { API_BASE, apiFetch } from '../config'

export default function HistoryPage({ property, propertyName }) {
  const [view, setView] = useState(property ? 'property' : 'all') // 'all' or 'property'
  const [history, setHistory] = useState([])
  const [allHistory, setAllHistory] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(false)

  // Fetch property-specific history
  useEffect(() => {
    if (property) {
      setLoading(true)
      apiFetch(`${API_BASE}/history/${property}`)
        .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
        .then(data => { setHistory(data); setLoading(false) })
        .catch(() => setLoading(false))
    }
  }, [property])

  // Fetch all history + stats
  useEffect(() => {
    apiFetch(`${API_BASE}/history_all`)
      .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
      .then(data => setAllHistory(data))
      .catch(() => {})

    apiFetch(`${API_BASE}/stats`)
      .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
      .then(data => setStats(data))
      .catch(() => {})
  }, [property]) // re-fetch after property change (in case they just submitted)

  const currentData = view === 'property' && property ? history : allHistory

  // Group by date
  const grouped = currentData.reduce((acc, entry) => {
    const raw = entry.datum || ''
    const date = raw.includes('T') ? raw.split('T')[0] : raw.split(' ')[0] || 'Unbekannt'
    if (!acc[date]) acc[date] = []
    acc[date].push(entry)
    return acc
  }, {})

  return (
    <div className="page-content">
      {/* View Toggle */}
      <div className="flex items-center gap-2 mb-5">
        <button
          className={`toggle-btn ${view === 'all' ? 'toggle-btn--active' : ''}`}
          onClick={() => setView('all')}
        >
          Alle Einträge
        </button>
        {property && (
          <button
            className={`toggle-btn ${view === 'property' ? 'toggle-btn--active' : ''}`}
            onClick={() => setView('property')}
          >
            {propertyName || 'Liegenschaft'}
          </button>
        )}
      </div>

      {/* Stats Cards */}
      {stats && view === 'all' && (
        <div className="grid grid-cols-2 gap-3 mb-6 animate-slideUp">
          <StatCard label="Heute" value={stats.total_today} color="emerald" />
          <StatCard label="Dieses Jahr" value={stats.total_year} color="indigo" />
          {stats.per_worker.slice(0, 2).map(w => (
            <StatCard key={w.mitarbeiter} label={w.mitarbeiter} value={w.count} color="slate" />
          ))}
        </div>
      )}

      {/* Customer breakdown */}
      {stats && view === 'all' && stats.per_customer.length > 0 && (
        <div className="mb-6">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3 pl-1">
            Pro Kunde
          </h3>
          <div className="flex flex-col gap-2">
            {stats.per_customer.map(c => (
              <div key={c.kunde} className="flex items-center gap-3 bg-white/[0.03] rounded-xl px-4 py-3 border border-white/5">
                <span className="text-sm text-slate-300 font-medium flex-1 truncate">{c.kunde}</span>
                <span className="text-sm font-bold text-emerald-400">{c.count}</span>
                <div className="w-20 h-1.5 bg-white/5 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-emerald-500/50 rounded-full"
                    style={{ width: `${Math.min((c.count / (stats.total_year || 1)) * 100, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* History Title */}
      <div className="flex items-center justify-between mb-4 pl-1">
        <h2 className="text-lg font-bold font-[Outfit] tracking-tight text-white">Protokoll</h2>
        <span className="text-xs bg-white/5 text-slate-400 px-3 py-1 rounded-full font-medium border border-white/5">
          {currentData.length} Einträge
        </span>
      </div>

      {/* Loading */}
      {loading && view === 'property' && (
        <div className="flex flex-col gap-3">
          {[1,2,3].map(i => (
            <div key={i} className="skeleton-card" style={{ animationDelay: `${i * 100}ms` }} />
          ))}
        </div>
      )}

      {/* Empty State */}
      {currentData.length === 0 && !loading && (
        <div className="empty-state">
          <div className="w-14 h-14 bg-white/5 rounded-full flex items-center justify-center mx-auto mb-3">
            <svg className="w-7 h-7 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <p className="text-slate-500 font-medium text-sm">Noch keine Einträge vorhanden.</p>
          <p className="text-slate-600 text-xs mt-1">Arbeiten werden hier dokumentiert sobald sie erfasst werden.</p>
        </div>
      )}

      {/* Grouped Entries */}
      {Object.entries(grouped).map(([date, entries]) => (
        <div key={date} className="mb-6 animate-slideUp">
          <div className="flex items-center gap-2 mb-3 pl-1">
            <span className="w-1.5 h-1.5 rounded-full bg-indigo-500" />
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              {formatDate(date)}
            </span>
            <span className="text-xs text-slate-600">{entries.length}</span>
          </div>

          <div className="flex flex-col gap-2">
            {entries.map((entry, i) => (
              <div key={entry.id || i} className="history-card">
                <div className="flex items-start gap-3">
                  {/* Status dot */}
                  <div className="w-2 h-2 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-semibold text-slate-200 leading-tight">{entry.aufgabe}</div>
                    {/* Show property + customer in "all" view */}
                    {view === 'all' && entry.belegenheit && (
                      <div className="flex flex-wrap gap-1.5 mt-1.5">
                        <span className="text-[10px] bg-indigo-500/10 text-indigo-300 px-2 py-0.5 rounded font-medium">
                          {entry.kunde}
                        </span>
                        <span className="text-[10px] bg-white/5 text-slate-400 px-2 py-0.5 rounded font-medium">
                          {entry.belegenheit}
                        </span>
                      </div>
                    )}
                    {entry.notiz && (
                      <div className="text-xs text-slate-500 mt-1 italic">{entry.notiz}</div>
                    )}
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="text-[11px] text-slate-500 font-medium">{entry.mitarbeiter}</div>
                    {entry.datum && (
                      <div className="text-[10px] text-slate-600 mt-0.5">{formatTime(entry.datum)}</div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

function StatCard({ label, value, color }) {
  const colors = {
    emerald: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400',
    indigo: 'bg-indigo-500/10 border-indigo-500/20 text-indigo-400',
    slate: 'bg-white/[0.03] border-white/5 text-slate-300',
  }
  return (
    <div className={`rounded-2xl border p-4 ${colors[color]}`}>
      <div className="text-2xl font-bold font-[Outfit]">{value}</div>
      <div className="text-[11px] text-slate-500 font-medium uppercase tracking-wider mt-1">{label}</div>
    </div>
  )
}

function formatDate(dateStr) {
  try {
    const d = new Date(dateStr)
    const today = new Date()
    const yesterday = new Date(today)
    yesterday.setDate(yesterday.getDate() - 1)
    if (d.toDateString() === today.toDateString()) return 'Heute'
    if (d.toDateString() === yesterday.toDateString()) return 'Gestern'
    return d.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' })
  } catch {
    return dateStr
  }
}

function formatTime(dateStr) {
  try {
    const parts = dateStr.split(' ')
    if (parts.length > 1) {
      return parts[1].slice(0, 5) // HH:MM
    }
    return ''
  } catch {
    return ''
  }
}
