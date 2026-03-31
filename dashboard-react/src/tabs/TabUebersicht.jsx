import { useState, useEffect, useRef } from 'react'
import { api } from '../api'
import {
  Users, MapPin, ClipboardList, Activity, TrendingUp, Clock,
  CheckCircle, AlertTriangle, ArrowRight, Calendar, User,
  Phone, Mail, Plus, Trash2, Edit3, Save, X, UserPlus
} from 'lucide-react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

export default function TabUebersicht({ selectedKunde, selectedLiegenschaft, customers, properties }) {
  const [tasks, setTasks] = useState([])
  const [photos, setPhotos] = useState([])
  const [loading, setLoading] = useState(false)
  const [stats, setStats] = useState(null)
  const [recentWork, setRecentWork] = useState([])
  const [allProperties, setAllProperties] = useState([])
  const [lightbox, setLightbox] = useState(null)

  // Dashboard-Daten laden
  useEffect(() => {
    if (!selectedKunde) {
      Promise.all([
        api.getStats().catch(() => null),
        api.getHistoryAll().catch(() => []),
      ]).then(([s, history]) => {
        setStats(s)
        setRecentWork(Array.isArray(history) ? history.slice(0, 15) : [])
      })
    }
  }, [selectedKunde])

  // Properties für Kunden-Ansicht
  useEffect(() => {
    if (selectedKunde && !selectedLiegenschaft) {
      api.getProperties(selectedKunde.id || selectedKunde.kunde_id)
        .then(setAllProperties).catch(() => setAllProperties([]))
    }
  }, [selectedKunde, selectedLiegenschaft])

  // Tasks und Fotos für Liegenschaft
  useEffect(() => {
    if (selectedLiegenschaft) {
      setLoading(true)
      const lid = selectedLiegenschaft.id || selectedLiegenschaft.liegenschaft_id
      Promise.all([
        api.getTasks(lid).catch(() => []),
        api.getPhotos(lid).catch(() => [])
      ]).then(([t, p]) => { setTasks(t); setPhotos(p); setLoading(false) })
    } else { setTasks([]); setPhotos([]) }
  }, [selectedLiegenschaft])

  // ─── Dashboard (kein Kunde gewählt) ───
  if (!selectedKunde) {
    const s = stats || {}
    const totalYear = s.total_year || 0
    const totalToday = s.total_today || 0
    const perCustomer = (s.per_customer || []).slice(0, 8)
    const perWorker = (s.per_worker || []).slice(0, 8)
    const topKategorien = (s.top_kategorien || []).slice(0, 8)
    const liegProKunde = (s.liegenschaften_pro_kunde || []).slice(0, 10)

    return (
      <div style={{ maxWidth: 1200, margin: '0 auto' }}>
        {/* KPI Cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 20 }}>
          <KPICard icon={Users} label="Kunden" value={s.total_kunden || customers.length} color="#3b82f6" />
          <KPICard icon={MapPin} label="Liegenschaften" value={s.total_liegenschaften || 0} color="#10b981" />
          <KPICard icon={ClipboardList} label="Leistungen" value={s.total_leistungen || 0} color="#8b5cf6" />
          <KPICard icon={Activity} label="Erledigt (Jahr)" value={totalYear}
            sub={totalToday > 0 ? `${totalToday} heute` : ''} color="#f59e0b" />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
          {/* Letzte Arbeiten */}
          <Card title="Letzte Arbeiten" icon={Clock}>
            {recentWork.length === 0 ? (
              <Empty text="Noch keine Arbeitsprotokolle vorhanden" />
            ) : (
              <div style={{ maxHeight: 360, overflowY: 'auto' }}>
                {recentWork.map((w, i) => (
                  <div key={w.id || i} style={{
                    padding: '10px 12px', borderBottom: '1px solid #111827',
                    display: 'flex', gap: 12, alignItems: 'flex-start',
                  }}>
                    <div style={{
                      width: 36, height: 36, borderRadius: '50%', flexShrink: 0,
                      background: '#065f46', display: 'flex', alignItems: 'center', justifyContent: 'center',
                    }}>
                      <CheckCircle size={16} color="#10b981" />
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ color: '#e5e7eb', fontSize: 13, fontWeight: 600 }}>
                        {w.aufgabe || w.task || 'Aufgabe'}
                      </div>
                      <div style={{ color: '#9ca3af', fontSize: 11, marginTop: 2 }}>
                        {w.kunde || w.customer || ''} — {w.belegenheit || w.property || ''}
                      </div>
                      <div style={{ display: 'flex', gap: 12, marginTop: 4, fontSize: 11, color: '#6b7280' }}>
                        <span><User size={10} style={{ verticalAlign: 'middle', marginRight: 3 }} />{w.mitarbeiter || '?'}</span>
                        <span><Calendar size={10} style={{ verticalAlign: 'middle', marginRight: 3 }} />{(w.datum || '').substring(0, 10)}</span>
                        {w.kategorie && <span style={{ color: '#8b5cf6' }}>{w.kategorie}</span>}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Aufgaben pro Mitarbeiter */}
          <Card title="Mitarbeiter-Leistung" icon={TrendingUp}>
            {perWorker.length === 0 ? (
              <Empty text="Noch keine Daten" />
            ) : (
              <div>
                {perWorker.map((w, i) => {
                  const maxVal = perWorker[0]?.count || 1
                  return (
                    <div key={i} style={{ padding: '8px 0', borderBottom: '1px solid #111827' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                        <span style={{ color: '#e5e7eb', fontSize: 13, fontWeight: 500 }}>
                          {w.mitarbeiter || w.worker || 'Unbekannt'}
                        </span>
                        <span style={{ color: '#10b981', fontSize: 13, fontWeight: 700 }}>{w.count}</span>
                      </div>
                      <div style={{ height: 6, background: '#374151', borderRadius: 3, overflow: 'hidden' }}>
                        <div style={{
                          width: `${(w.count / maxVal) * 100}%`, height: '100%',
                          background: '#10b981', borderRadius: 3, transition: 'width 0.5s',
                        }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </Card>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          {/* Top Kunden */}
          <Card title="Top Kunden (Aufgaben erledigt)" icon={Users}>
            {perCustomer.length === 0 ? (
              <Empty text="Noch keine Daten" />
            ) : (
              <div>
                {perCustomer.map((c, i) => {
                  const maxVal = perCustomer[0]?.count || 1
                  return (
                    <div key={i} style={{ padding: '8px 0', borderBottom: '1px solid #111827' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                        <span style={{ color: '#e5e7eb', fontSize: 13 }}>{c.kunde || c.customer || '?'}</span>
                        <span style={{ color: '#3b82f6', fontSize: 13, fontWeight: 700 }}>{c.count}</span>
                      </div>
                      <div style={{ height: 6, background: '#374151', borderRadius: 3, overflow: 'hidden' }}>
                        <div style={{
                          width: `${(c.count / maxVal) * 100}%`, height: '100%',
                          background: '#3b82f6', borderRadius: 3,
                        }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </Card>

          {/* Top Kategorien */}
          <Card title="Häufigste Leistungskategorien" icon={ClipboardList}>
            {topKategorien.length === 0 ? (
              <Empty text="Noch keine Daten" />
            ) : (
              <div>
                {topKategorien.map((k, i) => {
                  const maxVal = topKategorien[0]?.count || 1
                  const colors = ['#10b981', '#3b82f6', '#8b5cf6', '#f59e0b', '#ef4444', '#ec4899', '#14b8a6', '#f97316']
                  return (
                    <div key={i} style={{ padding: '8px 0', borderBottom: '1px solid #111827' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                        <span style={{ color: '#e5e7eb', fontSize: 13 }}>{k.kategorie || '?'}</span>
                        <span style={{ color: colors[i % colors.length], fontSize: 13, fontWeight: 700 }}>{k.count}</span>
                      </div>
                      <div style={{ height: 6, background: '#374151', borderRadius: 3, overflow: 'hidden' }}>
                        <div style={{
                          width: `${(k.count / maxVal) * 100}%`, height: '100%',
                          background: colors[i % colors.length], borderRadius: 3,
                        }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </Card>
        </div>

        {/* Karte */}
        <Card title="Standorte" icon={MapPin} style={{ marginTop: 16 }}>
          <PropertyMap />
        </Card>

        {/* Liegenschaften pro Kunde */}
        <Card title="Liegenschaften pro Kunde (Top 10)" icon={MapPin} style={{ marginTop: 16 }}>
          {liegProKunde.length === 0 ? (
            <Empty text="Keine Daten" />
          ) : (
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {liegProKunde.map((k, i) => (
                <div key={i} style={{
                  background: '#111827', borderRadius: 8, padding: '12px 16px',
                  border: '1px solid #1e293b', minWidth: 120, textAlign: 'center',
                }}>
                  <div style={{ color: '#3b82f6', fontSize: 22, fontWeight: 700 }}>
                    {k.count}
                  </div>
                  <div style={{ color: '#9ca3af', fontSize: 11, marginTop: 4 }}>
                    {(k.kunde || k.name || '?').substring(0, 20)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    )
  }

  // ─── Kunde gewählt, keine Liegenschaft ───
  if (!selectedLiegenschaft) {
    const propsToShow = properties && properties.length > 0 ? properties : allProperties
    return (
      <div>
        <Card title={`Liegenschaften von ${selectedKunde.name || selectedKunde.kunde_name || 'Kunde'} (${propsToShow.length})`} icon={MapPin}>
          {propsToShow.length === 0 ? (
            <Empty text="Keine Liegenschaften gefunden" />
          ) : (
            <div style={{ maxHeight: 500, overflowY: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                <thead>
                  <tr style={{ borderBottom: '2px solid #374151', position: 'sticky', top: 0, background: '#1f2937' }}>
                    <th style={thStyle}>Belegenheit</th>
                    <th style={thStyle}>VE / Block</th>
                    <th style={thStyle}>Stadtteil</th>
                    <th style={thStyle}>Kostenstelle</th>
                  </tr>
                </thead>
                <tbody>
                  {propsToShow.map((p, i) => (
                    <tr key={p.id || i} style={{ borderBottom: '1px solid #111827' }}>
                      <td style={{ padding: '8px 10px', color: '#e5e7eb' }}>{p.liegenschaft || p.name || p.belegenheit || '-'}</td>
                      <td style={{ padding: '8px 10px', color: '#9ca3af' }}>{p.ve_block || p.ve || p.ve_block_we || '-'}</td>
                      <td style={{ padding: '8px 10px', color: '#9ca3af' }}>{p.stadtteil || '-'}</td>
                      <td style={{ padding: '8px 10px', color: '#6b7280', fontFamily: 'monospace', fontSize: 11 }}>{p.kostenstelle || '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    )
  }

  // ─── Liegenschaft gewählt ───
  if (loading) {
    return <div style={{ color: '#9ca3af', padding: 60, textAlign: 'center' }}>Lade Daten...</div>
  }

  const grouped = {}
  tasks.forEach(t => {
    const kat = t.kategorie || t.category || 'Sonstige'
    if (!grouped[kat]) grouped[kat] = []
    grouped[kat].push(t)
  })

  const prop = selectedLiegenschaft
  const BASE = window.location.origin

  return (
    <div>
      {/* Info */}
      <Card title={prop.liegenschaft || prop.name || prop.belegenheit || 'Liegenschaft'} icon={MapPin}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, fontSize: 13 }}>
          {[
            ['Kunde', selectedKunde.name || selectedKunde.kunde_name],
            ['VE / Block', prop.ve_block || prop.ve || prop.ve_block_we || '-'],
            ['Stadtteil', prop.stadtteil],
            ['Kostenstelle', prop.kostenstelle],
            ['Leistungen', tasks.length],
          ].map(([label, val]) => (
            <div key={label} style={{ padding: '6px 0' }}>
              <span style={{ color: '#6b7280' }}>{label}: </span>
              <span style={{ color: '#e5e7eb', fontWeight: 500 }}>{val || '-'}</span>
            </div>
          ))}
        </div>
      </Card>

      {/* Karte Einzelstandort */}
      <Card title="Standort auf der Karte" icon={MapPin} style={{ marginTop: 12 }}>
        <SinglePropertyMap property={prop} />
      </Card>

      {/* Ansprechpartner */}
      <ContactManager
        kundeId={selectedKunde?.id || selectedKunde?.kunde_id}
        liegenschaftId={prop.id || prop.liegenschaft_id}
        liegenschaftName={prop.liegenschaft || prop.name || prop.belegenheit}
      />

      {/* Leistungen */}
      <Card title={`Leistungen (${tasks.length})`} icon={ClipboardList} style={{ marginTop: 12 }}>
        {Object.keys(grouped).length === 0 ? (
          <Empty text="Keine Leistungen vorhanden" />
        ) : (
          Object.entries(grouped).map(([kat, items]) => (
            <div key={kat} style={{ marginBottom: 16 }}>
              <div style={{ color: '#8b5cf6', fontSize: 13, fontWeight: 700, marginBottom: 6, padding: '4px 8px', background: '#1e1b4b', borderRadius: 4 }}>
                {kat} ({items.length})
              </div>
              {items.map((t, i) => (
                <div key={t.id || i} style={{
                  padding: '8px 12px', borderBottom: '1px solid #111827',
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                }}>
                  <div>
                    <div style={{ color: '#e5e7eb', fontSize: 13 }}>{t.aufgabe || t.leistung || t.task || '-'}</div>
                    {(t.anmerkung || t.anm || t.bemerkung) && (
                      <div style={{ color: '#6b7280', fontSize: 11, marginTop: 2 }}>{t.anmerkung || t.anm || t.bemerkung}</div>
                    )}
                  </div>
                  {(t.frequenz || t.frequency || t.haeufigkeit || t.soll_frequenz) && (
                    <span style={{
                      padding: '2px 8px', borderRadius: 4, fontSize: 10, fontWeight: 600,
                      background: '#1e3a5f', color: '#93c5fd', whiteSpace: 'nowrap',
                    }}>{t.frequenz || t.frequency || t.haeufigkeit || t.soll_frequenz}</span>
                  )}
                </div>
              ))}
            </div>
          ))
        )}
      </Card>

      {/* Fotos */}
      {photos.length > 0 && (
        <Card title={`Fotos (${photos.length})`} style={{ marginTop: 12 }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: 8 }}>
            {photos.map((photo, i) => {
              const src = photo.url
                ? (photo.url.startsWith('http') ? photo.url : `${BASE}${photo.url}`)
                : photo.path ? `${BASE}/api/photo_file/${encodeURIComponent(photo.path)}` : null
              if (!src) return null
              return (
                <img key={photo.id || i} src={src}
                  alt={photo.name || photo.dateiname || `Foto ${i + 1}`}
                  style={{ cursor: 'pointer', borderRadius: 8, objectFit: 'cover', width: '100%', height: 160 }}
                  onClick={() => setLightbox(src)}
                  onError={e => { e.target.style.display = 'none' }}
                />
              )
            })}
          </div>
        </Card>
      )}

      {/* Lightbox */}
      {lightbox && (
        <div onClick={() => setLightbox(null)}
          style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.85)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9999, cursor: 'pointer' }}>
          <img src={lightbox} alt="Vergrößerung" style={{ maxWidth: '90vw', maxHeight: '90vh', borderRadius: 8 }} />
        </div>
      )}
    </div>
  )
}

// ─── Kontakte / Ansprechpartner Verwaltung ───
function ContactManager({ kundeId, liegenschaftId, liegenschaftName }) {
  const [contacts, setContacts] = useState([])
  const [showAdd, setShowAdd] = useState(false)
  const [editId, setEditId] = useState(null)
  const [form, setForm] = useState({ name: '', email: '', telefon: '', rolle: '', notiz: '' })
  const [msg, setMsg] = useState(null)

  const load = () => {
    if (!kundeId) return
    api.getContactsFull(kundeId, liegenschaftId).then(setContacts).catch(() => setContacts([]))
  }
  useEffect(() => { load() }, [kundeId, liegenschaftId])

  const resetForm = () => setForm({ name: '', email: '', telefon: '', rolle: '', notiz: '' })

  const handleCreate = async () => {
    if (!form.name.trim()) { setMsg({ t: 'e', m: 'Name ist erforderlich' }); return }
    try {
      await api.createContact({ kunden_id: kundeId, liegenschaft_id: liegenschaftId, ...form })
      setMsg({ t: 's', m: 'Kontakt erstellt' })
      resetForm(); setShowAdd(false); load()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const handleUpdate = async (id) => {
    try {
      await api.updateContact(id, form)
      setMsg({ t: 's', m: 'Kontakt aktualisiert' })
      setEditId(null); resetForm(); load()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const handleDelete = async (id, name) => {
    if (!confirm(`Kontakt "${name}" wirklich löschen?`)) return
    try {
      await api.deleteContact(id)
      setMsg({ t: 's', m: `"${name}" gelöscht` })
      load()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const startEdit = (c) => {
    setEditId(c.id)
    setForm({ name: c.name || '', email: c.email || '', telefon: c.telefon || '', rolle: c.rolle || '', notiz: c.notiz || '' })
    setShowAdd(false)
  }

  const inputStyle = {
    padding: '6px 10px', borderRadius: 5, border: '1px solid #374151',
    background: '#111827', color: '#e5e7eb', fontSize: 12, width: '100%', boxSizing: 'border-box',
  }

  const liegContacts = contacts.filter(c => c.liegenschaft_id === liegenschaftId)
  const kundeContacts = contacts.filter(c => !c.liegenschaft_id)

  return (
    <Card title={`Ansprechpartner (${liegContacts.length + kundeContacts.length})`} icon={Users} style={{ marginTop: 12 }}>
      {msg && (
        <div style={{
          padding: '6px 10px', borderRadius: 5, marginBottom: 10, fontSize: 12,
          background: msg.t === 's' ? '#064e3b' : '#7f1d1d',
          color: msg.t === 's' ? '#6ee7b7' : '#fca5a5',
        }}>{msg.m}</div>
      )}

      {/* Liegenschafts-Kontakte */}
      {liegContacts.length > 0 && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ color: '#10b981', fontSize: 11, fontWeight: 700, marginBottom: 6 }}>
            Direkte Ansprechpartner ({liegenschaftName})
          </div>
          {liegContacts.map(c => (
            <ContactRow key={c.id} contact={c} editId={editId} form={form} setForm={setForm}
              onEdit={() => startEdit(c)} onSave={() => handleUpdate(c.id)}
              onCancel={() => { setEditId(null); resetForm() }}
              onDelete={() => handleDelete(c.id, c.name)} inputStyle={inputStyle} />
          ))}
        </div>
      )}

      {/* Kunden-Kontakte */}
      {kundeContacts.length > 0 && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ color: '#6b7280', fontSize: 11, fontWeight: 700, marginBottom: 6 }}>
            Allgemeine Kunden-Kontakte
          </div>
          {kundeContacts.map(c => (
            <ContactRow key={c.id} contact={c} editId={editId} form={form} setForm={setForm}
              onEdit={() => startEdit(c)} onSave={() => handleUpdate(c.id)}
              onCancel={() => { setEditId(null); resetForm() }}
              onDelete={() => handleDelete(c.id, c.name)} inputStyle={inputStyle} />
          ))}
        </div>
      )}

      {liegContacts.length === 0 && kundeContacts.length === 0 && !showAdd && (
        <div style={{ color: '#6b7280', fontSize: 12, padding: '8px 0' }}>Keine Ansprechpartner vorhanden</div>
      )}

      {/* Neuen Kontakt anlegen */}
      {!showAdd ? (
        <button onClick={() => { setShowAdd(true); setEditId(null); resetForm() }}
          style={{
            display: 'flex', alignItems: 'center', gap: 6, padding: '7px 14px', borderRadius: 6,
            background: '#10b981', color: '#fff', border: 'none', cursor: 'pointer', fontSize: 12, fontWeight: 600, marginTop: 4,
          }}>
          <UserPlus size={14} /> Ansprechpartner hinzufügen
        </button>
      ) : (
        <div style={{ background: '#111827', borderRadius: 8, padding: 12, border: '1px solid #374151', marginTop: 4 }}>
          <div style={{ color: '#e5e7eb', fontSize: 13, fontWeight: 600, marginBottom: 10 }}>
            Neuer Ansprechpartner für {liegenschaftName}
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 10, marginBottom: 2 }}>Name *</div>
              <input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} style={inputStyle} placeholder="Max Mustermann" />
            </div>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 10, marginBottom: 2 }}>E-Mail</div>
              <input value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} style={inputStyle} placeholder="name@firma.de" type="email" />
            </div>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 10, marginBottom: 2 }}>Telefon</div>
              <input value={form.telefon} onChange={e => setForm({ ...form, telefon: e.target.value })} style={inputStyle} placeholder="0171-..." />
            </div>
            <div>
              <div style={{ color: '#9ca3af', fontSize: 10, marginBottom: 2 }}>Rolle</div>
              <select value={form.rolle} onChange={e => setForm({ ...form, rolle: e.target.value })} style={inputStyle}>
                <option value="">— Rolle wählen —</option>
                <option value="Ansprechpartner">Ansprechpartner</option>
                <option value="Hausmeister">Hausmeister</option>
                <option value="Hausverwaltung">Hausverwaltung</option>
                <option value="Eigentümer">Eigentümer</option>
                <option value="Beirat">Beirat</option>
                <option value="Mieter">Mieter</option>
                <option value="Techniker">Techniker</option>
              </select>
            </div>
          </div>
          <div style={{ marginTop: 8 }}>
            <div style={{ color: '#9ca3af', fontSize: 10, marginBottom: 2 }}>Notiz</div>
            <input value={form.notiz} onChange={e => setForm({ ...form, notiz: e.target.value })} style={inputStyle} placeholder="z.B. nur vormittags erreichbar" />
          </div>
          <div style={{ display: 'flex', gap: 8, marginTop: 10 }}>
            <button onClick={handleCreate} disabled={!form.name.trim()}
              style={{ padding: '6px 16px', borderRadius: 5, border: 'none', background: form.name.trim() ? '#10b981' : '#374151', color: '#fff', cursor: form.name.trim() ? 'pointer' : 'default', fontSize: 12, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4 }}>
              <Save size={13} /> Speichern
            </button>
            <button onClick={() => { setShowAdd(false); resetForm() }}
              style={{ padding: '6px 12px', borderRadius: 5, border: '1px solid #4b5563', background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 12 }}>
              Abbrechen
            </button>
          </div>
        </div>
      )}
    </Card>
  )
}

function ContactRow({ contact: c, editId, form, setForm, onEdit, onSave, onCancel, onDelete, inputStyle }) {
  const isEditing = editId === c.id

  if (isEditing) {
    return (
      <div style={{ background: '#111827', borderRadius: 6, padding: 10, marginBottom: 6, border: '1px solid #374151' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
          <input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} style={inputStyle} placeholder="Name" />
          <input value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} style={inputStyle} placeholder="E-Mail" />
          <input value={form.telefon} onChange={e => setForm({ ...form, telefon: e.target.value })} style={inputStyle} placeholder="Telefon" />
          <input value={form.rolle} onChange={e => setForm({ ...form, rolle: e.target.value })} style={inputStyle} placeholder="Rolle" />
        </div>
        <div style={{ display: 'flex', gap: 6, marginTop: 6 }}>
          <button onClick={onSave} style={{ padding: '4px 12px', borderRadius: 4, border: 'none', background: '#10b981', color: '#fff', cursor: 'pointer', fontSize: 11 }}>Speichern</button>
          <button onClick={onCancel} style={{ padding: '4px 10px', borderRadius: 4, border: '1px solid #4b5563', background: '#374151', color: '#9ca3af', cursor: 'pointer', fontSize: 11 }}>Abbrechen</button>
        </div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 10px', marginBottom: 4, background: '#0f172a', borderRadius: 6, border: '1px solid #1e293b' }}>
      <div style={{ width: 32, height: 32, borderRadius: '50%', background: '#1e293b', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
        <User size={16} color="#6b7280" />
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ color: '#e5e7eb', fontSize: 13, fontWeight: 600 }}>{c.name}</div>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 2 }}>
          {c.email && (
            <span style={{ color: '#3b82f6', fontSize: 11, display: 'flex', alignItems: 'center', gap: 3 }}>
              <Mail size={10} /> {c.email}
            </span>
          )}
          {c.telefon && (
            <span style={{ color: '#9ca3af', fontSize: 11, display: 'flex', alignItems: 'center', gap: 3 }}>
              <Phone size={10} /> {c.telefon}
            </span>
          )}
          {c.rolle && (
            <span style={{ padding: '0 6px', borderRadius: 3, fontSize: 10, background: '#1e3a5f', color: '#93c5fd' }}>
              {c.rolle}
            </span>
          )}
        </div>
        {c.notiz && <div style={{ color: '#6b7280', fontSize: 10, marginTop: 2 }}>{c.notiz}</div>}
      </div>
      <div style={{ display: 'flex', gap: 4, flexShrink: 0 }}>
        <button onClick={onEdit} title="Bearbeiten" style={{ padding: 4, borderRadius: 4, border: 'none', background: '#374151', color: '#9ca3af', cursor: 'pointer' }}>
          <Edit3 size={12} />
        </button>
        <button onClick={onDelete} title="Löschen" style={{ padding: 4, borderRadius: 4, border: 'none', background: '#7f1d1d', color: '#fca5a5', cursor: 'pointer' }}>
          <Trash2 size={12} />
        </button>
      </div>
    </div>
  )
}


// Annotationen auf einer Map rendern (wiederverwendbar)
function renderAnnotationsOnMap(map, anns) {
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

function PropertyMap() {
  const mapRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const [mapProps, setMapProps] = useState([])
  const [allAnnotations, setAllAnnotations] = useState([])

  useEffect(() => {
    api.getMapProperties().then(setMapProps).catch(() => {})
    api.getMapAnnotationsBulk().then(setAllAnnotations).catch(() => {})
  }, [])

  useEffect(() => {
    if (mapProps.length === 0 || !mapRef.current) return
    if (mapInstanceRef.current) { mapInstanceRef.current.remove(); mapInstanceRef.current = null }

    const map = L.map(mapRef.current).setView([53.5511, 9.9937], 11)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap', maxZoom: 18,
    }).addTo(map)
    mapInstanceRef.current = map

    // Annotationen rendern
    if (allAnnotations.length > 0) {
      renderAnnotationsOnMap(map, allAnnotations)
    }

    // Property Marker
    const icon = L.divIcon({
      className: '',
      html: '<div style="width:10px;height:10px;border-radius:50%;background:#10b981;border:2px solid #065f46;box-shadow:0 0 6px rgba(16,185,129,0.5)"></div>',
      iconSize: [14, 14], iconAnchor: [7, 7],
    })

    const markers = []
    mapProps.forEach(p => {
      if (!p.lat || !p.lng) return
      const annCount = allAnnotations.filter(a => a.liegenschaft_id === p.id).length
      const m = L.marker([p.lat, p.lng], { icon }).addTo(map)
      m.bindPopup(`
        <div style="font-family:system-ui;min-width:180px">
          <strong style="font-size:13px">${(p.name || '').replace(/</g,'&lt;')}</strong>
          <div style="color:#64748b;font-size:11px;margin-top:2px">${(p.kunde || '').replace(/</g,'&lt;')}</div>
          ${p.district ? `<div style="color:#94a3b8;font-size:10px;margin-top:2px">${p.district}</div>` : ''}
          <div style="color:#059669;font-size:11px;margin-top:4px;font-weight:600">${p.task_count || 0} Aufgaben</div>
          ${annCount > 0 ? `<div style="color:#f59e0b;font-size:11px;margin-top:2px">${annCount} Einzeichnungen</div>` : ''}
        </div>
      `)
      markers.push(m)
    })

    if (markers.length > 0) {
      const bounds = L.latLngBounds(markers.map(m => m.getLatLng()))
      map.fitBounds(bounds, { padding: [30, 30] })
    }

    return () => { map.remove(); mapInstanceRef.current = null }
  }, [mapProps, allAnnotations])

  if (mapProps.length === 0) return <Empty text="Karte wird geladen..." />

  return (
    <div ref={mapRef} style={{ height: 400, borderRadius: 6, overflow: 'hidden' }} />
  )
}

function SinglePropertyMap({ property }) {
  const mapRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const [coords, setCoords] = useState(null)
  const [annotations, setAnnotations] = useState([])

  useEffect(() => {
    if (!property) return
    const pid = property.id || property.liegenschaft_id
    api.getMapProperties().then(all => {
      const found = all.find(p => String(p.id) === String(pid))
      if (found?.lat && found?.lng) {
        setCoords({ lat: found.lat, lng: found.lng, name: found.name, kunde: found.kunde, district: found.district, task_count: found.task_count })
      }
    }).catch(() => {})
    // Annotationen für diese Liegenschaft laden
    api.getMapAnnotations(pid).then(setAnnotations).catch(() => setAnnotations([]))
  }, [property])

  useEffect(() => {
    if (!coords || !mapRef.current) return
    if (mapInstanceRef.current) { mapInstanceRef.current.remove(); mapInstanceRef.current = null }

    const map = L.map(mapRef.current).setView([coords.lat, coords.lng], 17)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap', maxZoom: 19,
    }).addTo(map)
    mapInstanceRef.current = map

    // Annotationen rendern
    if (annotations.length > 0) {
      renderAnnotationsOnMap(map, annotations)
    }

    // Grüner Marker
    const icon = L.divIcon({
      className: '',
      html: '<div style="width:16px;height:16px;border-radius:50%;background:#10b981;border:3px solid #065f46;box-shadow:0 0 10px rgba(16,185,129,0.6)"></div>',
      iconSize: [22, 22], iconAnchor: [11, 11],
    })

    const marker = L.marker([coords.lat, coords.lng], { icon }).addTo(map)
    marker.bindPopup(`
      <div style="font-family:system-ui;min-width:180px">
        <strong style="font-size:13px">${(coords.name || '').replace(/</g,'&lt;')}</strong>
        <div style="color:#64748b;font-size:11px;margin-top:2px">${(coords.kunde || '').replace(/</g,'&lt;')}</div>
        ${coords.district ? `<div style="color:#94a3b8;font-size:10px;margin-top:2px">${coords.district}</div>` : ''}
        <div style="color:#059669;font-size:11px;margin-top:4px;font-weight:600">${coords.task_count || 0} Aufgaben</div>
        ${annotations.length > 0 ? `<div style="color:#f59e0b;font-size:11px;margin-top:2px">${annotations.length} Einzeichnungen</div>` : ''}
      </div>
    `).openPopup()

    // Radius-Kreis
    L.circle([coords.lat, coords.lng], {
      radius: 80, color: '#10b981', fillColor: '#10b981', fillOpacity: 0.1, weight: 2,
    }).addTo(map)

    return () => { map.remove(); mapInstanceRef.current = null }
  }, [coords, annotations])

  if (!coords) return <Empty text="Keine Koordinaten verfügbar" />

  return (
    <div>
      <div ref={mapRef} style={{ height: 350, borderRadius: 6, overflow: 'hidden' }} />
      <div style={{ display: 'flex', gap: 16, marginTop: 8, fontSize: 11, color: '#6b7280' }}>
        <span>Lat: {coords.lat.toFixed(6)}</span>
        <span>Lng: {coords.lng.toFixed(6)}</span>
        {annotations.length > 0 && <span style={{ color: '#f59e0b' }}>{annotations.length} Einzeichnungen</span>}
      </div>
    </div>
  )
}

const thStyle = { textAlign: 'left', padding: '8px 10px', color: '#9ca3af', fontSize: 12 }

function Card({ title, icon: Icon, children, style = {} }) {
  return (
    <div style={{ background: '#1f2937', borderRadius: 8, border: '1px solid #374151', overflow: 'hidden', ...style }}>
      {title && (
        <div style={{ padding: '12px 16px', borderBottom: '1px solid #374151', display: 'flex', alignItems: 'center', gap: 8 }}>
          {Icon && <Icon size={16} color="#10b981" />}
          <span style={{ color: '#e5e7eb', fontWeight: 600, fontSize: 14 }}>{title}</span>
        </div>
      )}
      <div style={{ padding: 16 }}>{children}</div>
    </div>
  )
}

function KPICard({ icon: Icon, label, value, sub, color }) {
  return (
    <div style={{ background: '#1f2937', borderRadius: 8, padding: 16, border: '1px solid #374151' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
        <Icon size={16} color={color} />
        <span style={{ color: '#9ca3af', fontSize: 12 }}>{label}</span>
      </div>
      <div style={{ color, fontSize: 28, fontWeight: 700 }}>{value}</div>
      {sub && <div style={{ color: '#6b7280', fontSize: 11, marginTop: 2 }}>{sub}</div>}
    </div>
  )
}

function Empty({ text }) {
  return <div style={{ color: '#6b7280', fontSize: 13, padding: 20, textAlign: 'center' }}>{text}</div>
}
