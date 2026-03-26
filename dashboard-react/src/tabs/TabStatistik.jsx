import { useState, useEffect } from 'react'
import { api } from '../api'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell
} from 'recharts'
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Fix default marker icon issue with bundlers
delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
})

const greens = ['#059669', '#10b981', '#34d399', '#6ee7b7']
const blues = ['#4f46e5', '#6366f1', '#818cf8', '#a5b4fc']

function createColoredIcon(color) {
  return L.divIcon({
    className: '',
    html: `<div style="
      background:${color};
      width:12px;height:12px;
      border-radius:50%;
      border:2px solid white;
      box-shadow:0 1px 4px rgba(0,0,0,0.3);
    "></div>`,
    iconSize: [16, 16],
    iconAnchor: [8, 8],
    popupAnchor: [0, -10]
  })
}

const greenIcon = createColoredIcon('#059669')

export default function TabStatistik() {
  const [stats, setStats] = useState(null)
  const [mapProps, setMapProps] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    Promise.all([
      api.getStats().catch(() => null),
      api.getMapProperties().catch(() => [])
    ]).then(([s, m]) => {
      setStats(s)
      setMapProps(Array.isArray(m) ? m : [])
      setLoading(false)
    })
  }, [])

  if (loading) {
    return (
      <div className="tab-content" style={{ display: 'flex', justifyContent: 'center', padding: '60px' }}>
        <div className="spinner" />
      </div>
    )
  }

  if (!stats) {
    return (
      <div className="tab-content">
        <div className="card">
          <div className="card-header"><h2>Statistik</h2></div>
          <p style={{ padding: '20px', color: '#9ca3af', textAlign: 'center' }}>Statistikdaten konnten nicht geladen werden.</p>
        </div>
      </div>
    )
  }

  // Prepare chart data
  const kundenData = (stats.liegenschaften_pro_kunde || [])
    .slice(0, 15)
    .map(d => ({
      name: d.kunde || d.name || d.kunde_name || '-',
      value: d.count || d.anzahl || d.liegenschaften || 0
    }))

  const quelleData = (stats.leistungen_pro_quelle || []).map(d => ({
    name: d.quelle || d.name || '-',
    value: d.count || d.anzahl || d.leistungen || 0
  }))

  const kategorienData = (stats.top_kategorien || []).map(d => ({
    name: d.kategorie || d.name || d.category || '-',
    value: d.count || d.anzahl || d.leistungen || 0
  }))

  // Map center - use first property with coords or default to Germany center
  const validMapProps = mapProps.filter(p => {
    const lat = p.lat || p.latitude
    const lng = p.lng || p.lon || p.longitude
    return lat && lng && !isNaN(lat) && !isNaN(lng)
  })

  const mapCenter = validMapProps.length > 0
    ? [validMapProps[0].lat || validMapProps[0].latitude, validMapProps[0].lng || validMapProps[0].lon || validMapProps[0].longitude]
    : [51.1657, 10.4515]

  const mapZoom = validMapProps.length > 0 ? 11 : 6

  return (
    <div className="tab-content">
      {/* Metric Cards */}
      <div className="metrics-grid">
        <div className="metric-card">
          <div className="metric-value">{stats.total_kunden || stats.kunden || 0}</div>
          <div className="metric-label">Kunden</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{stats.total_liegenschaften || stats.liegenschaften || 0}</div>
          <div className="metric-label">Liegenschaften</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{stats.total_leistungen || stats.leistungen || 0}</div>
          <div className="metric-label">Leistungen</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{stats.total_kategorien || stats.kategorien || 0}</div>
          <div className="metric-label">Kategorien</div>
        </div>
      </div>

      {/* Charts Row */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginTop: '16px' }}>
        {/* Liegenschaften pro Kunde - Horizontal Bar */}
        <div className="card">
          <div className="card-header">
            <h2>Liegenschaften pro Kunde (Top 15)</h2>
          </div>
          <div style={{ padding: '15px 20px', height: '420px' }}>
            {kundenData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={kundenData} layout="vertical" margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
                  <XAxis type="number" />
                  <YAxis dataKey="name" type="category" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="value" name="Liegenschaften" radius={[0, 4, 4, 0]}>
                    {kundenData.map((_, i) => (
                      <Cell key={i} fill={greens[i % greens.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <p style={{ color: '#9ca3af', textAlign: 'center', paddingTop: '40px' }}>Keine Daten</p>
            )}
          </div>
        </div>

        {/* Leistungen pro Quelle - Pie */}
        <div className="card">
          <div className="card-header">
            <h2>Leistungen pro Quelle</h2>
          </div>
          <div style={{ padding: '15px 20px', height: '420px' }}>
            {quelleData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={quelleData}
                    cx="50%"
                    cy="50%"
                    outerRadius={130}
                    dataKey="value"
                    nameKey="name"
                    label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                    labelLine={true}
                  >
                    {quelleData.map((_, i) => (
                      <Cell key={i} fill={blues[i % blues.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <p style={{ color: '#9ca3af', textAlign: 'center', paddingTop: '40px' }}>Keine Daten</p>
            )}
          </div>
        </div>
      </div>

      {/* Top Kategorien - Vertical Bar */}
      <div className="card" style={{ marginTop: '16px' }}>
        <div className="card-header">
          <h2>Top Kategorien</h2>
        </div>
        <div style={{ padding: '15px 20px', height: '350px' }}>
          {kategorienData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={kategorienData} margin={{ top: 5, right: 30, left: 20, bottom: 50 }}>
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 11, angle: -35, textAnchor: 'end' }}
                  interval={0}
                  height={70}
                />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" name="Leistungen" radius={[4, 4, 0, 0]}>
                  {kategorienData.map((_, i) => (
                    <Cell key={i} fill={greens[i % greens.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p style={{ color: '#9ca3af', textAlign: 'center', paddingTop: '40px' }}>Keine Daten</p>
          )}
        </div>
      </div>

      {/* Map */}
      <div className="card" style={{ marginTop: '16px' }}>
        <div className="card-header">
          <h2>Karte der Liegenschaften ({validMapProps.length})</h2>
        </div>
        <div style={{ padding: '15px 20px' }}>
          <div style={{ height: '450px', borderRadius: '8px', overflow: 'hidden' }}>
            <MapContainer
              center={mapCenter}
              zoom={mapZoom}
              style={{ height: '100%', width: '100%' }}
              scrollWheelZoom={true}
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              {validMapProps.map((p, i) => {
                const lat = p.lat || p.latitude
                const lng = p.lng || p.lon || p.longitude
                return (
                  <Marker key={p.id || i} position={[lat, lng]} icon={greenIcon}>
                    <Popup>
                      <div>
                        <strong>{p.liegenschaft || p.name || 'Liegenschaft'}</strong>
                        {p.kunde && <div style={{ fontSize: '12px', color: '#6b7280' }}>{p.kunde}</div>}
                        {p.stadtteil && <div style={{ fontSize: '12px', color: '#6b7280' }}>{p.stadtteil}</div>}
                        {(p.ve_block || p.ve) && <div style={{ fontSize: '12px' }}>VE: {p.ve_block || p.ve}</div>}
                      </div>
                    </Popup>
                  </Marker>
                )
              })}
            </MapContainer>
          </div>
        </div>
      </div>
    </div>
  )
}
