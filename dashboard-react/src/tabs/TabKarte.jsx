import { useState, useEffect, useRef, useCallback } from 'react'
import { Search, Undo2, Redo2, MapPin, Layers, Move, Info, Pencil, Type, MousePointer2, Trash2, Copy, GripVertical } from 'lucide-react'
import { api } from '../api'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import '@geoman-io/leaflet-geoman-free'
import '@geoman-io/leaflet-geoman-free/dist/leaflet-geoman.css'

const COLORS = ['#10b981', '#3b82f6', '#ef4444', '#f59e0b', '#8b5cf6', '#ec4899', '#f97316', '#1e293b']
const LINE_WIDTHS = [2, 3, 5, 8]

// Zeichenwerkzeuge
const DRAW_TOOLS = [
  { id: 'Polygon', label: 'Polygon (Fläche)', icon: '⬠', desc: 'Geschlossenes Polygon zeichnen — Klick für jeden Eckpunkt, erster Punkt zum Schließen', shape: 'Polygon' },
  { id: 'FreehandPolygon', label: 'Freihand-Fläche', icon: '🌿', desc: 'Geschlossene Fläche freihand zeichnen — wird automatisch geschlossen', shape: 'Polygon', freehand: true },
  { id: 'Rectangle', label: 'Rechteck', icon: '📐', desc: 'Rechteckige Fläche aufziehen', shape: 'Rectangle' },
  { id: 'Circle', label: 'Kreis', icon: '⭕', desc: 'Kreis aufziehen — Mittelpunkt klicken, Radius ziehen', shape: 'Circle' },
  { id: 'Line', label: 'Linie / Weg', icon: '〰️', desc: 'Linie zeichnen — Klick für jeden Punkt, Doppelklick zum Beenden', shape: 'Line' },
  { id: 'Freehand', label: 'Freihand-Stift', icon: '✏️', desc: 'Freihand zeichnen — Maus gedrückt halten und zeichnen', shape: 'Line', freehand: true },
  { id: 'Marker', label: 'Markierung', icon: '📍', desc: 'Einzelnen Punkt setzen', shape: 'Marker' },
  { id: 'Text', label: 'Beschriftung', icon: '🏷️', desc: 'Text auf die Karte schreiben', shape: 'Text' },
]

// Bearbeitungsmodi
const EDIT_MODES = [
  { id: 'select', label: 'Auswählen', icon: MousePointer2, desc: 'Annotation anklicken zum Auswählen' },
  { id: 'move', label: 'Verschieben', icon: GripVertical, desc: 'Ausgewählte Annotation verschieben' },
  { id: 'copy', label: 'Kopieren', icon: Copy, desc: 'Ausgewählte Annotation duplizieren' },
  { id: 'delete', label: 'Löschen', icon: Trash2, desc: 'Ausgewählte Annotation löschen' },
]

const GARDEN_SYMBOLS = [
  { emoji: '🌳', label: 'Baum' },
  { emoji: '🌲', label: 'Nadelbaum' },
  { emoji: '🌸', label: 'Blumenbeet' },
  { emoji: '🌿', label: 'Rasen' },
  { emoji: '🪴', label: 'Pflanzung' },
  { emoji: '🚿', label: 'Wasserhahn' },
  { emoji: '🔌', label: 'Steckdose' },
  { emoji: '🗑️', label: 'Mülltonne' },
  { emoji: '🅿️', label: 'Parkplatz' },
  { emoji: '🏠', label: 'Gebäude' },
  { emoji: '🚧', label: 'Baustelle' },
  { emoji: '⚠️', label: 'Achtung' },
  { emoji: '🪨', label: 'Stein/Fels' },
  { emoji: '🪵', label: 'Holz/Kompost' },
  { emoji: '💧', label: 'Entwässerung' },
  { emoji: '🔧', label: 'Wartung' },
]

