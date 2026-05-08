import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

import { API_BASE, apiFetch } from '../config'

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

// Annotationen auf Karte rendern
function renderAnnotations(map, anns) {
  const layer = L.layerGroup().addTo(map)
  anns.forEach(ann => {
    const geo = ann.geojson
    const style = ann.style_json || {}
    let lyr

    if (ann.annotation_type === 'Symbol' && geo.properties?.symbol) {
      const [lng, lat] = geo.geometry.coordinates
      lyr = L.marker([lat, lng], {
        icon: L.divIcon({
          className: '',
          html: `<div style="font-size:20px;text-shadow:0 1px 2px rgba(0,0,0,0.4)" title="${geo.properties.label || ''}">${geo.properties.symbol}</div>`,
          iconSize: [24, 24], iconAnchor: [12, 12],
        })
      })
    } else if (ann.annotation_type === 'Circle' && geo.properties?.radius) {
      const [lng, lat] = geo.geometry.coordinates
      lyr = L.circle([lat, lng], { radius: geo.properties.radius, ...style, interactive: false })
    } else if ((ann.annotation_type === 'Text' || ann.annotation_type === 'Beschriftung') && geo.properties?.text) {
      const [lng, lat] = geo.geometry.coordinates
      lyr = L.marker([lat, lng], {
        icon: L.divIcon({
          className: '',
          html: `<div style="background:rgba(31,41,55,0.85);color:#e5e7eb;padding:3px 6px;border-radius:3px;font-size:11px;white-space:nowrap;border:1px solid ${style.color || '#374151'}">${geo.properties.text}</div>`,
        })
      })
    } else {
      const layers = L.geoJSON(geo, { style: () => ({ ...style, interactive: false }) }).getLayers()
      lyr = layers[0]
    }

    if (lyr) {
      if (ann.label) lyr.bindTooltip(ann.label, { direction: 'top', offset: [0, -8] })
      lyr.addTo(layer)
    }
  })
  return layer
}

