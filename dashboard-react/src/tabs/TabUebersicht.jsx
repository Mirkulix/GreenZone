import { useState, useEffect } from 'react'
import { api } from '../api'

export default function TabUebersicht({ selectedKunde, selectedLiegenschaft, customers, properties }) {
  const [tasks, setTasks] = useState([])
  const [photos, setPhotos] = useState([])
  const [loading, setLoading] = useState(false)
  const [stats, setStats] = useState({ kunden: 0, liegenschaften: 0, leistungen: 0 })
  const [allProperties, setAllProperties] = useState([])
  const [lightbox, setLightbox] = useState(null)

  // Fetch stats for welcome view
  useEffect(() => {
    if (!selectedKunde) {
      api.getStats()
        .then(s => setStats({
          kunden: s.total_kunden || s.kunden || customers.length || 0,
          liegenschaften: s.total_liegenschaften || s.liegenschaften || 0,
          leistungen: s.total_leistungen || s.leistungen || 0
        }))
        .catch(() => setStats({ kunden: customers.length, liegenschaften: 0, leistungen: 0 }))
    }
  }, [selectedKunde, customers])

  // Fetch properties for selected kunde (when no liegenschaft selected)
  useEffect(() => {
    if (selectedKunde && !selectedLiegenschaft) {
      api.getProperties(selectedKunde.id || selectedKunde.kunde_id)
        .then(setAllProperties)
        .catch(() => setAllProperties([]))
    }
  }, [selectedKunde, selectedLiegenschaft])

  // Fetch tasks and photos for selected liegenschaft
  useEffect(() => {
    if (selectedLiegenschaft) {
      setLoading(true)
      const lid = selectedLiegenschaft.id || selectedLiegenschaft.liegenschaft_id
      Promise.all([
        api.getTasks(lid).catch(() => []),
        api.getPhotos(lid).catch(() => [])
      ]).then(([t, p]) => {
        setTasks(t)
        setPhotos(p)
        setLoading(false)
      })
    } else {
      setTasks([])
      setPhotos([])
    }
  }, [selectedLiegenschaft])

  // Welcome view
  if (!selectedKunde) {
    return (
      <div className="tab-content">
        <div className="card">
          <div className="card-header">
            <h2>Willkommen beim Hohenberg Pflegemanager</h2>
          </div>
          <p style={{ padding: '0 20px 10px', color: '#6b7280' }}>
            Bitte einen Kunden aus der Seitenleiste auswaehlen, um die zugehoerigen Liegenschaften und Leistungen einzusehen.
          </p>
        </div>

        <div className="metrics-grid">
          <div className="metric-card">
            <div className="metric-value">{stats.kunden}</div>
            <div className="metric-label">Kunden</div>
          </div>
          <div className="metric-card">
            <div className="metric-value">{stats.liegenschaften}</div>
            <div className="metric-label">Liegenschaften</div>
          </div>
          <div className="metric-card">
            <div className="metric-value">{stats.leistungen}</div>
            <div className="metric-label">Leistungen</div>
          </div>
        </div>
      </div>
    )
  }

  // Kunde selected, no liegenschaft -> show properties table
  if (!selectedLiegenschaft) {
    const propsToShow = properties && properties.length > 0 ? properties : allProperties
    return (
      <div className="tab-content">
        <div className="card">
          <div className="card-header">
            <h2>Liegenschaften von {selectedKunde.name || selectedKunde.kunde_name || 'Kunde'}</h2>
          </div>
          <div className="data-table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Liegenschaft</th>
                  <th>VE / Block</th>
                  <th>WE</th>
                  <th>Stadtteil</th>
                  <th>Kostenstelle</th>
                  <th>Quelle</th>
                </tr>
              </thead>
              <tbody>
                {propsToShow.length === 0 ? (
                  <tr><td colSpan={6} style={{ textAlign: 'center', padding: '20px', color: '#9ca3af' }}>Keine Liegenschaften gefunden</td></tr>
                ) : (
                  propsToShow.map((p, i) => (
                    <tr key={p.id || p.liegenschaft_id || i}>
                      <td>{p.liegenschaft || p.name || '-'}</td>
                      <td>{p.ve_block || p.ve || '-'}</td>
                      <td>{p.we || '-'}</td>
                      <td>{p.stadtteil || '-'}</td>
                      <td>{p.kostenstelle || '-'}</td>
                      <td>{p.quelle || '-'}</td>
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

  // Liegenschaft selected -> detail view
  if (loading) {
    return (
      <div className="tab-content" style={{ display: 'flex', justifyContent: 'center', padding: '60px' }}>
        <div className="spinner" />
      </div>
    )
  }

  // Group tasks by kategorie
  const grouped = {}
  tasks.forEach(t => {
    const kat = t.kategorie || t.category || 'Sonstige'
    if (!grouped[kat]) grouped[kat] = []
    grouped[kat].push(t)
  })

  const prop = selectedLiegenschaft
  const BASE = `http://${window.location.hostname}:8510`

  return (
    <div className="tab-content">
      {/* Info Card */}
      <div className="card">
        <div className="card-header">
          <h2>{prop.liegenschaft || prop.name || 'Liegenschaft'}</h2>
        </div>
        <div style={{ padding: '15px 20px' }}>
          <div className="info-row">
            <strong>Kunde:</strong> {selectedKunde.name || selectedKunde.kunde_name || '-'}
          </div>
          <div className="info-row">
            <strong>VE / Block / WE:</strong> {prop.ve_block || prop.ve || '-'} / {prop.we || '-'}
          </div>
          <div className="info-row">
            <strong>Stadtteil:</strong> {prop.stadtteil || '-'}
          </div>
          <div className="info-row">
            <strong>Kostenstelle:</strong> {prop.kostenstelle || '-'}
          </div>
          <div className="info-row">
            <strong>Quelle:</strong> {prop.quelle || '-'}
          </div>
          <div className="info-row">
            <strong>Leistungen:</strong> {tasks.length}
          </div>
        </div>
      </div>

      {/* Leistungen grouped by Kategorie */}
      <div className="card" style={{ marginTop: '16px' }}>
        <div className="card-header">
          <h2>Leistungen ({tasks.length})</h2>
        </div>
        <div style={{ padding: '15px 20px' }}>
          {Object.keys(grouped).length === 0 ? (
            <p style={{ color: '#9ca3af', textAlign: 'center' }}>Keine Leistungen vorhanden</p>
          ) : (
            Object.entries(grouped).map(([kat, items]) => (
              <div key={kat} style={{ marginBottom: '16px' }}>
                <div className="kat-header">{kat} ({items.length})</div>
                {items.map((t, i) => (
                  <div className="leistung-item" key={t.id || i}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                      <div>
                        <div className="leistung-aufgabe">{t.aufgabe || t.leistung || t.task || '-'}</div>
                        {(t.anmerkung || t.anm || t.bemerkung) && (
                          <div className="leistung-anm">{t.anmerkung || t.anm || t.bemerkung}</div>
                        )}
                      </div>
                      {(t.frequenz || t.frequency || t.haeufigkeit) && (
                        <span className="freq-badge">{t.frequenz || t.frequency || t.haeufigkeit}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ))
          )}
        </div>
      </div>

      {/* Photo Gallery */}
      {photos.length > 0 && (
        <div className="card" style={{ marginTop: '16px' }}>
          <div className="card-header">
            <h2>Fotos ({photos.length})</h2>
          </div>
          <div className="photo-grid" style={{ padding: '15px 20px' }}>
            {photos.map((photo, i) => {
              const src = photo.url
                ? (photo.url.startsWith('http') ? photo.url : `${BASE}${photo.url}`)
                : photo.path
                  ? `${BASE}/api/photo_file/${encodeURIComponent(photo.path)}`
                  : null
              if (!src) return null
              return (
                <img
                  key={photo.id || i}
                  src={src}
                  alt={photo.name || photo.dateiname || `Foto ${i + 1}`}
                  style={{ cursor: 'pointer', borderRadius: '8px', objectFit: 'cover', width: '100%', height: '180px' }}
                  onClick={() => setLightbox(src)}
                  onError={e => { e.target.style.display = 'none' }}
                />
              )
            })}
          </div>
        </div>
      )}

      {/* Lightbox */}
      {lightbox && (
        <div
          onClick={() => setLightbox(null)}
          style={{
            position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
            background: 'rgba(0,0,0,0.8)', display: 'flex', alignItems: 'center',
            justifyContent: 'center', zIndex: 9999, cursor: 'pointer'
          }}
        >
          <img
            src={lightbox}
            alt="Vergroesserung"
            style={{ maxWidth: '90vw', maxHeight: '90vh', borderRadius: '8px' }}
          />
        </div>
      )}
    </div>
  )
}