export default function TabKarte() {
  const mapRef = useRef(null)
  const mapInstance = useRef(null)
  const markerLayer = useRef(null)
  const annotationLayer = useRef(null)

  const [allProps, setAllProps] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [annotations, setAnnotations] = useState([])
  const [search, setSearch] = useState('')
  const [undoStack, setUndoStack] = useState([])
  const [redoStack, setRedoStack] = useState([])
  const [drawColor, setDrawColor] = useState('#3b82f6')
  const [lineWidth, setLineWidth] = useState(3)
  const [activeTool, setActiveTool] = useState(null)
  const [editMode, setEditMode] = useState(null) // 'select' | 'move' | 'copy' | 'delete'
  const [selectedAnnotation, setSelectedAnnotation] = useState(null) // ausgewählte Annotation
  const [symbolMode, setSymbolMode] = useState(null)
  const [msg, setMsg] = useState(null)
  const [mapReady, setMapReady] = useState(false)
  const [showLabels, setShowLabels] = useState(true)
  const [showHelp, setShowHelp] = useState(false)

  // Lade Properties
  useEffect(() => {
    api.getMapProperties().then(setAllProps).catch(() => {})
  }, [])

  // Map initialisieren
  useEffect(() => {
    if (!mapRef.current || mapInstance.current) return
    const map = L.map(mapRef.current, { zoomControl: true }).setView([53.5511, 9.9937], 12)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap', maxZoom: 19,
    }).addTo(map)

    markerLayer.current = L.layerGroup().addTo(map)
    annotationLayer.current = L.layerGroup().addTo(map)

    // Geoman Controls verstecken — wir nutzen unsere eigene Toolbar
    map.pm.addControls({
      position: 'topleft',
      drawMarker: false, drawCircle: false, drawPolygon: false,
      drawRectangle: false, drawPolyline: false, drawText: false,
      drawCircleMarker: false, editMode: false, dragMode: false,
      cutPolygon: false, removalMode: false,
    })

    map.pm.setGlobalOptions({ snappable: true, snapDistance: 15 })
    mapInstance.current = map
    setMapReady(true)

    return () => { map.remove(); mapInstance.current = null; setMapReady(false) }
  }, [])

  // Zeichenfarbe + Stärke aktualisieren
  useEffect(() => {
    if (!mapInstance.current) return
    mapInstance.current.pm.setGlobalOptions({
      pathOptions: { color: drawColor, fillColor: drawColor, fillOpacity: 0.25, weight: lineWidth },
    })
  }, [drawColor, lineWidth, mapReady])

  // Geoman Create Event
  useEffect(() => {
    const map = mapInstance.current
    if (!map || !mapReady) return

    const onCreate = (e) => {
      if (!selectedId) {
        showMsg('error', 'Bitte zuerst eine Liegenschaft auswählen!')
        map.removeLayer(e.layer)
        return
      }
      const geojson = e.layer.toGeoJSON()
      const type = e.shape
      if (type === 'Circle') geojson.properties.radius = e.layer.getRadius()
      if (type === 'Text') geojson.properties.text = e.layer.pm?.getText?.() || ''

      const style = { color: drawColor, fillColor: drawColor, fillOpacity: 0.25, weight: lineWidth }
      api.createMapAnnotation({
        liegenschaft_id: selectedId, geojson, annotation_type: type === 'Line' && activeTool === 'Freehand' ? 'Freehand' : type,
        label: '', style_json: style,
      }).then(res => {
        pushUndo({ type: 'create', annotationId: res.id })
        map.removeLayer(e.layer)
        loadAnnotations(selectedId)
        setActiveTool(null)
        showMsg('success', `${type} gespeichert`)
      }).catch(err => showMsg('error', err.message))
    }

    map.on('pm:create', onCreate)
    return () => map.off('pm:create', onCreate)
  }, [mapReady, selectedId, drawColor])

  // Symbol-Platzierung per Klick
  useEffect(() => {
    const map = mapInstance.current
    if (!map || !symbolMode) return

    const onClick = (e) => {
      if (!selectedId) {
        showMsg('error', 'Bitte zuerst eine Liegenschaft auswählen!')
        setSymbolMode(null)
        return
      }
      const { lat, lng } = e.latlng
      const geojson = {
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [lng, lat] },
        properties: { symbol: symbolMode.emoji, label: symbolMode.label },
      }
      const style = { color: drawColor }
      api.createMapAnnotation({
        liegenschaft_id: selectedId, geojson, annotation_type: 'Symbol',
        label: symbolMode.label, style_json: style,
      }).then(res => {
        pushUndo({ type: 'create', annotationId: res.id })
        loadAnnotations(selectedId)
        showMsg('success', `${symbolMode.label} platziert`)
        setSymbolMode(null)
      }).catch(err => showMsg('error', err.message))
    }

    map.on('click', onClick)
    map.getContainer().style.cursor = 'crosshair'
    return () => { map.off('click', onClick); map.getContainer().style.cursor = '' }
  }, [symbolMode, selectedId, drawColor, mapReady])

  // Zeichentool aktivieren
  const startDrawing = (tool) => {
    const map = mapInstance.current
    if (!map) return
    if (!selectedId) { showMsg('error', 'Bitte zuerst eine Liegenschaft auswählen!'); return }
    setSymbolMode(null)
    setEditMode(null)
    setSelectedAnnotation(null)
    map.pm.disableGlobalEditMode()
    map.pm.disableGlobalDragMode()
    map.pm.disableDraw()

    if (activeTool === tool.id) {
      setActiveTool(null)
      return
    }

    setActiveTool(tool.id)
    const opts = {
      pathOptions: { color: drawColor, fillColor: drawColor, fillOpacity: 0.25, weight: lineWidth },
    }
    if (tool.freehand) opts.freehand = true
    map.pm.enableDraw(tool.shape, opts)
  }

  // Bearbeitungsmodus aktivieren
  const startEditMode = (mode) => {
    const map = mapInstance.current
    if (!map) return
    map.pm.disableDraw()
    setActiveTool(null)
    setSymbolMode(null)

    if (editMode === mode) {
      setEditMode(null)
      setSelectedAnnotation(null)
      map.pm.disableGlobalEditMode()
      map.pm.disableGlobalDragMode()
      return
    }

    setEditMode(mode)

    if (mode === 'move') {
      map.pm.enableGlobalDragMode()
      showMsg('info', 'Klicke eine Annotation und verschiebe sie')
    } else if (mode === 'select') {
      map.pm.disableGlobalDragMode()
      map.pm.disableGlobalEditMode()
      showMsg('info', 'Klicke eine Annotation zum Auswählen')
    } else if (mode === 'delete') {
      showMsg('info', 'Klicke eine Annotation zum Löschen')
    } else if (mode === 'copy') {
      showMsg('info', 'Wähle zuerst eine Annotation aus, dann klicke "Kopieren"')
    }
  }

  // Kopieren der ausgewählten Annotation
  const copySelected = async () => {
    if (!selectedAnnotation || !selectedId) { showMsg('error', 'Keine Annotation ausgewählt'); return }
    const ann = selectedAnnotation
    const geo = JSON.parse(JSON.stringify(ann.geojson))
    // Leicht versetzen
    if (geo.geometry.type === 'Point') {
      geo.geometry.coordinates[0] += 0.0002
      geo.geometry.coordinates[1] += 0.0002
    } else if (geo.geometry.coordinates) {
      const shift = (coords) => {
        if (typeof coords[0] === 'number') return [coords[0] + 0.0002, coords[1] + 0.0002]
        return coords.map(shift)
      }
      geo.geometry.coordinates = shift(geo.geometry.coordinates)
    }
    try {
      const res = await api.createMapAnnotation({
        liegenschaft_id: selectedId, geojson: geo,
        label: ann.label ? ann.label + ' (Kopie)' : '',
        annotation_type: ann.annotation_type, style_json: ann.style_json || {},
      })
      pushUndo({ type: 'create', annotationId: res.id })
      loadAnnotations(selectedId)
      showMsg('success', 'Annotation kopiert')
    } catch (err) { showMsg('error', err.message) }
  }

  // Löschen der ausgewählten Annotation
  const deleteSelected = async () => {
    if (!selectedAnnotation) { showMsg('error', 'Keine Annotation ausgewählt'); return }
    pushUndo({ type: 'delete', annotation: selectedAnnotation })
    try {
      await api.deleteMapAnnotation(selectedAnnotation.id)
      setSelectedAnnotation(null)
      loadAnnotations(selectedId)
      showMsg('success', 'Annotation gelöscht')
    } catch (err) { showMsg('error', err.message) }
  }

  // Alles zurücksetzen wenn Liegenschaft wechselt
  useEffect(() => {
    if (mapInstance.current) {
      mapInstance.current.pm.disableDraw()
      mapInstance.current.pm.disableGlobalEditMode()
      mapInstance.current.pm.disableGlobalDragMode()
      setActiveTool(null)
      setSymbolMode(null)
      setEditMode(null)
      setSelectedAnnotation(null)
    }
  }, [selectedId])

  // Marker rendern
  useEffect(() => {
    if (!markerLayer.current || allProps.length === 0) return
    markerLayer.current.clearLayers()

    allProps.forEach(p => {
      if (!p.lat || !p.lng) return
      const isSel = p.id === selectedId
      const shortName = (p.name || '').length > 25 ? (p.name || '').substring(0, 23) + '...' : (p.name || '')

      // Marker mit dauerhaftem Label
      const icon = L.divIcon({
        className: '',
        html: `<div style="display:flex;align-items:center;gap:4px;cursor:pointer;white-space:nowrap">
          <div style="width:${isSel ? 14 : 10}px;height:${isSel ? 14 : 10}px;border-radius:50%;background:${isSel ? '#3b82f6' : '#10b981'};border:${isSel ? 3 : 2}px solid ${isSel ? '#1d4ed8' : '#065f46'};box-shadow:0 0 ${isSel ? 8 : 4}px rgba(${isSel ? '59,130,246' : '16,185,129'},0.5);flex-shrink:0"></div>
          ${showLabels ? `<div style="background:${isSel ? 'rgba(29,78,216,0.9)' : 'rgba(17,24,39,0.85)'};color:${isSel ? '#fff' : '#d1d5db'};padding:1px 6px;border-radius:3px;font-size:${isSel ? 11 : 10}px;font-weight:${isSel ? 700 : 400};font-family:system-ui;border:1px solid ${isSel ? '#3b82f6' : '#374151'};max-width:200px;overflow:hidden;text-overflow:ellipsis">${shortName}</div>` : ''}
        </div>`,
        iconSize: [showLabels ? 220 : (isSel ? 20 : 14), isSel ? 20 : 14],
        iconAnchor: [isSel ? 10 : 7, isSel ? 10 : 7],
      })
      const marker = L.marker([p.lat, p.lng], { icon, draggable: true })

      // Ausführlicher Tooltip beim Hover
      marker.bindTooltip(`
        <div style="font-family:system-ui;line-height:1.4">
          <strong>${(p.name || '').replace(/</g,'&lt;')}</strong><br/>
          <span style="color:#64748b">${(p.kunde || '').replace(/</g,'&lt;')}</span><br/>
          ${p.district ? `<span style="color:#94a3b8">${p.district}</span><br/>` : ''}
          <span style="color:#059669">${p.task_count || 0} Aufgaben</span><br/>
          <em style="color:#94a3b8;font-size:10px">Verschieben: ziehen und loslassen</em>
        </div>
      `, { direction: 'top', offset: [0, -14], opacity: 0.95 })

      marker.on('click', () => selectProperty(p.id))

      // Beim Ziehen: Liegenschaftsname prominent anzeigen
      marker.on('dragstart', () => {
        showMsg('info', `Verschiebe: ${p.name} (${p.kunde})`)
      })
      marker.on('dragend', (e) => {
        const { lat, lng } = e.target.getLatLng()
        pushUndo({ type: 'move', propertyId: p.id, oldLat: p.lat, oldLng: p.lng })
        api.updatePropertyPosition(p.id, lat, lng).then(() => {
          setAllProps(prev => prev.map(pp => pp.id === p.id ? { ...pp, lat, lng } : pp))
          showMsg('success', `${p.name} — neue Position gespeichert`)
        }).catch(err => {
          e.target.setLatLng([p.lat, p.lng])
          showMsg('error', `Fehler: ${err.message}`)
        })
      })
      marker.addTo(markerLayer.current)
    })
  }, [allProps, selectedId, mapReady, showLabels])

  // Annotationen laden
  const loadAnnotations = useCallback((propId) => {
    if (!propId) { setAnnotations([]); return }
    api.getMapAnnotations(propId).then(data => {
      setAnnotations(data)
      renderAnnotations(data)
    }).catch(() => setAnnotations([]))
  }, [])

  // Annotationen rendern
  const renderAnnotations = useCallback((anns) => {
    if (!annotationLayer.current) return
    annotationLayer.current.clearLayers()

    anns.forEach(ann => {
      const geo = ann.geojson
      const style = ann.style_json || {}
      let layer

      if (ann.annotation_type === 'Symbol' && geo.properties?.symbol) {
        const [lng, lat] = geo.geometry.coordinates
        layer = L.marker([lat, lng], {
          icon: L.divIcon({
            className: '',
            html: `<div style="font-size:24px;text-shadow:0 1px 3px rgba(0,0,0,0.5);cursor:pointer" title="${geo.properties.label || ''}">${geo.properties.symbol}</div>`,
            iconSize: [28, 28], iconAnchor: [14, 14],
          })
        })
      } else if (ann.annotation_type === 'Circle' && geo.properties?.radius) {
        const [lng, lat] = geo.geometry.coordinates
        layer = L.circle([lat, lng], { radius: geo.properties.radius, ...style })
      } else if (ann.annotation_type === 'Text' && geo.properties?.text) {
        const [lng, lat] = geo.geometry.coordinates
        layer = L.marker([lat, lng], {
          icon: L.divIcon({
            className: '',
            html: `<div style="background:rgba(31,41,55,0.9);color:#e5e7eb;padding:4px 8px;border-radius:4px;font-size:12px;white-space:nowrap;border:1px solid ${style.color || '#374151'}">${geo.properties.text}</div>`,
          })
        })
      } else {
        const layers = L.geoJSON(geo, { style: () => style }).getLayers()
        layer = layers[0]
      }

      if (layer) {
        layer._annotationId = ann.id
        layer._annotationData = ann

        // Popup
        const popupContent = `
          <div style="font-family:system-ui;min-width:150px">
            <div style="font-weight:600;margin-bottom:4px">${ann.annotation_type}${ann.label ? ': ' + ann.label : ''}</div>
            <div style="display:flex;gap:4px;margin-top:6px">
              <button onclick="window._selectAnnotation(${ann.id})" style="background:#3b82f6;color:#fff;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-size:11px">Auswählen</button>
              <button onclick="window._copyAnnotation(${ann.id})" style="background:#8b5cf6;color:#fff;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-size:11px">Kopieren</button>
              <button onclick="window._deleteAnnotation(${ann.id})" style="background:#ef4444;color:#fff;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-size:11px">Löschen</button>
            </div>
          </div>
        `
        layer.bindPopup(popupContent)

        // Klick: Auswählen im Select-Modus
        layer.on('click', () => {
          setSelectedAnnotation(ann)
        })

        layer.on('pm:edit', () => {
          const newGeo = layer.toGeoJSON()
          if (ann.annotation_type === 'Circle') newGeo.properties.radius = layer.getRadius()
          pushUndo({ type: 'edit', annotationId: ann.id, oldGeojson: ann.geojson })
          api.updateMapAnnotation(ann.id, { geojson: newGeo }).then(() => {
            showMsg('success', 'Annotation aktualisiert')
          }).catch(err => showMsg('error', err.message))
        })

        layer.on('pm:dragend', () => {
          const newGeo = layer.toGeoJSON()
          if (ann.annotation_type === 'Circle') newGeo.properties.radius = layer.getRadius()
          pushUndo({ type: 'edit', annotationId: ann.id, oldGeojson: ann.geojson })
          api.updateMapAnnotation(ann.id, { geojson: newGeo }).then(() => {
            showMsg('success', 'Position gespeichert')
          }).catch(err => showMsg('error', err.message))
        })

        layer.addTo(annotationLayer.current)
      }
    })
  }, [])

  // Globale Funktionen für Popup-Buttons
  useEffect(() => {
    window._deleteAnnotation = (id) => {
      const ann = annotations.find(a => a.id === id)
      if (!ann) return
      pushUndo({ type: 'delete', annotation: ann })
      api.deleteMapAnnotation(id).then(() => {
        setAnnotations(prev => prev.filter(a => a.id !== id))
        setSelectedAnnotation(null)
        if (selectedId) loadAnnotations(selectedId)
        showMsg('success', 'Annotation gelöscht')
      }).catch(err => showMsg('error', err.message))
    }
    window._selectAnnotation = (id) => {
      const ann = annotations.find(a => a.id === id)
      if (ann) { setSelectedAnnotation(ann); showMsg('info', `${ann.annotation_type} ausgewählt`) }
      if (mapInstance.current) mapInstance.current.closePopup()
    }
    window._copyAnnotation = (id) => {
      const ann = annotations.find(a => a.id === id)
      if (ann) { setSelectedAnnotation(ann); copyAnnotation(ann) }
      if (mapInstance.current) mapInstance.current.closePopup()
    }
    return () => { delete window._deleteAnnotation; delete window._selectAnnotation; delete window._copyAnnotation }
  }, [annotations, selectedId])

  // Kopier-Hilfsfunktion
  const copyAnnotation = async (ann) => {
    if (!ann || !selectedId) return
    const geo = JSON.parse(JSON.stringify(ann.geojson))
    if (geo.geometry.type === 'Point') {
      geo.geometry.coordinates[0] += 0.0002
      geo.geometry.coordinates[1] += 0.0002
    } else if (geo.geometry.coordinates) {
      const shift = (c) => typeof c[0] === 'number' ? [c[0] + 0.0002, c[1] + 0.0002] : c.map(shift)
      geo.geometry.coordinates = shift(geo.geometry.coordinates)
    }
    try {
      const res = await api.createMapAnnotation({
        liegenschaft_id: selectedId, geojson: geo,
        label: ann.label ? ann.label + ' (Kopie)' : '', annotation_type: ann.annotation_type, style_json: ann.style_json || {},
      })
      pushUndo({ type: 'create', annotationId: res.id })
      loadAnnotations(selectedId)
      showMsg('success', 'Kopie erstellt')
    } catch (err) { showMsg('error', err.message) }
  }

  // Liegenschaft auswählen
  const selectProperty = useCallback((id) => {
    setSelectedId(id)
    loadAnnotations(id)
    const prop = allProps.find(p => p.id === id)
    if (prop && mapInstance.current) {
      mapInstance.current.flyTo([prop.lat, prop.lng], 17, { duration: 0.8 })
    }
  }, [allProps, loadAnnotations])

  // Undo/Redo
  const pushUndo = (entry) => {
    setUndoStack(prev => [...prev.slice(-29), entry])
    setRedoStack([])
  }

  const undo = async () => {
    if (undoStack.length === 0) return
    const entry = undoStack[undoStack.length - 1]
    setUndoStack(prev => prev.slice(0, -1))
    setRedoStack(prev => [...prev, entry])
    try {
      if (entry.type === 'create') {
        await api.deleteMapAnnotation(entry.annotationId)
      } else if (entry.type === 'delete' && entry.annotation) {
        const a = entry.annotation
        const res = await api.createMapAnnotation({
          liegenschaft_id: a.liegenschaft_id, geojson: a.geojson,
          label: a.label || '', annotation_type: a.annotation_type, style_json: a.style_json || {},
        })
        entry.restoredId = res.id
      } else if (entry.type === 'edit') {
        await api.updateMapAnnotation(entry.annotationId, { geojson: entry.oldGeojson })
      } else if (entry.type === 'move') {
        await api.updatePropertyPosition(entry.propertyId, entry.oldLat, entry.oldLng)
        setAllProps(prev => prev.map(p => p.id === entry.propertyId ? { ...p, lat: entry.oldLat, lng: entry.oldLng } : p))
      }
      if (selectedId) loadAnnotations(selectedId)
      showMsg('info', 'Rückgängig gemacht')
    } catch (err) { showMsg('error', err.message) }
  }

  const redo = async () => {
    if (redoStack.length === 0) return
    const entry = redoStack[redoStack.length - 1]
    setRedoStack(prev => prev.slice(0, -1))
    setUndoStack(prev => [...prev, entry])
    try {
      if (entry.type === 'delete' && entry.restoredId) {
        await api.deleteMapAnnotation(entry.restoredId)
      }
      if (selectedId) loadAnnotations(selectedId)
      showMsg('info', 'Wiederhergestellt')
    } catch (err) { showMsg('error', err.message) }
  }

  // Keyboard shortcuts
  useEffect(() => {
    const handler = (e) => {
      if (e.ctrlKey && e.key === 'z' && !e.shiftKey) { e.preventDefault(); undo() }
      if ((e.ctrlKey && e.key === 'z' && e.shiftKey) || (e.ctrlKey && e.key === 'Z')) { e.preventDefault(); redo() }
      if (e.key === 'Delete' && selectedAnnotation) { e.preventDefault(); deleteSelected() }
      if (e.ctrlKey && e.key === 'c' && selectedAnnotation) { e.preventDefault(); copySelected() }
      if (e.key === 'Escape') {
        setActiveTool(null); setEditMode(null); setSymbolMode(null); setSelectedAnnotation(null)
        if (mapInstance.current) { mapInstance.current.pm.disableDraw(); mapInstance.current.pm.disableGlobalDragMode(); mapInstance.current.pm.disableGlobalEditMode() }
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [undoStack, redoStack, selectedId, selectedAnnotation])

  const showMsg = (type, text) => {
    setMsg({ type, text })
    if (type === 'success' || type === 'info') setTimeout(() => setMsg(null), 3000)
  }

  // Filter
  const grouped = {}
  const q = search.toLowerCase()
  allProps.filter(p => !q || p.name?.toLowerCase().includes(q) || p.kunde?.toLowerCase().includes(q))
    .forEach(p => {
      const k = p.kunde || 'Unbekannt'
      if (!grouped[k]) grouped[k] = []
      grouped[k].push(p)
    })

  const selectedProp = allProps.find(p => p.id === selectedId)

  return (
    <div style={{ display: 'flex', height: 'calc(100vh - 64px)', margin: '-16px -24px', overflow: 'hidden' }}>
      {/* Sidebar */}
      <div style={{ width: 280, flexShrink: 0, background: '#1f2937', borderRight: '1px solid #374151', display: 'flex', flexDirection: 'column' }}>
        <div style={{ padding: 12, borderBottom: '1px solid #374151' }}>
          <div style={{ position: 'relative' }}>
            <Search size={14} color="#6b7280" style={{ position: 'absolute', left: 10, top: 9 }} />
            <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Liegenschaft suchen..."
              style={{ width: '100%', padding: '7px 10px 7px 32px', borderRadius: 6, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', fontSize: 12, boxSizing: 'border-box' }} />
          </div>
        </div>

        <div style={{ flex: 1, overflowY: 'auto' }}>
          {Object.entries(grouped).sort((a, b) => a[0].localeCompare(b[0])).map(([kunde, props]) => (
            <div key={kunde}>
              <div style={{ padding: '8px 12px', color: '#9ca3af', fontSize: 11, fontWeight: 700, background: '#111827', position: 'sticky', top: 0, zIndex: 1 }}>
                {kunde} ({props.length})
              </div>
              {props.map(p => (
                <div key={p.id} onClick={() => selectProperty(p.id)}
                  style={{
                    padding: '6px 12px 6px 20px', cursor: 'pointer', fontSize: 12,
                    color: p.id === selectedId ? '#10b981' : '#d1d5db',
                    background: p.id === selectedId ? '#064e3b' : 'transparent',
                    borderLeft: p.id === selectedId ? '3px solid #10b981' : '3px solid transparent',
                  }}>
                  {p.name}
                </div>
              ))}
            </div>
          ))}
        </div>

        {selectedProp && (
          <div style={{ padding: 12, borderTop: '1px solid #374151', fontSize: 11 }}>
            <div style={{ color: '#10b981', fontWeight: 700, marginBottom: 4 }}>{selectedProp.name}</div>
            <div style={{ color: '#9ca3af' }}>{selectedProp.kunde}</div>
            <div style={{ color: '#6b7280', marginTop: 4 }}>{annotations.length} Annotationen</div>
          </div>
        )}
      </div>

      {/* Rechte Seite */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
        {/* Zeichen-Toolbar */}
        <div style={{ background: '#111827', borderBottom: '1px solid #374151', padding: '8px 12px' }}>
          {/* Zeile 1: Undo/Redo + Bearbeiten + Farbe + Stärke */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8, flexWrap: 'wrap' }}>
            <button onClick={undo} disabled={undoStack.length === 0} style={tbBtn(undoStack.length > 0)} title="Rückgängig (Ctrl+Z)">
              <Undo2 size={14} />
            </button>
            <button onClick={redo} disabled={redoStack.length === 0} style={tbBtn(redoStack.length > 0)} title="Wiederherstellen">
              <Redo2 size={14} />
            </button>

            <div style={{ width: 1, height: 24, background: '#374151', margin: '0 2px' }} />

            {/* Bearbeitungsmodi */}
            {EDIT_MODES.map(m => (
              <button key={m.id} onClick={() => {
                if (m.id === 'copy') { copySelected(); return }
                if (m.id === 'delete') { deleteSelected(); return }
                startEditMode(m.id)
              }} title={m.desc}
                disabled={!selectedId && m.id !== 'select'}
                style={{
                  ...tbBtn(editMode === m.id || (m.id === 'copy' && !!selectedAnnotation) || (m.id === 'delete' && !!selectedAnnotation)),
                  border: editMode === m.id ? '2px solid #f59e0b' : '1px solid #374151',
                  gap: 4, fontSize: 11,
                }}>
                <m.icon size={13} /> {m.label}
              </button>
            ))}

            <div style={{ width: 1, height: 24, background: '#374151', margin: '0 2px' }} />

            {/* Farbe */}
            <span style={{ color: '#6b7280', fontSize: 10 }}>Farbe:</span>
            {COLORS.map(c => (
              <div key={c} onClick={() => setDrawColor(c)} style={{
                width: 18, height: 18, borderRadius: 3, background: c, cursor: 'pointer',
                border: c === drawColor ? '2px solid #fff' : '2px solid transparent',
              }} />
            ))}

            <div style={{ width: 1, height: 24, background: '#374151', margin: '0 2px' }} />

            {/* Linienbreite */}
            <span style={{ color: '#6b7280', fontSize: 10 }}>Stärke:</span>
            {LINE_WIDTHS.map(w => (
              <div key={w} onClick={() => setLineWidth(w)} title={`${w}px`} style={{
                width: 20, height: 20, borderRadius: 3, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center',
                border: w === lineWidth ? '2px solid #fff' : '1px solid #374151', background: '#1f2937',
              }}>
                <div style={{ width: 14, height: w, background: drawColor, borderRadius: 1 }} />
              </div>
            ))}

            <div style={{ flex: 1 }} />

            {/* Auswahl-Info */}
            {selectedAnnotation && (
              <span style={{ color: '#f59e0b', fontSize: 11, fontWeight: 600, background: '#422006', padding: '2px 8px', borderRadius: 4 }}>
                {selectedAnnotation.annotation_type}{selectedAnnotation.label ? ': ' + selectedAnnotation.label : ''} ausgewählt
              </span>
            )}
            {selectedProp && !selectedAnnotation && <span style={{ color: '#10b981', fontSize: 12, fontWeight: 600 }}>
              <MapPin size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />{selectedProp.name}
            </span>}
            {!selectedProp && <span style={{ color: '#f59e0b', fontSize: 12 }}>
              Liegenschaft auswählen zum Zeichnen
            </span>}

            <div style={{ width: 1, height: 24, background: '#374151', margin: '0 2px' }} />

            {/* Labels Toggle */}
            <button onClick={() => setShowLabels(!showLabels)}
              style={{ ...tbBtn(true), gap: 4, fontSize: 10, background: showLabels ? '#064e3b' : '#1f2937', border: showLabels ? '1px solid #10b981' : '1px solid #374151' }}>
              {showLabels ? '🏷️ Namen an' : '🏷️ Namen aus'}
            </button>

            {/* Hilfe */}
            <button onClick={() => setShowHelp(!showHelp)}
              style={{ ...tbBtn(true), gap: 4, fontSize: 10, background: showHelp ? '#1e3a5f' : '#1f2937', border: showHelp ? '1px solid #3b82f6' : '1px solid #374151' }}>
              ❓ Hilfe
            </button>
          </div>

          {/* Zeichenwerkzeuge */}
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {DRAW_TOOLS.map(tool => (
              <button key={tool.id} onClick={() => startDrawing(tool)} title={tool.desc}
                disabled={!selectedId}
                style={{
                  display: 'flex', alignItems: 'center', gap: 6,
                  padding: '6px 12px', borderRadius: 6, cursor: selectedId ? 'pointer' : 'default',
                  border: activeTool === tool.id ? '2px solid #10b981' : '1px solid #374151',
                  background: activeTool === tool.id ? '#064e3b' : '#1f2937',
                  color: activeTool === tool.id ? '#10b981' : selectedId ? '#e5e7eb' : '#4b5563',
                  fontSize: 12, fontWeight: 500, transition: 'all 0.15s',
                }}>
                <span style={{ fontSize: 16 }}>{tool.icon}</span>
                {tool.label}
              </button>
            ))}
          </div>

          {/* Gartenpflege-Symbole */}
          <div style={{ marginTop: 8 }}>
            <div style={{ color: '#6b7280', fontSize: 10, marginBottom: 4 }}>
              Gartenpflege-Symbole {symbolMode ? <span style={{ color: '#f59e0b' }}>— Klicke auf die Karte zum Platzieren</span> : '— Klicke ein Symbol, dann auf die Karte'}
            </div>
            <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
              {GARDEN_SYMBOLS.map(s => (
                <button key={s.emoji} onClick={() => { if (!selectedId) { showMsg('error', 'Bitte zuerst Liegenschaft wählen!'); return }; setSymbolMode(symbolMode?.emoji === s.emoji ? null : s); setActiveTool(null); if (mapInstance.current) mapInstance.current.pm.disableDraw() }}
                  title={s.label}
                  style={{
                    padding: '4px 6px', borderRadius: 4, cursor: selectedId ? 'pointer' : 'default',
                    border: symbolMode?.emoji === s.emoji ? '2px solid #f59e0b' : '1px solid #374151',
                    background: symbolMode?.emoji === s.emoji ? '#422006' : '#1f2937',
                    fontSize: 18, lineHeight: 1, transition: 'all 0.15s',
                  }}>
                  {s.emoji}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Message */}
        {msg && (
          <div style={{
            padding: '6px 12px', fontSize: 12, textAlign: 'center',
            background: msg.type === 'success' ? '#064e3b' : msg.type === 'error' ? '#7f1d1d' : '#1e3a5f',
            color: msg.type === 'success' ? '#6ee7b7' : msg.type === 'error' ? '#fca5a5' : '#93c5fd',
          }}>{msg.text}</div>
        )}

        {/* Hilfe-Panel */}
        {showHelp && (
          <div style={{ background: '#111827', borderBottom: '1px solid #374151', padding: 16, maxHeight: 400, overflowY: 'auto', fontSize: 13, color: '#d1d5db', lineHeight: 1.7 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ color: '#e5e7eb', margin: 0, fontSize: 16 }}>Karten-Editor — Bedienungsanleitung</h3>
              <button onClick={() => setShowHelp(false)} style={{ background: 'none', border: 'none', color: '#6b7280', cursor: 'pointer', fontSize: 18 }}>&times;</button>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
              <div>
                <h4 style={{ color: '#10b981', fontSize: 14, marginBottom: 6 }}>Liegenschaften zuordnen</h4>
                <ol style={{ paddingLeft: 18, margin: 0 }}>
                  <li>Wähle links eine Liegenschaft aus der Liste</li>
                  <li>Die Karte fliegt zum aktuellen Standort</li>
                  <li>Der Name wird am Marker angezeigt</li>
                  <li><strong>Position korrigieren:</strong> Marker mit der Maus greifen und an die richtige Stelle ziehen</li>
                  <li>Position wird automatisch in der Datenbank gespeichert</li>
                  <li>Beim Ziehen wird der Liegenschaftsname angezeigt</li>
                </ol>

                <h4 style={{ color: '#3b82f6', fontSize: 14, marginTop: 16, marginBottom: 6 }}>Zeichenwerkzeuge</h4>
                <table style={{ fontSize: 12, borderCollapse: 'collapse', width: '100%' }}>
                  <tbody>
                    <tr><td style={helpTd}>⬠ Polygon (Fläche)</td><td style={helpTd}>Geschlossenes Polygon — Klick für jeden Eckpunkt, erster Punkt zum Schließen</td></tr>
                    <tr><td style={helpTd}>🌿 Freihand-Fläche</td><td style={helpTd}>Geschlossene Fläche freihand zeichnen, wird automatisch geschlossen</td></tr>
                    <tr><td style={helpTd}>📐 Rechteck</td><td style={helpTd}>Rechteck aufziehen</td></tr>
                    <tr><td style={helpTd}>⭕ Kreis</td><td style={helpTd}>Kreis aufziehen — Mittelpunkt klicken, Radius ziehen</td></tr>
                    <tr><td style={helpTd}>〰️ Linie / Weg</td><td style={helpTd}>Linie — Klick für jeden Punkt, Doppelklick zum Beenden</td></tr>
                    <tr><td style={helpTd}>✏️ Freihand-Stift</td><td style={helpTd}>Freihand zeichnen — Maus gedrückt halten</td></tr>
                    <tr><td style={helpTd}>📍 Markierung</td><td style={helpTd}>Einzelpunkt setzen</td></tr>
                    <tr><td style={helpTd}>🏷️ Beschriftung</td><td style={helpTd}>Text auf die Karte schreiben</td></tr>
                  </tbody>
                </table>
              </div>

              <div>
                <h4 style={{ color: '#f59e0b', fontSize: 14, marginBottom: 6 }}>Bearbeiten</h4>
                <table style={{ fontSize: 12, borderCollapse: 'collapse', width: '100%' }}>
                  <tbody>
                    <tr><td style={helpTd}><strong>Auswählen</strong></td><td style={helpTd}>Annotation anklicken → wird markiert</td></tr>
                    <tr><td style={helpTd}><strong>Verschieben</strong></td><td style={helpTd}>Annotationen per Drag & Drop bewegen</td></tr>
                    <tr><td style={helpTd}><strong>Kopieren</strong></td><td style={helpTd}>Ausgewählte Annotation duplizieren</td></tr>
                    <tr><td style={helpTd}><strong>Löschen</strong></td><td style={helpTd}>Ausgewählte Annotation entfernen</td></tr>
                  </tbody>
                </table>

                <h4 style={{ color: '#8b5cf6', fontSize: 14, marginTop: 16, marginBottom: 6 }}>Gartenpflege-Symbole</h4>
                <p style={{ fontSize: 12, margin: '0 0 6px' }}>Klicke ein Symbol in der Toolbar, dann klicke auf die Karte um es zu platzieren:</p>
                <div style={{ fontSize: 12 }}>
                  🌳 Baum &nbsp; 🌲 Nadelbaum &nbsp; 🌸 Blumenbeet &nbsp; 🌿 Rasen &nbsp; 🪴 Pflanzung &nbsp; 🚿 Wasserhahn &nbsp; 🔌 Steckdose &nbsp; 🗑️ Mülltonne &nbsp; 🅿️ Parkplatz &nbsp; 🏠 Gebäude &nbsp; 🚧 Baustelle &nbsp; ⚠️ Achtung &nbsp; 💧 Entwässerung &nbsp; 🔧 Wartung
                </div>

                <h4 style={{ color: '#ec4899', fontSize: 14, marginTop: 16, marginBottom: 6 }}>Tastenkürzel</h4>
                <table style={{ fontSize: 12, borderCollapse: 'collapse', width: '100%' }}>
                  <tbody>
                    <tr><td style={helpTd}><kbd style={kbdStyle}>Ctrl+Z</kbd></td><td style={helpTd}>Rückgängig</td></tr>
                    <tr><td style={helpTd}><kbd style={kbdStyle}>Ctrl+Shift+Z</kbd></td><td style={helpTd}>Wiederherstellen</td></tr>
                    <tr><td style={helpTd}><kbd style={kbdStyle}>Ctrl+C</kbd></td><td style={helpTd}>Ausgewählte Annotation kopieren</td></tr>
                    <tr><td style={helpTd}><kbd style={kbdStyle}>Entf</kbd></td><td style={helpTd}>Ausgewählte Annotation löschen</td></tr>
                    <tr><td style={helpTd}><kbd style={kbdStyle}>Esc</kbd></td><td style={helpTd}>Werkzeug abbrechen / Auswahl aufheben</td></tr>
                  </tbody>
                </table>

                <h4 style={{ color: '#14b8a6', fontSize: 14, marginTop: 16, marginBottom: 6 }}>Tipps</h4>
                <ul style={{ paddingLeft: 18, margin: 0, fontSize: 12 }}>
                  <li>Alle Änderungen werden <strong>sofort in der Datenbank</strong> gespeichert</li>
                  <li>Einzeichnungen erscheinen auch in der <strong>Übersicht</strong></li>
                  <li>Mit <strong>"Namen an/aus"</strong> kannst du die Beschriftung der Marker ein-/ausblenden</li>
                  <li><strong>Farbe + Stärke</strong> vor dem Zeichnen wählen</li>
                  <li>Erst <strong>Liegenschaft wählen</strong>, dann zeichnen — sonst wird nichts gespeichert</li>
                  <li>Bis zu <strong>30 Schritte</strong> rückgängig machbar</li>
                </ul>
              </div>
            </div>
          </div>
        )}

        {/* Karte */}
        <div ref={mapRef} style={{ flex: 1 }} />

        {/* Statusleiste */}
        <div style={{ padding: '4px 12px', background: '#111827', borderTop: '1px solid #1e293b', display: 'flex', gap: 16, fontSize: 10, color: '#6b7280' }}>
          <span><Layers size={10} style={{ verticalAlign: 'middle', marginRight: 3 }} />{annotations.length} Annotationen</span>
          <span><Move size={10} style={{ verticalAlign: 'middle', marginRight: 3 }} />Marker verschiebbar</span>
          <span>Entf = Löschen | Ctrl+C = Kopieren | Ctrl+Z = Rückgängig | Esc = Abbrechen</span>
        </div>
      </div>
    </div>
  )
}

const tbBtn = (active) => ({
  display: 'flex', alignItems: 'center', padding: 6, borderRadius: 4,
  border: '1px solid #374151', background: active ? '#374151' : '#1f2937',
  color: active ? '#e5e7eb' : '#4b5563', cursor: active ? 'pointer' : 'default',
})

const helpTd = { padding: '4px 8px', borderBottom: '1px solid #1e293b', verticalAlign: 'top' }
const kbdStyle = { background: '#374151', color: '#e5e7eb', padding: '1px 6px', borderRadius: 3, fontSize: 11, fontFamily: 'monospace', border: '1px solid #4b5563' }