export default function MapPage({ property, properties }) {
  const mapRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const markersRef = useRef([])
  const annotationLayerRef = useRef(null)
  const [allProperties, setAllProperties] = useState([])
  const [annotations, setAnnotations] = useState([])
  const [loading, setLoading] = useState(true)

  const selectedPropBasic = properties?.find(p => p.id.toString() === property)
  const selectedPropMap = allProperties.find(p => p.id.toString() === property)
  const selectedProp = selectedPropMap || selectedPropBasic

  // Fetch all properties
  useEffect(() => {
    apiFetch(`${API_BASE}/map_properties`)
      .then(res => res.json())
      .then(data => { setAllProperties(data); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  // Annotationen laden
  useEffect(() => {
    if (property) {
      // Annotationen für ausgewählte Liegenschaft
      apiFetch(`${API_BASE}/map_annotations/${property}`)
        .then(res => res.json())
        .then(data => setAnnotations(data))
        .catch(() => setAnnotations([]))
    } else {
      // Alle Annotationen
      apiFetch(`${API_BASE}/map_annotations_bulk`)
        .then(res => res.json())
        .then(data => setAnnotations(data))
        .catch(() => setAnnotations([]))
    }
  }, [property])

  // Initialize map
  useEffect(() => {
    if (loading || mapInstanceRef.current) return

    const center = selectedProp?.lat && selectedProp?.lng
      ? [selectedProp.lat, selectedProp.lng]
      : [53.5511, 9.9937]
    const zoom = selectedProp?.lat ? 16 : 12

    const map = L.map(mapRef.current, { zoomControl: true }).setView(center, zoom)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap',
      maxZoom: 19
    }).addTo(map)

    mapInstanceRef.current = map

    // Fix: Leaflet braucht korrekte Container-Größe
    setTimeout(() => map.invalidateSize(), 100)
    setTimeout(() => map.invalidateSize(), 500)

    return () => {
      map.remove()
      mapInstanceRef.current = null
    }
  }, [loading])

  // Update markers + annotations when data changes
  useEffect(() => {
    const map = mapInstanceRef.current
    if (!map || allProperties.length === 0) return

    // Clear old markers
    markersRef.current.forEach(m => m.remove())
    markersRef.current = []

    // Clear old annotations
    if (annotationLayerRef.current) {
      annotationLayerRef.current.remove()
      annotationLayerRef.current = null
    }

    // Annotationen rendern
    if (annotations.length > 0) {
      annotationLayerRef.current = renderAnnotations(map, annotations)
    }

    const selected = allProperties.find(p => p.id.toString() === property)

    if (selected?.lat && selected?.lng) {
      const annCount = annotations.length

      const marker = L.marker([selected.lat, selected.lng], { icon: greenIcon }).addTo(map)
      marker.bindPopup(`
        <div style="min-width:200px;color:#1e293b;font-family:system-ui,sans-serif">
          <strong style="font-size:14px;display:block;margin-bottom:4px">${escapeHtml(selected.name)}</strong>
          <div style="font-size:12px;color:#64748b">${escapeHtml(selected.kunde)}</div>
          ${selected.district ? `<div style="font-size:11px;color:#94a3b8;margin-top:2px">📍 ${escapeHtml(selected.district)}</div>` : ''}
          <div style="margin-top:8px;font-size:12px;color:#059669;font-weight:600">🌿 ${selected.task_count} Aufgaben</div>
          ${annCount > 0 ? `<div style="font-size:11px;color:#d97706;margin-top:2px">📐 ${annCount} Einzeichnungen</div>` : ''}
        </div>
      `)
      marker.openPopup()

      const circle = L.circle([selected.lat, selected.lng], {
        radius: 100, color: '#10b981', fillColor: '#10b981', fillOpacity: 0.12, weight: 2
      }).addTo(map)
      markersRef.current.push(circle)
      markersRef.current.push(marker)

      map.flyTo([selected.lat, selected.lng], 17, { duration: 1 })
    } else {
      allProperties.forEach(prop => {
        const marker = L.marker([prop.lat, prop.lng], { icon: blueIcon }).addTo(map)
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

      if (allProperties.length > 0) {
        const bounds = L.latLngBounds(allProperties.map(p => [p.lat, p.lng]))
        map.fitBounds(bounds, { padding: [30, 30] })
      }
    }
  }, [allProperties, property, annotations])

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
    <div style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, display: 'flex', flexDirection: 'column' }}>
      <div style={{
        padding: '10px 16px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
        flexShrink: 0,
        background: 'rgba(10,10,15,0.9)',
        zIndex: 1,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '15px', fontWeight: 700, color: '#f1f5f9' }}>Karte</span>
          <span style={{
            background: 'rgba(99,102,241,0.12)', color: '#a5b4fc',
            padding: '2px 8px', borderRadius: '8px', fontSize: '11px', fontWeight: 600
          }}>
            {selectedProp ? '1 Standort' : `${allProperties.length} Standorte`}
          </span>
          {annotations.length > 0 && (
            <span style={{
              background: 'rgba(245,158,11,0.12)', color: '#f59e0b',
              padding: '2px 8px', borderRadius: '8px', fontSize: '11px', fontWeight: 600
            }}>
              {annotations.length} Einzeichnungen
            </span>
          )}
        </div>
        {selectedProp && (
          <span style={{
            background: 'rgba(16,185,129,0.15)', color: '#10b981',
            padding: '4px 10px', borderRadius: '12px', fontSize: '12px', fontWeight: 600,
            maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap'
          }}>
            📍 {selectedProp.name}
          </span>
        )}
      </div>
      <div ref={mapRef} style={{ flex: 1, width: '100%' }} />
      {selectedProp && (
        <div style={{
          padding: '8px 16px',
          borderTop: '1px solid rgba(255,255,255,0.06)',
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          flexShrink: 0,
          background: 'rgba(10,10,15,0.9)',
        }}>
          <span style={{ color: '#10b981', fontSize: '13px' }}>📍</span>
          <span style={{ color: '#e2e8f0', fontSize: '13px', fontWeight: 600 }}>{selectedProp.lat?.toFixed(4)}, {selectedProp.lng?.toFixed(4)}</span>
        </div>
      )}
    </div>
  )
}
