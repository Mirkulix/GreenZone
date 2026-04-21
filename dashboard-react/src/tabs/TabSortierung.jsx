import { useState, useRef, useEffect } from 'react'
import {
  Play, RotateCcw, CheckCircle, XCircle, ArrowRight, ChevronDown, ChevronRight,
  Search, AlertTriangle, GitCompare, Upload, Users, MapPin, ClipboardList,
  User, Package, MoveRight, Edit3, Save, Trash2, Plus, X
} from 'lucide-react'
import { api } from '../api'

export default function TabSortierung() {
  const [tree, setTree] = useState(null)
  const [check, setCheck] = useState(null)
  const [diff, setDiff] = useState(null)
  const [loading, setLoading] = useState(false)
  const [msg, setMsg] = useState(null)
  const [search, setSearch] = useState('')
  const [expandedKunden, setExpandedKunden] = useState(new Set())
  const [expandedLieg, setExpandedLieg] = useState(new Set())
  const [changeCount, setChangeCount] = useState(0)
  const [showDiff, setShowDiff] = useState(false)
  const [moveItem, setMoveItem] = useState(null)
  const [editItem, setEditItem] = useState(null)
  const [editSaving, setEditSaving] = useState(false)
  const editRef = useRef(null)

  // Auto-scroll zum Edit-Formular
  useEffect(() => {
    if (editItem && editRef.current) {
      editRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [editItem])

  useState(() => {
    api.sortTree().then(data => {
      setTree(data.tree); setCheck(data.check)
      setExpandedKunden(new Set(data.tree.map(k => k.id)))
    }).catch(() => {})
  })

  const init = async () => {
    setLoading(true); setMsg(null); setDiff(null); setChangeCount(0); setMoveItem(null); setEditItem(null)
    try {
      const data = await api.sortInit()
      setTree(data.tree); setCheck(data.check)
      setExpandedKunden(new Set(data.tree.map(k => k.id)))
      setMsg({ t: 's', m: 'Kopie erstellt.' })
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
    finally { setLoading(false) }
  }

  const reload = async () => {
    try { const data = await api.sortTree(); setTree(data.tree); setCheck(data.check) }
    catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const doMove = async (type, id, newParentId) => {
    try {
      const res = await api.sortMove(type, id, newParentId)
      setMsg({ t: 's', m: '✅ ' + res.detail }); setCheck(res.check); setChangeCount(c => c + 1)
      setMoveItem(null); await reload()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const doEdit = async () => {
    if (!editItem) return
    setEditSaving(true)
    try {
      await api.sortEdit(editItem.type, editItem.id, editItem.fields)
      setMsg({ t: 's', m: 'Gespeichert' }); setEditItem(null); setChangeCount(c => c + 1); await reload()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
    finally { setEditSaving(false) }
  }

  const doDelete = async (type, id, name) => {
    if (!confirm(`"${name}" löschen?`)) return
    try {
      const res = await api.sortDelete(type, id)
      setMsg({ t: 's', m: `"${res.name}" gelöscht${res.warning || ''}` }); setChangeCount(c => c + 1)
      setEditItem(null); await reload()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const doCreate = async (type, parentId) => {
    try {
      await api.sortCreate(type, parentId, {})
      setChangeCount(c => c + 1); await reload()
      setMsg({ t: 's', m: `${type} erstellt` })
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const startEdit = (e, type, id, item) => {
    e.stopPropagation()
    const skip = ['id', 'kunden_id', 'liegenschaft_id', 'leistungen', 'kontakte', 'liegenschaften', '_count_lieg', '_count_leist']
    const fields = {}
    for (const [k, v] of Object.entries(item)) { if (!skip.includes(k)) fields[k] = v ?? '' }
    setEditItem({ type, id, fields })
    setMoveItem(null)
  }

  const startMove = (e, type, id, name) => {
    e.stopPropagation()
    setMoveItem({ type, id, name }); setEditItem(null)
    const t = { liegenschaft: 'Kunden', leistung: 'Liegenschaft', kontakt: 'Kunden oder Liegenschaft' }
    setMsg({ t: 'i', m: `Klicke auf ${t[type] || 'Ziel'} um "${name}" zu verschieben.` })
  }

  const handleTargetClick = (targetType, targetId) => {
    if (!moveItem) return
    if (moveItem.type === 'liegenschaft' && targetType === 'kunde') doMove('liegenschaft', moveItem.id, targetId)
    else if (moveItem.type === 'leistung' && targetType === 'liegenschaft') doMove('leistung', moveItem.id, targetId)
    else if (moveItem.type === 'kontakt' && (targetType === 'kunde' || targetType === 'liegenschaft')) doMove('kontakt', moveItem.id, targetId)
    else setMsg({ t: 'e', m: 'Kann nicht hierher verschoben werden' })
  }

  const isTarget = (type) => {
    if (!moveItem) return false
    return (moveItem.type === 'liegenschaft' && type === 'kunde') ||
           (moveItem.type === 'leistung' && type === 'liegenschaft') ||
           (moveItem.type === 'kontakt' && (type === 'kunde' || type === 'liegenschaft'))
  }

  const loadDiff = async () => { try { setDiff(await api.sortDiff()); setShowDiff(true) } catch (e) { setMsg({ t: 'e', m: e.message }) } }
  const apply = async () => {
    if (!confirm('Alle Änderungen in die Original-DB zurückschreiben?\nBackup wird erstellt.')) return
    setLoading(true)
    try { const r = await api.sortApply(); setMsg({ t: 's', m: r.message }); setChangeCount(0) }
    catch (e) { setMsg({ t: 'e', m: e.message }) } finally { setLoading(false) }
  }
  const reset = async () => { if (confirm('Verwerfen?')) await init() }

  const toggleK = id => setExpandedKunden(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n })
  const toggleL = id => setExpandedLieg(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n })

  const q = search.toLowerCase()
  const filtered = tree?.filter(k => !q || k.name?.toLowerCase().includes(q) ||
    k.liegenschaften?.some(l => l.belegenheit?.toLowerCase().includes(q)))

  const mc = { s: ['#064e3b', '#6ee7b7'], e: ['#7f1d1d', '#fca5a5'], i: ['#1e3a5f', '#93c5fd'] }

  // Inline Edit — erscheint direkt am Element
  const InlineEdit = ({ type, id }) => {
    if (!editItem || editItem.type !== type || editItem.id !== id) return null
    return (
      <div ref={editRef} style={{ padding: 10, margin: '2px 0 4px', background: 'var(--bg-card)', border: '2px solid #3b82f6', borderRadius: 6 }}
        onClick={e => e.stopPropagation()}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: 6 }}>
          {Object.entries(editItem.fields).map(([key, val]) => (
            <div key={key}>
              <div style={{ color: 'var(--text-dim)', fontSize: 9 }}>{key}</div>
              <input value={val ?? ''} onChange={e => setEditItem(p => ({ ...p, fields: { ...p.fields, [key]: e.target.value } }))}
                style={{ width: '100%', padding: '4px 6px', borderRadius: 4, fontSize: 11, border: '1px solid var(--border)', background: 'var(--bg-input)', color: 'var(--text)', boxSizing: 'border-box' }} />
            </div>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 4, marginTop: 6 }}>
          <button onClick={doEdit} disabled={editSaving} style={{ ...abtn, background: '#10b981', color: '#fff' }}>
            <Save size={11} /> {editSaving ? '...' : 'Speichern'}
          </button>
          <button onClick={() => setEditItem(null)} style={abtn}>Abbrechen</button>
        </div>
      </div>
    )
  }

  // Action-Buttons direkt am Element
  const Actions = ({ type, id, name, item }) => (
    <span style={{ display: 'inline-flex', gap: 1, marginLeft: 'auto', flexShrink: 0 }} onClick={e => e.stopPropagation()}>
      <button onClick={e => startEdit(e, type, id, item)} title="Bearbeiten" style={ibtn}><Edit3 size={11} color="#3b82f6" /></button>
      <button onClick={e => startMove(e, type, id, name)} title="Verschieben" style={ibtn}><MoveRight size={11} color="#f59e0b" /></button>
      <button onClick={e => { e.stopPropagation(); doDelete(type, id, name) }} title="Löschen" style={ibtn}><Trash2 size={11} color="#ef4444" /></button>
    </span>
  )

  if (!tree) return (
    <div style={{ maxWidth: 800, margin: '40px auto', textAlign: 'center' }}>
      <Package size={48} color="var(--text-dim)" style={{ margin: '0 auto 16px' }} />
      <h2 style={{ color: 'var(--text)', fontSize: 20, marginBottom: 8 }}>Visuelles Sortierungstool</h2>
      <p style={{ color: 'var(--text-muted)', fontSize: 14, maxWidth: 520, margin: '0 auto 24px' }}>
        Daten sortieren, bearbeiten, verschieben und löschen. Alles auf einer Kopie.
      </p>
      <button onClick={init} disabled={loading} style={{
        padding: '12px 32px', borderRadius: 8, border: 'none', fontSize: 16, fontWeight: 700,
        cursor: 'pointer', background: 'var(--accent)', color: '#fff', display: 'inline-flex', alignItems: 'center', gap: 8,
      }}><Play size={18} /> {loading ? 'Erstelle...' : 'Sortierung starten'}</button>
    </div>
  )

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      {/* Toolbar */}
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center', padding: 8, background: 'var(--bg-card)', borderRadius: 8, border: '1px solid var(--border)', marginBottom: 8 }}>
        {moveItem && (
          <div style={{ padding: '4px 10px', borderRadius: 4, background: '#1e3a5f', color: '#93c5fd', fontSize: 12, display: 'flex', alignItems: 'center', gap: 4, border: '2px solid #3b82f6', animation: 'pulse 1.5s infinite' }}>
            <MoveRight size={12} /> <strong>{moveItem.name?.substring(0, 25)}</strong> — Klicke auf Ziel
            <button onClick={() => { setMoveItem(null); setMsg(null) }} style={{ ...ibtn, color: '#93c5fd' }}><X size={12} /></button>
          </div>
        )}
        <button onClick={loadDiff} style={tbtn}><GitCompare size={12} /> Diff ({changeCount})</button>
        <button onClick={apply} disabled={loading} style={{ ...tbtn, background: '#10b981', color: '#fff', border: 'none', fontWeight: 700, padding: '7px 16px' }}>
          <Upload size={13} /> In Original-DB zurückschreiben
        </button>
        <button onClick={reset} style={tbtn}><RotateCcw size={12} /> Reset</button>
        <div style={{ flex: 1 }} />
        <div style={{ position: 'relative' }}>
          <Search size={12} color="var(--text-dim)" style={{ position: 'absolute', left: 8, top: 7 }} />
          <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Suchen..."
            style={{ padding: '5px 8px 5px 26px', borderRadius: 5, border: '1px solid var(--border)', background: 'var(--bg-input)', color: 'var(--text)', fontSize: 11, width: 150 }} />
        </div>
      </div>

      {msg && <div style={{ padding: '5px 10px', borderRadius: 5, marginBottom: 6, fontSize: 11, background: (mc[msg.t]||mc.i)[0], color: (mc[msg.t]||mc.i)[1], display: 'flex', alignItems: 'center', gap: 4 }}>
        {msg.t === 's' ? <CheckCircle size={12} /> : msg.t === 'e' ? <XCircle size={12} /> : <AlertTriangle size={12} />} {msg.m}
      </div>}

      {check && <div style={{ padding: '3px 8px', borderRadius: 4, marginBottom: 6, fontSize: 10, background: check.ok ? '#064e3b' : '#7f1d1d', color: check.ok ? '#6ee7b7' : '#fca5a5', display: 'flex', gap: 8, alignItems: 'center' }}>
        {check.ok ? <CheckCircle size={10} /> : <XCircle size={10} />}
        {check.counts?.kunden}K · {check.counts?.liegenschaften}L · {check.counts?.leistungen}A · {check.counts?.kontakte}Ko
        {changeCount > 0 && <span style={{ marginLeft: 'auto', color: '#fbbf24' }}>{changeCount}x</span>}
      </div>}

      {showDiff && diff && (
        <div style={{ background: 'var(--bg-card)', borderRadius: 6, border: '1px solid var(--border)', padding: 8, marginBottom: 6, maxHeight: 180, overflowY: 'auto' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
            <span style={{ color: 'var(--text)', fontWeight: 700, fontSize: 12 }}>Änderungen ({diff.count})</span>
            <button onClick={() => setShowDiff(false)} style={{ background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>&times;</button>
          </div>
          {diff.diffs?.map((d, i) => (
            <div key={i} style={{ padding: '3px 4px', fontSize: 10, display: 'flex', alignItems: 'center', gap: 4, borderBottom: '1px solid var(--border)' }}>
              <span style={{ padding: '0 3px', borderRadius: 2, background: '#1e3a5f', color: '#93c5fd', fontSize: 8 }}>{d.type}</span>
              <strong style={{ color: 'var(--text)' }}>{d.name}</strong>
              <span style={{ color: '#ef4444' }}>{d.old_value}</span> <ArrowRight size={8} /> <span style={{ color: '#10b981' }}>{d.new_value}</span>
            </div>
          ))}
        </div>
      )}

      {/* BAUM */}
      <div style={{ background: 'var(--bg-card)', borderRadius: 8, border: '1px solid var(--border)' }}>
        <div onClick={() => doCreate('kunde', 0)} style={{ padding: '5px 12px', cursor: 'pointer', fontSize: 10, color: 'var(--accent)', display: 'flex', alignItems: 'center', gap: 3, borderBottom: '1px solid var(--border)' }}>
          <Plus size={10} /> Neuer Kunde
        </div>

        {(filtered || []).map(kunde => {
          const kt = isTarget('kunde')
          return (
            <div key={kunde.id} style={{ borderBottom: '1px solid var(--border)' }}>
              <div onClick={() => kt ? handleTargetClick('kunde', kunde.id) : toggleK(kunde.id)}
                style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '7px 10px', cursor: 'pointer',
                  background: kt ? 'rgba(16,185,129,0.08)' : 'transparent', borderLeft: kt ? '3px solid #10b981' : '3px solid transparent' }}>
                {expandedKunden.has(kunde.id) ? <ChevronDown size={13} color="var(--accent)" /> : <ChevronRight size={13} color="var(--text-dim)" />}
                <Users size={13} color="var(--accent)" />
                <span style={{ color: 'var(--text)', fontWeight: 700, fontSize: 13 }}>{kunde.name}</span>
                <span style={{ color: 'var(--text-dim)', fontSize: 9 }}>{kunde._count_lieg}</span>
                {kt && <span style={{ color: '#10b981', fontSize: 9, fontWeight: 700 }}>← Hierher</span>}
                <Actions type="kunde" id={kunde.id} name={kunde.name} item={kunde} />
              </div>
              <InlineEdit type="kunde" id={kunde.id} />

              {expandedKunden.has(kunde.id) && (
                <div style={{ paddingLeft: 16 }}>
                  {kunde.kontakte?.map(c => (
                    <div key={`c${c.id}`}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '2px 10px', fontSize: 11 }}>
                        <User size={10} color="#8b5cf6" />
                        <span style={{ color: 'var(--text-secondary)' }}>{c.name}</span>
                        {c.rolle && <span style={{ color: 'var(--text-dim)', fontSize: 9 }}>({c.rolle})</span>}
                        <Actions type="kontakt" id={c.id} name={c.name} item={c} />
                      </div>
                      <InlineEdit type="kontakt" id={c.id} />
                    </div>
                  ))}

                  {kunde.liegenschaften?.map(lieg => {
                    const lt = isTarget('liegenschaft')
                    return (
                      <div key={`l${lieg.id}`}>
                        <div onClick={() => lt ? handleTargetClick('liegenschaft', lieg.id) : toggleL(lieg.id)}
                          style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '4px 10px', cursor: 'pointer',
                            background: lt ? 'rgba(59,130,246,0.06)' : 'transparent', borderLeft: lt ? '3px solid #3b82f6' : '3px solid transparent' }}>
                          {expandedLieg.has(lieg.id) ? <ChevronDown size={11} color="var(--text-muted)" /> : <ChevronRight size={11} color="var(--text-dim)" />}
                          <MapPin size={11} color="#3b82f6" />
                          <span style={{ color: 'var(--text)', fontSize: 12, fontWeight: 500 }}>{lieg.belegenheit}</span>
                          {lieg.stadtteil && lieg.stadtteil !== 'Unbekannt' && <span style={{ color: 'var(--text-dim)', fontSize: 9 }}>{lieg.stadtteil}</span>}
                          <span style={{ color: 'var(--text-dim)', fontSize: 9 }}>{lieg._count_leist}</span>
                          {lt && <span style={{ color: '#3b82f6', fontSize: 9, fontWeight: 700 }}>← Hierher</span>}
                          <Actions type="liegenschaft" id={lieg.id} name={lieg.belegenheit} item={lieg} />
                        </div>
                        <InlineEdit type="liegenschaft" id={lieg.id} />

                        {expandedLieg.has(lieg.id) && (
                          <div style={{ paddingLeft: 24 }}>
                            {lieg.leistungen?.map(le => (
                              <div key={`le${le.id}`}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 8px', fontSize: 10 }}>
                                  <ClipboardList size={9} color="#f59e0b" />
                                  <span style={{ color: 'var(--text-secondary)' }}>{le.aufgabe}</span>
                                  {le.kategorie && <span style={{ padding: '0 3px', borderRadius: 2, background: 'rgba(139,92,246,0.1)', color: '#8b5cf6', fontSize: 8 }}>{le.kategorie}</span>}
                                  <Actions type="leistung" id={le.id} name={le.aufgabe} item={le} />
                                </div>
                                <InlineEdit type="leistung" id={le.id} />
                              </div>
                            ))}
                            {lieg.kontakte?.map(c => (
                              <div key={`lc${c.id}`}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 8px', fontSize: 10 }}>
                                  <User size={9} color="#8b5cf6" />
                                  <span style={{ color: 'var(--text-secondary)' }}>{c.name}</span>
                                  <Actions type="kontakt" id={c.id} name={c.name} item={c} />
                                </div>
                                <InlineEdit type="kontakt" id={c.id} />
                              </div>
                            ))}
                            <div style={{ display: 'flex', gap: 8, padding: '2px 8px' }}>
                              <span onClick={e => { e.stopPropagation(); doCreate('leistung', lieg.id) }}
                                style={{ color: '#f59e0b', fontSize: 9, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 2 }}><Plus size={8} /> Leistung</span>
                              <span onClick={e => { e.stopPropagation(); doCreate('kontakt', lieg.kunden_id) }}
                                style={{ color: '#8b5cf6', fontSize: 9, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 2 }}><Plus size={8} /> Kontakt</span>
                            </div>
                          </div>
                        )}
                      </div>
                    )
                  })}
                  <div onClick={e => { e.stopPropagation(); doCreate('liegenschaft', kunde.id) }}
                    style={{ padding: '3px 10px', cursor: 'pointer', fontSize: 9, color: '#3b82f6', display: 'flex', alignItems: 'center', gap: 2 }}><Plus size={9} /> Liegenschaft</div>

                  {/* Alle Leistungen des Kunden */}
                  <KundeLeistungen kunde={kunde} startEdit={startEdit} startMove={startMove} doDelete={doDelete}
                    editItem={editItem} setEditItem={setEditItem} editSaving={editSaving} doEdit={doEdit}
                    editRef={editRef} isTarget={isTarget} handleTargetClick={handleTargetClick}
                    Actions={Actions} InlineEdit={InlineEdit} />
                </div>
              )}
            </div>
          )
        })}
      </div>
      <style>{`@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.5; } }`}</style>
    </div>
  )
}

function KundeLeistungen({ kunde, Actions, InlineEdit }) {
  const [open, setOpen] = useState(false)
  const [expandedAufg, setExpandedAufg] = useState(new Set())
  const [masterEdit, setMasterEdit] = useState(null) // { kat, aufgabe, fields }
  const [masterSaving, setMasterSaving] = useState(false)
  const [masterMsg, setMasterMsg] = useState(null)

  const allLeistungen = []
  for (const lieg of (kunde.liegenschaften || [])) {
    for (const le of (lieg.leistungen || [])) {
      allLeistungen.push({ ...le, _lieg: lieg.belegenheit })
    }
  }
  if (allLeistungen.length === 0) return null

  const byKat = {}
  for (const le of allLeistungen) {
    const k = le.kategorie || 'Sonstige'
    if (!byKat[k]) byKat[k] = { aufgaben: {}, total: 0 }
    byKat[k].total++
    const key = le.aufgabe
    if (!byKat[k].aufgaben[key]) byKat[k].aufgaben[key] = { name: key, frequenz: le.soll_frequenz, count: 0, items: [] }
    byKat[k].aufgaben[key].count++
    byKat[k].aufgaben[key].items.push(le)
  }

  const uniqueCount = Object.values(byKat).reduce((s, k) => s + Object.keys(k.aufgaben).length, 0)
  const toggleAufg = (key) => setExpandedAufg(p => { const n = new Set(p); n.has(key) ? n.delete(key) : n.add(key); return n })

  const startMasterEdit = (e, kat, aufg) => {
    e.stopPropagation()
    setMasterEdit({
      kat, aufgabe: aufg.name,
      fields: { aufgabe: aufg.name, kategorie: kat, soll_frequenz: aufg.frequenz || '', anmerkung: aufg.items[0]?.anmerkung || '' }
    })
  }

  const saveMasterEdit = async () => {
    if (!masterEdit) return
    setMasterSaving(true); setMasterMsg(null)
    try {
      const res = await api.sortBulkEdit(masterEdit.kat, masterEdit.aufgabe, kunde.id, masterEdit.fields)
      setMasterMsg({ t: 's', m: `${res.count} Einträge geändert` })
      setMasterEdit(null)
      // Baum neu laden
      const data = await api.sortTree()
      if (data.tree) window.location.reload() // Einfachste Methode den Baum zu refreshen
    } catch (e) { setMasterMsg({ t: 'e', m: e.message }) }
    finally { setMasterSaving(false) }
  }

  return (
    <div style={{ borderTop: '1px solid var(--border)', marginTop: 4 }}>
      <div onClick={() => setOpen(!open)}
        style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '5px 10px', cursor: 'pointer',
          background: open ? 'rgba(245,158,11,0.05)' : 'transparent' }}>
        {open ? <ChevronDown size={12} color="#f59e0b" /> : <ChevronRight size={12} color="var(--text-dim)" />}
        <ClipboardList size={12} color="#f59e0b" />
        <span style={{ color: '#f59e0b', fontSize: 11, fontWeight: 700 }}>Leistungsübersicht</span>
        <span style={{ color: 'var(--text-dim)', fontSize: 9 }}>{uniqueCount} Typen, {Object.keys(byKat).length} Kat., {allLeistungen.length} gesamt</span>
      </div>

      {open && (
        <div style={{ paddingLeft: 20 }}>
          {Object.entries(byKat).sort((a, b) => a[0].localeCompare(b[0])).map(([kat, data]) => (
            <div key={kat} style={{ marginBottom: 4 }}>
              <div style={{ padding: '3px 8px', fontSize: 10, fontWeight: 700, color: '#8b5cf6', background: 'rgba(139,92,246,0.06)', borderRadius: 3, marginBottom: 1 }}>
                {kat} ({data.total}x)
              </div>
              {Object.values(data.aufgaben).sort((a, b) => b.count - a.count).map(aufg => {
                const aufgKey = `${kat}_${aufg.name}`
                const isExp = expandedAufg.has(aufgKey)
                return (
                  <div key={aufg.name}>
                    <div onClick={() => toggleAufg(aufgKey)}
                      style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '2px 12px', fontSize: 10, cursor: 'pointer' }}>
                      {aufg.count > 1 ? (isExp ? <ChevronDown size={9} color="var(--text-dim)" /> : <ChevronRight size={9} color="var(--text-dim)" />) : <span style={{ width: 9 }} />}
                      <ClipboardList size={9} color="#f59e0b" />
                      <span style={{ color: 'var(--text-secondary)', flex: 1 }}>{aufg.name}</span>
                      {aufg.frequenz && <span style={{ color: 'var(--text-dim)', fontSize: 8 }}>{aufg.frequenz}</span>}
                      <span style={{ color: '#3b82f6', fontSize: 8, padding: '0 4px', background: 'rgba(59,130,246,0.08)', borderRadius: 2 }}>
                        {aufg.count}x in {new Set(aufg.items.map(i => i._lieg)).size} Lieg.
                      </span>
                      {/* Master-Edit Button */}
                      <button onClick={e => startMasterEdit(e, kat, aufg)} title="Alle gleichzeitig bearbeiten (Master)"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 2, padding: '1px 5px', borderRadius: 3, border: '1px solid #f59e0b', background: 'rgba(245,158,11,0.1)', color: '#f59e0b', cursor: 'pointer', fontSize: 8, fontWeight: 600, marginLeft: 2 }}>
                        <Edit3 size={8} /> Master
                      </button>
                    </div>
                    {/* Master-Edit Formular */}
                    {masterEdit && masterEdit.kat === kat && masterEdit.aufgabe === aufg.name && (
                      <div style={{ padding: 8, margin: '2px 12px 4px', background: 'var(--bg-card)', border: '2px solid #f59e0b', borderRadius: 6 }}
                        onClick={e => e.stopPropagation()}>
                        <div style={{ color: '#f59e0b', fontSize: 10, fontWeight: 700, marginBottom: 6 }}>
                          Master-Bearbeitung — ändert alle {aufg.count} Einträge gleichzeitig
                        </div>
                        {masterMsg && <div style={{ padding: '3px 6px', borderRadius: 3, marginBottom: 4, fontSize: 9, background: masterMsg.t === 's' ? '#064e3b' : '#7f1d1d', color: masterMsg.t === 's' ? '#6ee7b7' : '#fca5a5' }}>{masterMsg.m}</div>}
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gap: 4 }}>
                          {Object.entries(masterEdit.fields).map(([key, val]) => (
                            <div key={key}>
                              <div style={{ color: 'var(--text-dim)', fontSize: 8 }}>{key}</div>
                              <input value={val ?? ''} onChange={e => setMasterEdit(p => ({ ...p, fields: { ...p.fields, [key]: e.target.value } }))}
                                style={{ width: '100%', padding: '3px 6px', borderRadius: 4, fontSize: 10, border: '1px solid var(--border)', background: 'var(--bg-input)', color: 'var(--text)', boxSizing: 'border-box' }} />
                            </div>
                          ))}
                        </div>
                        <div style={{ display: 'flex', gap: 4, marginTop: 6 }}>
                          <button onClick={saveMasterEdit} disabled={masterSaving}
                            style={{ display: 'inline-flex', alignItems: 'center', gap: 3, padding: '3px 10px', borderRadius: 4, border: 'none', background: '#f59e0b', color: '#000', cursor: 'pointer', fontSize: 10, fontWeight: 700 }}>
                            <Save size={10} /> {masterSaving ? '...' : `Alle ${aufg.count} ändern`}
                          </button>
                          <button onClick={() => { setMasterEdit(null); setMasterMsg(null) }}
                            style={{ padding: '3px 8px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--bg-input)', color: 'var(--text-muted)', cursor: 'pointer', fontSize: 10 }}>Abbrechen</button>
                        </div>
                      </div>
                    )}
                    {/* Einzelne Instanzen aufklappen — editierbar */}
                    {isExp && (
                      <div style={{ paddingLeft: 24 }}>
                        {aufg.items.map(le => (
                          <div key={`ule${le.id}`}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 8px', fontSize: 9 }}>
                              <span style={{ color: 'var(--text-dim)' }}>↳</span>
                              <span style={{ color: 'var(--text-secondary)' }}>{le.aufgabe}</span>
                              <span style={{ color: '#3b82f6', fontSize: 7, padding: '0 3px', background: 'rgba(59,130,246,0.08)', borderRadius: 2 }}>{le._lieg?.substring(0, 22)}</span>
                              <Actions type="leistung" id={le.id} name={le.aufgabe} item={le} />
                            </div>
                            <InlineEdit type="leistung" id={le.id} />
                          </div>
                        ))}
                      </div>
                    )}
                    {/* Einzeleintrag direkt editierbar wenn nur 1 */}
                    {aufg.count === 1 && (
                      <div style={{ paddingLeft: 24 }}>
                        <InlineEdit type="leistung" id={aufg.items[0].id} />
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

const tbtn = { display: 'flex', alignItems: 'center', gap: 4, padding: '5px 10px', borderRadius: 5, border: '1px solid var(--border)', background: 'var(--bg-input)', color: 'var(--text-muted)', cursor: 'pointer', fontSize: 11 }
const ibtn = { display: 'inline-flex', alignItems: 'center', padding: 3, borderRadius: 3, border: 'none', background: 'transparent', cursor: 'pointer' }
const abtn = { display: 'inline-flex', alignItems: 'center', gap: 3, padding: '3px 8px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--bg-input)', color: 'var(--text-muted)', cursor: 'pointer', fontSize: 10 }
