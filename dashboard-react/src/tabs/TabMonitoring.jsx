import { useState, useEffect, useRef } from 'react'
import {
  Activity, Server, Shield, AlertTriangle, Clock, Wifi, WifiOff,
  RefreshCw, ChevronDown, ChevronUp, Globe, Cpu, HardDrive, MemoryStick,
  ArrowUpDown, Users, Eye, Lock, Unlock, Smartphone, Check, X
} from 'lucide-react'
import { api } from '../api.js'
import { QRCodeSVG } from 'qrcode.react'

const STATUS_COLOR = { online: '#22c55e', offline: '#ef4444', unknown: '#eab308', degraded: '#f97316' }
const METHOD_COLOR = { GET: '#3b82f6', POST: '#22c55e', PUT: '#f59e0b', DELETE: '#ef4444', PATCH: '#8b5cf6' }

function Badge({ children, color = '#6b7280' }) {
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 4,
      fontSize: 11, fontWeight: 600, background: color + '22', color, border: `1px solid ${color}44`
    }}>{children}</span>
  )
}

function Card({ title, icon: Icon, children, actions }) {
  return (
    <div style={{
      background: '#1f2937', borderRadius: 8, border: '1px solid #374151',
      marginBottom: 16, overflow: 'hidden'
    }}>
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '12px 16px', borderBottom: '1px solid #374151'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#e5e7eb', fontWeight: 600, fontSize: 14 }}>
          {Icon && <Icon size={16} />}
          {title}
        </div>
        {actions}
      </div>
      <div style={{ padding: 16 }}>{children}</div>
    </div>
  )
}

function ProgressBar({ value, max, color = '#3b82f6', label }) {
  const pct = max > 0 ? Math.min((value / max) * 100, 100) : 0
  const barColor = pct > 90 ? '#ef4444' : pct > 70 ? '#f59e0b' : color
  return (
    <div style={{ marginBottom: 8 }}>
      {label && <div style={{ fontSize: 12, color: '#9ca3af', marginBottom: 4 }}>{label}</div>}
      <div style={{ height: 8, background: '#374151', borderRadius: 4, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: barColor, borderRadius: 4, transition: 'width 0.5s' }} />
      </div>
      <div style={{ fontSize: 11, color: '#6b7280', marginTop: 2 }}>{pct.toFixed(1)}%</div>
    </div>
  )
}

