import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Fix default marker icons for Leaflet + Vite
delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

import { API_BASE } from '../config'

const greenIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-green.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
  iconSize: [25, 41], iconAnchor: [12, 41], popupAnchor: [1, -34], shadowSize: [41, 41]
})

const blueIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-blue.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
  iconSize: [25, 41], iconAnchor: [12, 41], popupAnchor: [1, -34], shadowSize: [41, 41]
})

function escapeHtml(str) {
  if (!str) return ''
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')
}

export default function MapPage({ property, properties }) {
  const mapRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const markersRef = useRef([])
  const [allProperties, setAllProperties] = useState([])
  const [loading, setLoading] = useState(true)

  const selectedPropBasic = properties?.find(p => p.id.toString() === property)
  // Use allProperties for coordinates (properties from parent don't have lat/lng)
  const selectedPropMap = allProperties.find(p => p.id.toString() === property)
  const selectedProp = selectedPropMap || selectedPropBasic

  // Fetch all properties
  useEffect(() => {
    fetch(`${API_BASE}/map_properties`)
      .then(res => res.json())
      .then(data => { setAllProperties(data); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  // Initialize map
  useEffect(() => {
    if (loading || mapInstanceRef.current) return

    const center = selectedProp?.lat && selectedProp?.lng
      ? [selectedProp.lat, selectedProp.lng]
      : [53.5511, 9.9937]
    const zoom = selectedProp?.lat ? 16 : 12

    const map = L.map(mapRef.current, { zoomControl: true }).setView(center, zoom)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19
    }).addTo(map)

    mapInstanceRef.current = map

    return () => {
      map.remove()
      mapInstanceRef.current = null
    }
  }, [loading])

  // Update markers when data changes
  useEffect(() => {
    const map = mapInstanceRef.current
    if (!map || allProperties.length === 0) return

    // Clear old markers
    markersRef.current.forEach(m => m.remove())
    markersRef.current = []

    const selected = allProperties.find(p => p.id.toString() === property)

    if (selected?.lat && selected?.lng) {
      // Only show selected property
      const marker = L.marker([selected.lat, selected.lng], {
        icon: greenIcon
      }).addTo(map)

      marker.bindPopup(`
        <div style="min-width:200px;color:#1e293b;font-family:system-ui,sans-serif">
          <strong style="font-size:14px;display:block;margin-bottom:4px">${escapeHtml(selected.name)}</strong>
          <div style="font-size:12px;color:#64748b">${escapeHtml(selected.kunde)}</div>
          ${selected.district ? `<div style="font-size:11px;color:#94a3b8;margin-top:2px">📍 ${escapeHtml(selected.district)}</div>` : ''}
          <div style="margin-top:8px;font-size:12px;color:#059669;font-weight:600">🌿 ${selected.task_count} Aufgaben</div>
        </div>
      `)
      marker.openPopup()

      const circle = L.circle([selected.lat, selected.lng], {
        radius: 100,
        color: '#10b981',
        fillColor: '#10b981',
        fillOpacity: 0.12,
        weight: 2
      }).addTo(map)
      markersRef.current.push(circle)
      markersRef.current.push(marker)

      map.flyTo([selected.lat, selected.lng], 17, { duration: 1 })
    } else {
      // No selection — show all properties
      allProperties.forEach(prop => {
        const marker = L.marker([prop.lat, prop.lng], {
          icon: blueIcon
        }).addTo(map)

        marker.bindPopup(`
          <div style="min-width:200px;color:#1e293b;font-family:system-ui,sans-serif">
            <strong style="font-size:14px;display:block;margin-bottom:4px">${escapeHtml(prop.name)}</strong>
            <div style="font-size:12px;color:#64748b">${escapeHtml(prop.kunde)}</div>
            ${prop.district ? `<div style="font-size:11px;color:#94a3b8;margin-top:2px">📍 ${escapeHtml(prop.district)}</div>` : ''}
            <div style="margin-top:8px;font-size:12px;color:#059669;font-weight:600">🌿 ${prop.task_count} Aufgaben</div>
          </div>
        `)
        markersRef.current.push(marker)
      })

      // Fit bounds to all markers
      if (allProperties.length > 0) {
        const bounds = L.latLngBounds(allProperties.map(p => [p.lat, p.lng]))
        map.fitBounds(bounds, { padding: [30, 30] })
      }
    }
  }, [allProperties, property])

  if (loading) {
    return (
      <div className="page-content">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '16rem' }}>
          <span style={{ color: '#94a3b8', fontSize: '14px' }}>Karte wird geladen...</span>
        </div>
      </div>
    )
  }

  return (
    <div className="page-content" style={{ padding: 0, display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{
        padding: '10px 16px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
        flexShrink: 0
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '15px', fontWeight: 700, color: '#f1f5f9' }}>Karte</span>
          <span style={{
            background: 'rgba(99,102,241,0.12)',
            color: '#a5b4fc',
            padding: '2px 8px',
            borderRadius: '8px',
            fontSize: '11px',
            fontWeight: 600
          }}>
            {selectedProp ? '1 Standort' : `${allProperties.length} Standorte`}
          </span>
        </div>
        {selectedProp && (
          <span style={{
            background: 'rgba(16,185,129,0.15)',
            color: '#10b981',
            padding: '4px 10px',
            borderRadius: '12px',
            fontSize: '12px',
            fontWeight: 600,
            maxWidth: '180px',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap'
          }}>
            📍 {selectedProp.name}
          </span>
        )}
      </div>
      <div ref={mapRef} style={{ flex: 1, minHeight: 'calc(100dvh - 180px)', width: '100%' }} />
      {selectedProp && (
        <div style={{
          padding: '10px 16px',
          borderTop: '1px solid rgba(255,255,255,0.06)',
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          flexShrink: 0
        }}>
          <span style={{ color: '#10b981', fontSize: '13px' }}>📍</span>
          <span style={{ color: '#e2e8f0', fontSize: '13px', fontWeight: 600 }}>{selectedProp.lat?.toFixed(4)}, {selectedProp.lng?.toFixed(4)}</span>
        </div>
      )}
    </div>
  )
}