export default function TabMonitoring() {
  const [overview, setOverview] = useState(null)
  const [services, setServices] = useState(null)
  const [requests, setRequests] = useState(null)
  const [errors, setErrors] = useState(null)
  const [topEndpoints, setTopEndpoints] = useState(null)
  const [activeTokens, setActiveTokens] = useState(null)
  const [nginx, setNginx] = useState(null)
  const [loading, setLoading] = useState(true)
  const [autoRefresh, setAutoRefresh] = useState(true)
  const [showRequests, setShowRequests] = useState(false)
  const [showErrors, setShowErrors] = useState(false)
  const [showTokens, setShowTokens] = useState(false)
  const intervalRef = useRef(null)

  async function loadAll() {
    try {
      const data = await api.monitoringAll()
      setOverview(data.overview)
      setServices(data.services)
      setRequests(data.requests)
      setErrors(data.errors)
      setTopEndpoints(data.top_endpoints)
      setActiveTokens(data.active_tokens)
      setNginx(data.nginx)
    } catch (e) {
      console.error('Monitoring load error:', e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  useEffect(() => {
    if (intervalRef.current) clearInterval(intervalRef.current)
    if (autoRefresh) {
      intervalRef.current = setInterval(loadAll, 10000)
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current) }
  }, [autoRefresh])

  if (loading) {
    return <div style={{ color: '#9ca3af', padding: 40, textAlign: 'center' }}>Monitoring wird geladen...</div>
  }

  const sys = overview?.system || {}
  const req = overview?.requests || {}

  return (
    <div style={{ maxWidth: 1200, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <h2 style={{ color: '#e5e7eb', fontSize: 20, fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
          <Activity size={22} /> System-Monitoring
        </h2>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, color: '#9ca3af', cursor: 'pointer' }}>
            <input type="checkbox" checked={autoRefresh} onChange={() => setAutoRefresh(!autoRefresh)} />
            Auto-Refresh (10s)
          </label>
          <button
            onClick={() => { setLoading(true); loadAll() }}
            style={{
              display: 'flex', alignItems: 'center', gap: 6, padding: '6px 14px', borderRadius: 6,
              background: '#374151', color: '#e5e7eb', border: '1px solid #4b5563', cursor: 'pointer', fontSize: 13
            }}
          >
            <RefreshCw size={14} /> Aktualisieren
          </button>
        </div>
      </div>

      {/* Service-Status */}
      <Card title="Dienste-Status" icon={Server}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 12 }}>
          {services?.services?.map((svc, i) => (
            <div key={i} style={{
              padding: 14, borderRadius: 8, background: '#111827', border: `1px solid ${STATUS_COLOR[svc.status] || '#374151'}44`,
              display: 'flex', alignItems: 'center', gap: 12
            }}>
              <div style={{
                width: 10, height: 10, borderRadius: '50%',
                background: STATUS_COLOR[svc.status] || '#6b7280',
                boxShadow: svc.status === 'online' ? `0 0 8px ${STATUS_COLOR.online}88` : 'none'
              }} />
              <div>
                <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 13 }}>{svc.name}</div>
                <div style={{ color: '#6b7280', fontSize: 11 }}>Port {svc.port} &middot; {svc.status}</div>
              </div>
            </div>
          ))}
          {/* Nginx extra info */}
          {nginx && (
            <div style={{
              padding: 14, borderRadius: 8, background: '#111827',
              border: `1px solid ${nginx.running ? STATUS_COLOR.online : STATUS_COLOR.offline}44`,
              display: 'flex', alignItems: 'center', gap: 12
            }}>
              <div style={{
                width: 10, height: 10, borderRadius: '50%',
                background: nginx.running ? STATUS_COLOR.online : STATUS_COLOR.offline,
                boxShadow: nginx.running ? `0 0 8px ${STATUS_COLOR.online}88` : 'none'
              }} />
              <div>
                <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 13 }}>Nginx Config</div>
                <div style={{ color: '#6b7280', fontSize: 11 }}>
                  {nginx.config_test === 'ok' ? 'Config OK' : 'Config-Fehler'} &middot; {nginx.worker_count || 0} Worker
                </div>
              </div>
            </div>
          )}
        </div>
      </Card>

      {/* Sicherheit / Angriffe */}
      <SecurityCard />

      {/* System-Metriken + Uptime */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {/* System */}
        <Card title="System-Ressourcen" icon={Cpu}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#9ca3af', fontSize: 12, marginBottom: 8 }}>
                <MemoryStick size={13} /> RAM
              </div>
              <ProgressBar
                value={sys.memory_total_mb - sys.memory_available_mb}
                max={sys.memory_total_mb}
                color="#8b5cf6"
                label={`${(sys.memory_total_mb - sys.memory_available_mb).toFixed(0)} / ${sys.memory_total_mb?.toFixed(0)} MB`}
              />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#9ca3af', fontSize: 12, marginBottom: 8 }}>
                <HardDrive size={13} /> Festplatte
              </div>
              <ProgressBar
                value={sys.disk_used_gb}
                max={sys.disk_total_gb}
                color="#3b82f6"
                label={`${sys.disk_used_gb} / ${sys.disk_total_gb} GB`}
              />
            </div>
          </div>
          <div style={{ marginTop: 12 }}>
            <div style={{ color: '#9ca3af', fontSize: 12, marginBottom: 6 }}>CPU Load</div>
            <div style={{ display: 'flex', gap: 16 }}>
              {[['1m', sys.cpu_load_1m], ['5m', sys.cpu_load_5m], ['15m', sys.cpu_load_15m]].map(([l, v]) => (
                <div key={l} style={{ textAlign: 'center' }}>
                  <div style={{ color: '#e5e7eb', fontSize: 18, fontWeight: 700 }}>{v?.toFixed(2)}</div>
                  <div style={{ color: '#6b7280', fontSize: 11 }}>{l}</div>
                </div>
              ))}
            </div>
          </div>
        </Card>

        {/* Request-Statistik */}
        <Card title="Request-Statistik" icon={ArrowUpDown}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginBottom: 16 }}>
            <div style={{ textAlign: 'center', padding: 12, background: '#111827', borderRadius: 8 }}>
              <div style={{ color: '#3b82f6', fontSize: 24, fontWeight: 700 }}>{req.total || 0}</div>
              <div style={{ color: '#6b7280', fontSize: 11 }}>Gesamt</div>
            </div>
            <div style={{ textAlign: 'center', padding: 12, background: '#111827', borderRadius: 8 }}>
              <div style={{ color: '#ef4444', fontSize: 24, fontWeight: 700 }}>{req.errors || 0}</div>
              <div style={{ color: '#6b7280', fontSize: 11 }}>Fehler</div>
            </div>
            <div style={{ textAlign: 'center', padding: 12, background: '#111827', borderRadius: 8 }}>
              <div style={{ color: '#22c55e', fontSize: 24, fontWeight: 700 }}>
                {req.total > 0 ? ((1 - req.errors / req.total) * 100).toFixed(1) : 100}%
              </div>
              <div style={{ color: '#6b7280', fontSize: 11 }}>Erfolgsrate</div>
            </div>
          </div>
          {/* Methoden */}
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {Object.entries(req.by_method || {}).map(([m, c]) => (
              <Badge key={m} color={METHOD_COLOR[m] || '#6b7280'}>{m}: {c}</Badge>
            ))}
          </div>
          {/* Uptime */}
          <div style={{ marginTop: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Clock size={14} color="#9ca3af" />
            <span style={{ color: '#9ca3af', fontSize: 12 }}>Uptime: </span>
            <span style={{ color: '#e5e7eb', fontSize: 13, fontWeight: 600 }}>{overview?.uptime}</span>
          </div>
        </Card>
      </div>

      {/* Top-Endpoints */}
      <Card title="Top Endpoints" icon={Globe}>
        <div style={{ maxHeight: 250, overflowY: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid #374151' }}>
                <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Endpoint</th>
                <th style={{ textAlign: 'right', padding: '6px 8px', color: '#9ca3af' }}>Aufrufe</th>
              </tr>
            </thead>
            <tbody>
              {topEndpoints?.endpoints?.map((ep, i) => {
                const maxCount = topEndpoints.endpoints[0]?.count || 1
                return (
                  <tr key={i} style={{ borderBottom: '1px solid #1f2937' }}>
                    <td style={{ padding: '6px 8px', color: '#e5e7eb', fontFamily: 'monospace', fontSize: 11 }}>
                      {ep.path}
                    </td>
                    <td style={{ textAlign: 'right', padding: '6px 8px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 8 }}>
                        <div style={{
                          width: 80, height: 6, background: '#374151', borderRadius: 3, overflow: 'hidden'
                        }}>
                          <div style={{
                            width: `${(ep.count / maxCount) * 100}%`, height: '100%',
                            background: '#3b82f6', borderRadius: 3
                          }} />
                        </div>
                        <span style={{ color: '#e5e7eb', minWidth: 30 }}>{ep.count}</span>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Request-Log (aufklappbar) */}
      <Card
        title={`Request-Log (${requests?.count || 0})`}
        icon={Eye}
        actions={
          <button onClick={() => setShowRequests(!showRequests)} style={{
            background: 'none', border: 'none', color: '#9ca3af', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4
          }}>
            {showRequests ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        }
      >
        {showRequests && (
          <div style={{ maxHeight: 400, overflowY: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #374151', position: 'sticky', top: 0, background: '#1f2937' }}>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Zeit</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Methode</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Pfad</th>
                  <th style={{ textAlign: 'right', padding: '6px 8px', color: '#9ca3af' }}>Status</th>
                  <th style={{ textAlign: 'right', padding: '6px 8px', color: '#9ca3af' }}>Dauer</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>IP</th>
                </tr>
              </thead>
              <tbody>
                {requests?.requests?.map((r, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid #111827' }}>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontFamily: 'monospace', whiteSpace: 'nowrap' }}>
                      {r.ts?.split('T')[1]?.substring(0, 8)}
                    </td>
                    <td style={{ padding: '4px 8px' }}>
                      <Badge color={METHOD_COLOR[r.method] || '#6b7280'}>{r.method}</Badge>
                    </td>
                    <td style={{ padding: '4px 8px', color: '#e5e7eb', fontFamily: 'monospace', maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {r.path}
                    </td>
                    <td style={{ padding: '4px 8px', textAlign: 'right' }}>
                      <Badge color={r.status >= 400 ? '#ef4444' : r.status >= 300 ? '#f59e0b' : '#22c55e'}>
                        {r.status}
                      </Badge>
                    </td>
                    <td style={{
                      padding: '4px 8px', textAlign: 'right', fontFamily: 'monospace',
                      color: r.duration_ms > 1000 ? '#ef4444' : r.duration_ms > 300 ? '#f59e0b' : '#9ca3af'
                    }}>
                      {r.duration_ms}ms
                    </td>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontFamily: 'monospace' }}>{r.ip}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!showRequests && (
          <div style={{ color: '#6b7280', fontSize: 12 }}>Klicken zum Aufklappen</div>
        )}
      </Card>

      {/* Fehler-Log (aufklappbar) */}
      <Card
        title={`Fehler-Log (${errors?.count || 0})`}
        icon={AlertTriangle}
        actions={
          <button onClick={() => setShowErrors(!showErrors)} style={{
            background: 'none', border: 'none', color: '#9ca3af', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4
          }}>
            {showErrors ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        }
      >
        {showErrors && (
          <div style={{ maxHeight: 300, overflowY: 'auto' }}>
            {errors?.errors?.length === 0 && <div style={{ color: '#22c55e', fontSize: 13 }}>Keine Fehler</div>}
            {errors?.errors?.map((e, i) => (
              <div key={i} style={{
                padding: '8px 12px', marginBottom: 6, background: '#111827', borderRadius: 6,
                borderLeft: `3px solid ${e.status >= 500 ? '#ef4444' : '#f59e0b'}`
              }}>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 4 }}>
                  <Badge color={e.status >= 500 ? '#ef4444' : '#f59e0b'}>{e.status}</Badge>
                  <Badge color={METHOD_COLOR[e.method] || '#6b7280'}>{e.method}</Badge>
                  <span style={{ color: '#e5e7eb', fontFamily: 'monospace', fontSize: 11 }}>{e.path}</span>
                  <span style={{ color: '#6b7280', fontSize: 11, marginLeft: 'auto' }}>{e.ts?.split('T')[1]?.substring(0, 8)}</span>
                </div>
                {e.error && <div style={{ color: '#f87171', fontSize: 11, fontFamily: 'monospace' }}>{e.error}</div>}
              </div>
            ))}
          </div>
        )}
        {!showErrors && errors?.count > 0 && (
          <div style={{ color: '#f59e0b', fontSize: 12 }}>{errors.count} Fehler - Klicken zum Aufklappen</div>
        )}
        {!showErrors && errors?.count === 0 && (
          <div style={{ color: '#22c55e', fontSize: 12 }}>Keine Fehler</div>
        )}
      </Card>

      {/* Aktive Tokens (aufklappbar) */}
      <Card
        title={`Aktive Tokens (${activeTokens?.active || 0} / ${activeTokens?.total || 0})`}
        icon={Users}
        actions={
          <button onClick={() => setShowTokens(!showTokens)} style={{
            background: 'none', border: 'none', color: '#9ca3af', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4
          }}>
            {showTokens ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        }
      >
        {showTokens && (
          <div style={{ maxHeight: 300, overflowY: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #374151' }}>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Mitarbeiter</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Typ</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Status</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Erstellt</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Zuletzt genutzt</th>
                </tr>
              </thead>
              <tbody>
                {activeTokens?.tokens?.map((t, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid #111827' }}>
                    <td style={{ padding: '4px 8px', color: '#e5e7eb' }}>{t.mitarbeiter_name}</td>
                    <td style={{ padding: '4px 8px' }}>
                      <Badge color={t.token_type === 'dashboard' ? '#8b5cf6' : '#3b82f6'}>{t.token_type}</Badge>
                    </td>
                    <td style={{ padding: '4px 8px' }}>
                      <Badge color={t.is_active ? '#22c55e' : '#ef4444'}>{t.is_active ? 'Aktiv' : 'Gesperrt'}</Badge>
                    </td>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontSize: 11 }}>{t.created_at?.replace('T', ' ')?.substring(0, 16)}</td>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontSize: 11 }}>{t.last_used?.replace('T', ' ')?.substring(0, 16) || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!showTokens && <div style={{ color: '#6b7280', fontSize: 12 }}>Klicken zum Aufklappen</div>}
      </Card>

      {/* Benutzer-Verwaltung */}
      <UserManagementCard />

      {/* 2FA Einstellungen */}
      <TwoFactorCard />

      {/* Audit-Log */}
      <AuditLogCard />
    </div>
  )
}


const COUNTRY_FLAGS = {
  RU:'🇷🇺', CN:'🇨🇳', US:'🇺🇸', DE:'🇩🇪', FR:'🇫🇷', NL:'🇳🇱', GB:'🇬🇧', RO:'🇷🇴',
  ID:'🇮🇩', KR:'🇰🇷', IN:'🇮🇳', BR:'🇧🇷', TM:'🇹🇲', CH:'🇨🇭', VN:'🇻🇳', UA:'🇺🇦',
  PL:'🇵🇱', JP:'🇯🇵', MU:'🇲🇺', SG:'🇸🇬', HK:'🇭🇰', TW:'🇹🇼', IR:'🇮🇷', PK:'🇵🇰',
}

const ATTACK_COLORS = {
  'ssh-bf': '#ef4444', 'ssh-time-based-bf': '#f87171', 'ssh-slow-bf': '#fca5a5',
  'ssh-time-based-bf_user-enum': '#fb923c',
  'http-cve-2021-41773': '#f59e0b', 'http-cve-2021-42013': '#fbbf24',
  'http-cve-probing': '#eab308', 'http-probing': '#a3e635',
  'http-sensitive-files': '#22d3ee', 'http-bad-user-agent': '#67e8f9',
  'http-admin-interface-probing': '#818cf8', 'http-open-proxy': '#a78bfa',
  'nginx-req-limit-exceeded': '#c084fc', 'CVE-2017-9841': '#e879f9',
}

function SecurityCard() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [showAlerts, setShowAlerts] = useState(false)

  useEffect(() => {
    api.monitoringSecurity().then(d => { setData(d); setLoading(false) }).catch(() => setLoading(false))
  }, [])

  if (loading || !data) return null

  return (
    <Card title={`Sicherheit — ${data.active_bans} aktive Sperren, ${data.total_alerts} Angriffe erkannt`} icon={Shield}>
      {/* KPI Zeile */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginBottom: 16 }}>
        <div style={{ textAlign: 'center', padding: 14, background: '#111827', borderRadius: 8, border: '1px solid #1e293b' }}>
          <div style={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }}>{data.active_bans}</div>
          <div style={{ color: '#6b7280', fontSize: 11 }}>Aktive Sperren</div>
        </div>
        <div style={{ textAlign: 'center', padding: 14, background: '#111827', borderRadius: 8, border: '1px solid #1e293b' }}>
          <div style={{ color: '#f59e0b', fontSize: 28, fontWeight: 700 }}>{data.total_alerts}</div>
          <div style={{ color: '#6b7280', fontSize: 11 }}>Angriffe erkannt</div>
        </div>
        <div style={{ textAlign: 'center', padding: 14, background: '#111827', borderRadius: 8, border: '1px solid #1e293b' }}>
          <div style={{ color: '#3b82f6', fontSize: 28, fontWeight: 700 }}>{data.top_countries?.length || 0}</div>
          <div style={{ color: '#6b7280', fontSize: 11 }}>Herkunftsländer</div>
        </div>
      </div>

      {/* Zwei Spalten: Länder + Angriffstypen */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        {/* Herkunftsländer */}
        <div>
          <div style={{ color: '#9ca3af', fontSize: 12, fontWeight: 600, marginBottom: 8 }}>Angriffe nach Land</div>
          {(data.top_countries || []).length === 0 ? (
            <div style={{ color: '#22c55e', fontSize: 12 }}>Keine Angriffe</div>
          ) : (
            <div style={{ maxHeight: 200, overflowY: 'auto' }}>
              {data.top_countries.map((c, i) => {
                const maxVal = data.top_countries[0]?.count || 1
                return (
                  <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '4px 0', borderBottom: '1px solid #111827' }}>
                    <span style={{ fontSize: 16, width: 24, textAlign: 'center' }}>{COUNTRY_FLAGS[c.country] || '🌍'}</span>
                    <span style={{ color: '#e5e7eb', fontSize: 12, width: 30 }}>{c.country}</span>
                    <div style={{ flex: 1, height: 6, background: '#374151', borderRadius: 3, overflow: 'hidden' }}>
                      <div style={{ width: `${(c.count / maxVal) * 100}%`, height: '100%', background: '#ef4444', borderRadius: 3 }} />
                    </div>
                    <span style={{ color: '#f87171', fontSize: 12, fontWeight: 700, minWidth: 24, textAlign: 'right' }}>{c.count}</span>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Angriffstypen */}
        <div>
          <div style={{ color: '#9ca3af', fontSize: 12, fontWeight: 600, marginBottom: 8 }}>Angriffstypen</div>
          {(data.top_reasons || []).length === 0 ? (
            <div style={{ color: '#22c55e', fontSize: 12 }}>Keine Angriffe</div>
          ) : (
            <div style={{ maxHeight: 200, overflowY: 'auto' }}>
              {data.top_reasons.map((r, i) => {
                const maxVal = data.top_reasons[0]?.count || 1
                const color = ATTACK_COLORS[r.reason] || '#6b7280'
                return (
                  <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '4px 0', borderBottom: '1px solid #111827' }}>
                    <span style={{ color: '#d1d5db', fontSize: 11, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.reason}</span>
                    <div style={{ width: 60, height: 6, background: '#374151', borderRadius: 3, overflow: 'hidden', flexShrink: 0 }}>
                      <div style={{ width: `${(r.count / maxVal) * 100}%`, height: '100%', background: color, borderRadius: 3 }} />
                    </div>
                    <span style={{ color, fontSize: 12, fontWeight: 700, minWidth: 24, textAlign: 'right' }}>{r.count}</span>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>

      {/* Aktive Sperren */}
      {data.decisions?.length > 0 && (
        <div style={{ marginBottom: 16 }}>
          <div style={{ color: '#9ca3af', fontSize: 12, fontWeight: 600, marginBottom: 8 }}>Aktuell gesperrte IPs</div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {data.decisions.map((d, i) => (
              <div key={i} style={{
                padding: '4px 10px', borderRadius: 4, background: '#7f1d1d', border: '1px solid #991b1b',
                fontSize: 11, display: 'flex', alignItems: 'center', gap: 6,
              }}>
                <span style={{ color: '#fca5a5', fontFamily: 'monospace' }}>{d.ip}</span>
                <span style={{ fontSize: 14 }}>{COUNTRY_FLAGS[d.country] || ''}</span>
                <span style={{ color: '#f87171', fontSize: 10 }}>{(d.reason || '').replace('crowdsecurity/', '')}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Letzte Angriffe (aufklappbar) */}
      <div>
        <button onClick={() => setShowAlerts(!showAlerts)} style={{
          display: 'flex', alignItems: 'center', gap: 6, padding: '6px 12px', borderRadius: 5,
          border: '1px solid #374151', background: '#111827', color: '#9ca3af', cursor: 'pointer', fontSize: 12,
        }}>
          {showAlerts ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          Letzte {data.alerts?.length || 0} Angriffe {showAlerts ? 'ausblenden' : 'anzeigen'}
        </button>

        {showAlerts && data.alerts?.length > 0 && (
          <div style={{ maxHeight: 350, overflowY: 'auto', marginTop: 8 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #374151', position: 'sticky', top: 0, background: '#1f2937' }}>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Zeit</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>IP</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Land</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Angriff</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Provider</th>
                  <th style={{ textAlign: 'center', padding: '6px 8px', color: '#9ca3af' }}>Events</th>
                  <th style={{ textAlign: 'center', padding: '6px 8px', color: '#9ca3af' }}>Gebannt</th>
                </tr>
              </thead>
              <tbody>
                {data.alerts.map((a, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid #111827' }}>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontFamily: 'monospace', whiteSpace: 'nowrap', fontSize: 10 }}>
                      {(a.created_at || '').replace('T', ' ').substring(0, 19)}
                    </td>
                    <td style={{ padding: '4px 8px', color: '#e5e7eb', fontFamily: 'monospace' }}>{a.ip}</td>
                    <td style={{ padding: '4px 8px' }}>
                      <span style={{ fontSize: 14, marginRight: 4 }}>{COUNTRY_FLAGS[a.country] || '🌍'}</span>
                      <span style={{ color: '#9ca3af', fontSize: 11 }}>{a.country}</span>
                    </td>
                    <td style={{ padding: '4px 8px' }}>
                      <Badge color={ATTACK_COLORS[(a.reason || '').replace('crowdsecurity/', '')] || '#6b7280'}>
                        {(a.reason || '').replace('crowdsecurity/', '')}
                      </Badge>
                    </td>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontSize: 10, maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {a.as_info || '-'}
                    </td>
                    <td style={{ padding: '4px 8px', textAlign: 'center', color: '#f59e0b', fontWeight: 600 }}>{a.events_count}</td>
                    <td style={{ padding: '4px 8px', textAlign: 'center' }}>
                      {a.has_decision
                        ? <span style={{ color: '#ef4444', fontWeight: 700 }}>Ja</span>
                        : <span style={{ color: '#6b7280' }}>Nein</span>
                      }
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Card>
  )
}


function UserManagementCard() {
  const [users, setUsers] = useState([])
  const [showAdd, setShowAdd] = useState(false)
  const [newUser, setNewUser] = useState({ username: '', password: '', display_name: '' })
  const [msg, setMsg] = useState(null)
  const [editId, setEditId] = useState(null)
  const [editPw, setEditPw] = useState('')

  useEffect(() => { loadUsers() }, [])

  const loadUsers = () => {
    api.listUsers().then(d => setUsers(d.users || [])).catch(() => {})
  }

  const handleCreate = async () => {
    setMsg(null)
    try {
      await api.createUser(newUser.username, newUser.password, newUser.display_name)
      setMsg({ type: 'success', text: `Benutzer '${newUser.username}' erstellt` })
      setNewUser({ username: '', password: '', display_name: '' })
      setShowAdd(false)
      loadUsers()
    } catch (e) { setMsg({ type: 'error', text: e.message }) }
  }

  const handleDelete = async (id, name) => {
    if (!confirm(`Benutzer '${name}' wirklich löschen?`)) return
    try {
      await api.deleteUser(id)
      setMsg({ type: 'success', text: `'${name}' gelöscht` })
      loadUsers()
    } catch (e) { setMsg({ type: 'error', text: e.message }) }
  }

  const handleReset2FA = async (id, name) => {
    if (!confirm(`2FA für '${name}' zurücksetzen?`)) return
    try {
      await api.resetUser2FA(id)
      setMsg({ type: 'success', text: `2FA für '${name}' zurückgesetzt` })
      loadUsers()
    } catch (e) { setMsg({ type: 'error', text: e.message }) }
  }

  const handleToggleActive = async (id, currentActive) => {
    try {
      await api.updateUser(id, { is_active: !currentActive })
      loadUsers()
    } catch (e) { setMsg({ type: 'error', text: e.message }) }
  }

  const handleChangePassword = async (id) => {
    if (!editPw || editPw.length < 6) { setMsg({ type: 'error', text: 'Passwort mind. 6 Zeichen' }); return }
    try {
      await api.updateUser(id, { password: editPw })
      setMsg({ type: 'success', text: 'Passwort geändert' })
      setEditId(null)
      setEditPw('')
    } catch (e) { setMsg({ type: 'error', text: e.message }) }
  }

  const inputStyle = {
    padding: '6px 10px', borderRadius: 6, border: '1px solid #374151',
    background: '#111827', color: '#f3f4f6', fontSize: 13, width: '100%', boxSizing: 'border-box',
  }
  const btnStyle = (bg) => ({
    padding: '5px 12px', borderRadius: 5, border: 'none', background: bg,
    color: '#fff', cursor: 'pointer', fontSize: 12, fontWeight: 600,
  })

  return (
    <Card title={`Dashboard-Benutzer (${users.length})`} icon={Users}>
      {msg && (
        <div style={{
          padding: '6px 12px', borderRadius: 6, marginBottom: 10, fontSize: 12,
          background: msg.type === 'success' ? '#064e3b' : '#7f1d1d',
          color: msg.type === 'success' ? '#6ee7b7' : '#fca5a5',
        }}>{msg.text}</div>
      )}

      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
        <thead>
          <tr style={{ borderBottom: '1px solid #374151' }}>
            <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Benutzer</th>
            <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Name</th>
            <th style={{ textAlign: 'center', padding: '6px 8px', color: '#9ca3af' }}>2FA</th>
            <th style={{ textAlign: 'center', padding: '6px 8px', color: '#9ca3af' }}>Aktiv</th>
            <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Letzter Login</th>
            <th style={{ textAlign: 'right', padding: '6px 8px', color: '#9ca3af' }}>Aktionen</th>
          </tr>
        </thead>
        <tbody>
          {users.map(u => (
            <tr key={u.id} style={{ borderBottom: '1px solid #1f2937' }}>
              <td style={{ padding: '8px', color: '#e5e7eb', fontWeight: 600 }}>{u.username}</td>
              <td style={{ padding: '8px', color: '#9ca3af' }}>{u.display_name}</td>
              <td style={{ padding: '8px', textAlign: 'center' }}>
                {u.has_2fa
                  ? <Badge color="#22c55e">Aktiv</Badge>
                  : <Badge color="#6b7280">Aus</Badge>
                }
              </td>
              <td style={{ padding: '8px', textAlign: 'center' }}>
                <button onClick={() => handleToggleActive(u.id, u.is_active)} style={{
                  ...btnStyle(u.is_active ? '#22c55e' : '#ef4444'), padding: '3px 10px',
                }}>{u.is_active ? 'Ja' : 'Nein'}</button>
              </td>
              <td style={{ padding: '8px', color: '#6b7280', fontSize: 11 }}>
                {u.last_login ? u.last_login.replace('T', ' ').substring(0, 16) : '-'}
              </td>
              <td style={{ padding: '8px', textAlign: 'right' }}>
                <div style={{ display: 'flex', gap: 4, justifyContent: 'flex-end', flexWrap: 'wrap' }}>
                  <button onClick={() => { setEditId(editId === u.id ? null : u.id); setEditPw('') }}
                    style={btnStyle('#374151')}>Passwort</button>
                  {u.has_2fa && (
                    <button onClick={() => handleReset2FA(u.id, u.username)}
                      style={btnStyle('#f59e0b')}>2FA Reset</button>
                  )}
                  <button onClick={() => handleDelete(u.id, u.username)}
                    style={btnStyle('#ef4444')}>Löschen</button>
                </div>
                {editId === u.id && (
                  <div style={{ display: 'flex', gap: 4, marginTop: 6 }}>
                    <input type="password" placeholder="Neues Passwort" value={editPw}
                      onChange={e => setEditPw(e.target.value)}
                      style={{ ...inputStyle, width: 140 }} />
                    <button onClick={() => handleChangePassword(u.id)}
                      style={btnStyle('#10b981')}>Speichern</button>
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Neuen Benutzer anlegen */}
      {!showAdd ? (
        <button onClick={() => setShowAdd(true)} style={{
          ...btnStyle('#10b981'), marginTop: 12, padding: '8px 16px', fontSize: 13,
          display: 'flex', alignItems: 'center', gap: 6,
        }}>+ Benutzer anlegen</button>
      ) : (
        <div style={{
          marginTop: 12, padding: 16, background: '#111827', borderRadius: 8,
          border: '1px solid #374151',
        }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10, marginBottom: 10 }}>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 11, marginBottom: 4 }}>Benutzername *</div>
              <input value={newUser.username} onChange={e => setNewUser({ ...newUser, username: e.target.value })}
                style={inputStyle} placeholder="z.B. mueller" />
            </div>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 11, marginBottom: 4 }}>Passwort *</div>
              <input type="password" value={newUser.password} onChange={e => setNewUser({ ...newUser, password: e.target.value })}
                style={inputStyle} placeholder="Mind. 6 Zeichen" />
            </div>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 11, marginBottom: 4 }}>Anzeigename</div>
              <input value={newUser.display_name} onChange={e => setNewUser({ ...newUser, display_name: e.target.value })}
                style={inputStyle} placeholder="z.B. Max Müller" />
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={handleCreate}
              disabled={!newUser.username || !newUser.password}
              style={btnStyle(newUser.username && newUser.password ? '#10b981' : '#374151')}>Erstellen</button>
            <button onClick={() => { setShowAdd(false); setNewUser({ username: '', password: '', display_name: '' }) }}
              style={btnStyle('#374151')}>Abbrechen</button>
          </div>
        </div>
      )}
    </Card>
  )
}


function AuditLogCard() {
  const [entries, setEntries] = useState([])
  const [showAll, setShowAll] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.getAuditLog(200).then(d => { setEntries(d.entries || []); setLoading(false) }).catch(() => setLoading(false))
  }, [])

  if (loading) return null

  const actionColors = {
    login: '#22c55e', user_created: '#3b82f6', user_deleted: '#ef4444',
    db_update: '#f59e0b', position_moved: '#8b5cf6', '2fa_reset': '#ec4899',
  }
  const actionLabels = {
    login: 'Login', user_created: 'Benutzer erstellt', user_deleted: 'Benutzer gelöscht',
    db_update: 'DB-Änderung', position_moved: 'Position verschoben', '2fa_reset': '2FA zurückgesetzt',
  }

  const visible = showAll ? entries : entries.slice(0, 15)

  return (
    <Card title={`Audit-Log (${entries.length} Einträge)`} icon={Shield}>
      {entries.length === 0 ? (
        <div style={{ color: '#6b7280', fontSize: 12, padding: 8 }}>Noch keine Einträge</div>
      ) : (
        <>
          <div style={{ maxHeight: showAll ? 500 : 320, overflowY: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #374151', position: 'sticky', top: 0, background: '#1f2937' }}>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Zeit</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Benutzer</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Aktion</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Ziel</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>Details</th>
                  <th style={{ textAlign: 'left', padding: '6px 8px', color: '#9ca3af' }}>IP</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((e, i) => (
                  <tr key={e.id || i} style={{ borderBottom: '1px solid #111827' }}>
                    <td style={{ padding: '4px 8px', color: '#6b7280', fontFamily: 'monospace', whiteSpace: 'nowrap' }}>
                      {(e.timestamp || '').replace('T', ' ').substring(0, 19)}
                    </td>
                    <td style={{ padding: '4px 8px', color: '#e5e7eb', fontWeight: 600 }}>{e.user}</td>
                    <td style={{ padding: '4px 8px' }}>
                      <Badge color={actionColors[e.action] || '#6b7280'}>
                        {actionLabels[e.action] || e.action}
                      </Badge>
                    </td>
                    <td style={{ padding: '4px 8px', color: '#9ca3af', fontFamily: 'monospace' }}>
                      {e.target}{e.target_id ? ` #${e.target_id}` : ''}
                    </td>
                    <td style={{ padding: '4px 8px', color: '#6b7280', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {e.details || '-'}
                    </td>
                    <td style={{ padding: '4px 8px', color: '#4b5563', fontFamily: 'monospace', fontSize: 10 }}>{e.ip}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {entries.length > 15 && (
            <button onClick={() => setShowAll(!showAll)} style={{
              marginTop: 8, padding: '4px 12px', borderRadius: 4, border: '1px solid #374151',
              background: '#111827', color: '#9ca3af', cursor: 'pointer', fontSize: 11,
            }}>{showAll ? 'Weniger anzeigen' : `Alle ${entries.length} anzeigen`}</button>
          )}
        </>
      )}
    </Card>
  )
}


function TwoFactorCard() {
  const [enabled, setEnabled] = useState(false)
  const [setupData, setSetupData] = useState(null)
  const [verifyCode, setVerifyCode] = useState('')
  const [disableCode, setDisableCode] = useState('')
  const [showDisable, setShowDisable] = useState(false)
  const [msg, setMsg] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get2FAStatus().then(d => { setEnabled(d.enabled); setLoading(false) }).catch(() => setLoading(false))
  }, [])

  const startSetup = async () => {
    setMsg(null)
    try {
      const data = await api.setup2FA()
      setSetupData(data)
    } catch (e) {
      setMsg({ type: 'error', text: e.message })
    }
  }

  const confirmSetup = async () => {
    setMsg(null)
    try {
      await api.verifySetup2FA(setupData.secret, verifyCode)
      setEnabled(true)
      setSetupData(null)
      setVerifyCode('')
      setMsg({ type: 'success', text: '2FA wurde erfolgreich aktiviert!' })
    } catch (e) {
      setMsg({ type: 'error', text: e.message })
    }
  }

  const doDisable = async () => {
    setMsg(null)
    try {
      await api.disable2FA(disableCode)
      setEnabled(false)
      setShowDisable(false)
      setDisableCode('')
      setMsg({ type: 'success', text: '2FA wurde deaktiviert.' })
    } catch (e) {
      setMsg({ type: 'error', text: e.message })
    }
  }

  if (loading) return null

  const inputStyle = {
    padding: '8px 12px', borderRadius: 6, border: '1px solid #374151',
    background: '#111827', color: '#f3f4f6', fontSize: 16, textAlign: 'center',
    letterSpacing: '0.3em', fontFamily: 'monospace', width: 160,
  }

  return (
    <Card title="Zwei-Faktor-Authentifizierung (2FA)" icon={Shield}>
      {msg && (
        <div style={{
          padding: '8px 12px', borderRadius: 6, marginBottom: 12, fontSize: 13,
          background: msg.type === 'success' ? '#064e3b' : '#7f1d1d',
          color: msg.type === 'success' ? '#6ee7b7' : '#fca5a5',
          display: 'flex', alignItems: 'center', gap: 6,
        }}>
          {msg.type === 'success' ? <Check size={14} /> : <X size={14} />}
          {msg.text}
        </div>
      )}

      {/* Status */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
        <div style={{
          width: 40, height: 40, borderRadius: '50%',
          background: enabled ? '#065f46' : '#374151',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          {enabled
            ? <Lock size={20} color="#10b981" />
            : <Unlock size={20} color="#6b7280" />
          }
        </div>
        <div>
          <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 14 }}>
            {enabled ? '2FA ist aktiviert' : '2FA ist nicht aktiviert'}
          </div>
          <div style={{ color: '#6b7280', fontSize: 12 }}>
            {enabled
              ? 'Login erfordert Authenticator-Code'
              : 'Nur Passwort-Schutz aktiv'
            }
          </div>
        </div>
        {!enabled && !setupData && (
          <button onClick={startSetup} style={{
            marginLeft: 'auto', padding: '8px 16px', borderRadius: 6,
            background: '#10b981', color: '#fff', border: 'none',
            cursor: 'pointer', fontWeight: 600, fontSize: 13,
            display: 'flex', alignItems: 'center', gap: 6,
          }}>
            <Smartphone size={14} /> Einrichten
          </button>
        )}
        {enabled && !showDisable && (
          <button onClick={() => setShowDisable(true)} style={{
            marginLeft: 'auto', padding: '8px 16px', borderRadius: 6,
            background: '#374151', color: '#f87171', border: '1px solid #4b5563',
            cursor: 'pointer', fontWeight: 600, fontSize: 13,
          }}>
            Deaktivieren
          </button>
        )}
      </div>

      {/* Setup */}
      {setupData && (
        <div style={{
          background: '#111827', borderRadius: 8, padding: 20,
          border: '1px solid #374151',
        }}>
          <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 14, marginBottom: 12 }}>
            1. QR-Code scannen
          </div>
          <div style={{ color: '#9ca3af', fontSize: 12, marginBottom: 12 }}>
            Scannen Sie diesen QR-Code mit Ihrer Authenticator-App (Google Authenticator, Microsoft Authenticator, Authy, etc.)
          </div>

          <div style={{
            background: '#fff', borderRadius: 8, padding: 16,
            display: 'inline-block', marginBottom: 16,
          }}>
            <QRCodeSVG value={setupData.provisioning_uri} size={200} />
          </div>

          <div style={{ color: '#6b7280', fontSize: 11, marginBottom: 16, wordBreak: 'break-all' }}>
            Manueller Key: <code style={{ color: '#f59e0b' }}>{setupData.secret}</code>
          </div>

          <div style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 14, marginBottom: 8 }}>
            2. Code bestätigen
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              placeholder="000000"
              value={verifyCode}
              onChange={e => setVerifyCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              style={inputStyle}
            />
            <button
              onClick={confirmSetup}
              disabled={verifyCode.length !== 6}
              style={{
                padding: '8px 20px', borderRadius: 6, border: 'none',
                background: verifyCode.length === 6 ? '#10b981' : '#374151',
                color: '#fff', cursor: verifyCode.length === 6 ? 'pointer' : 'default',
                fontWeight: 600, fontSize: 13,
              }}
            >Aktivieren</button>
            <button
              onClick={() => { setSetupData(null); setVerifyCode('') }}
              style={{
                padding: '8px 12px', borderRadius: 6, border: '1px solid #4b5563',
                background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 13,
              }}
            >Abbrechen</button>
          </div>
        </div>
      )}

      {/* Disable */}
      {showDisable && (
        <div style={{
          background: '#1c1917', borderRadius: 8, padding: 16,
          border: '1px solid #7f1d1d',
        }}>
          <div style={{ color: '#fca5a5', fontSize: 13, marginBottom: 12 }}>
            Geben Sie Ihren aktuellen Authenticator-Code ein, um 2FA zu deaktivieren:
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              placeholder="000000"
              value={disableCode}
              onChange={e => setDisableCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              style={inputStyle}
            />
            <button
              onClick={doDisable}
              disabled={disableCode.length !== 6}
              style={{
                padding: '8px 16px', borderRadius: 6, border: 'none',
                background: disableCode.length === 6 ? '#ef4444' : '#374151',
                color: '#fff', cursor: disableCode.length === 6 ? 'pointer' : 'default',
                fontWeight: 600, fontSize: 13,
              }}
            >Deaktivieren</button>
            <button
              onClick={() => { setShowDisable(false); setDisableCode('') }}
              style={{
                padding: '8px 12px', borderRadius: 6, border: '1px solid #4b5563',
                background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 13,
              }}
            >Abbrechen</button>
          </div>
        </div>
      )}
    </Card>
  )
}
