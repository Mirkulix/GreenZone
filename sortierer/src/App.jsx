import { useState, useRef, useEffect } from 'react'
import {
  Play, RotateCcw, CheckCircle, XCircle, ArrowRight, ChevronDown, ChevronRight,
  Search, AlertTriangle, GitCompare, Users, MapPin, ClipboardList, User,
  Package, MoveRight, Edit3, Save, Trash2, Plus, X, LogOut, Clock, History,
  HelpCircle
} from 'lucide-react'

const BASE = `${window.location.origin}/api`

// ─── API Helper ───
async function req(path, opts = {}) {
  const token = sessionStorage.getItem('sort_token')
  const h = { ...opts.headers }
  if (token) h['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${BASE}${path}`, { ...opts, headers: h })
  if (res.status === 401) { sessionStorage.removeItem('sort_token'); window.location.reload(); return }
  if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || `Fehler ${res.status}`) }
  return res.json()
}
const post = (p, b) => req(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) })
const put = (p, b) => req(p, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) })
const del = (p) => req(p, { method: 'DELETE' })

// ─── Login ───
function LoginPage({ onLogin }) {
  const [user, setUser] = useState('')
  const [pw, setPw] = useState('')
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault(); setErr(''); setLoading(true)
    try {
      const data = await post('/auth/login', { username: user, password: pw })
      if (data.requires_2fa) { setErr('2FA nicht unterstützt im Sortierer'); setLoading(false); return }
      sessionStorage.setItem('sort_token', data.token)
      onLogin(data.username || data.display_name || user)
    } catch (e) { setErr('Benutzername oder Passwort falsch') }
    finally { setLoading(false) }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#111827', fontFamily: 'system-ui' }}>
      <form onSubmit={submit} style={{ background: '#1f2937', borderRadius: 12, padding: '2.5rem 2rem', width: 360, border: '1px solid #374151' }}>
        <h1 style={{ color: '#10b981', textAlign: 'center', marginBottom: 4, fontSize: '1.4rem' }}>GreenZone</h1>
        <p style={{ color: '#6b7280', textAlign: 'center', marginBottom: '1.5rem', fontSize: '0.85rem' }}>Daten-Sortierung</p>
        {err && <div style={{ background: '#7f1d1d', color: '#fca5a5', padding: '6px 10px', borderRadius: 6, marginBottom: 12, fontSize: 13 }}>{err}</div>}
        <label style={{ color: '#9ca3af', fontSize: 13, display: 'block', marginBottom: 4 }}>Benutzer</label>
        <input value={user} onChange={e => setUser(e.target.value)} autoFocus required
          style={{ width: '100%', padding: '8px 12px', borderRadius: 6, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', fontSize: 14, marginBottom: 12, boxSizing: 'border-box' }} />
        <label style={{ color: '#9ca3af', fontSize: 13, display: 'block', marginBottom: 4 }}>Passwort</label>
        <input type="password" value={pw} onChange={e => setPw(e.target.value)} required
          style={{ width: '100%', padding: '8px 12px', borderRadius: 6, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', fontSize: 14, marginBottom: 16, boxSizing: 'border-box' }} />
        <button type="submit" disabled={loading} style={{
          width: '100%', padding: '10px', borderRadius: 6, border: 'none', background: '#10b981', color: '#fff', fontSize: 15, fontWeight: 700, cursor: 'pointer'
        }}>{loading ? 'Anmelden...' : 'Anmelden'}</button>
      </form>
    </div>
  )
}

// ─── Haupt-App ───
export default function App() {
  const [authed, setAuthed] = useState(false)
  const [username, setUsername] = useState('')
  const [checking, setChecking] = useState(true)

  useEffect(() => {
    const t = sessionStorage.getItem('sort_token')
    if (!t) { setChecking(false); return }
    req('/auth/verify').then(d => { setAuthed(true); setUsername(d.username) })
      .catch(() => sessionStorage.removeItem('sort_token'))
      .finally(() => setChecking(false))
  }, [])

  if (checking) return <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#111827', color: '#6b7280', fontFamily: 'system-ui' }}>Laden...</div>
  if (!authed) return <LoginPage onLogin={(u) => { setAuthed(true); setUsername(u) }} />
  return <SortiererApp username={username} onLogout={() => { sessionStorage.removeItem('sort_token'); setAuthed(false) }} />
}

// ─── Sortierer ───
function SortiererApp({ username, onLogout }) {
  const [tree, setTree] = useState(null)
  const [check, setCheck] = useState(null)
  const [loading, setLoading] = useState(false)
  const [msg, setMsg] = useState(null)
  const [search, setSearch] = useState('')
  const [expK, setExpK] = useState(new Set())
  const [expL, setExpL] = useState(new Set())
  const [changeCount, setChangeCount] = useState(0)
  const [moveItem, setMoveItem] = useState(null)
  const [editItem, setEditItem] = useState(null)
  const [editSaving, setEditSaving] = useState(false)
  const [history, setHistory] = useState([])
  const [showHistory, setShowHistory] = useState(false)
  const [showHelp, setShowHelp] = useState(false)
  const editRef = useRef(null)

  useEffect(() => { if (editItem && editRef.current) editRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' }) }, [editItem])

  // Beim Start bestehende Kopie laden
  useEffect(() => {
    req('/sort/tree').then(d => { setTree(d.tree); setCheck(d.check); setExpK(new Set(d.tree.map(k => k.id))) }).catch(() => {})
    loadHistory()
  }, [])

  const loadHistory = () => {
    req('/sort/history').then(d => setHistory(d.entries || [])).catch(() => {})
  }

  const init = async () => {
    setLoading(true); setMsg(null); setChangeCount(0); setMoveItem(null); setEditItem(null)
    try {
      const d = await post('/sort/init', {})
      setTree(d.tree); setCheck(d.check); setExpK(new Set(d.tree.map(k => k.id)))
      setMsg({ t: 's', m: 'Kopie erstellt.' }); loadHistory()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
    finally { setLoading(false) }
  }

  const reload = async () => {
    try { const d = await req('/sort/tree'); setTree(d.tree); setCheck(d.check); loadHistory() }
    catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const doMove = async (type, id, pid) => {
    try {
      const r = await put('/sort/move', { type, id, new_parent_id: pid })
      setMsg({ t: 's', m: '✅ ' + r.detail }); setCheck(r.check); setChangeCount(c => c + 1)
      setMoveItem(null); await reload()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const doEdit = async () => {
    if (!editItem) return; setEditSaving(true)
    try {
      await put('/sort/edit', { type: editItem.type, id: editItem.id, fields: editItem.fields })
      setMsg({ t: 's', m: 'Gespeichert' }); setEditItem(null); setChangeCount(c => c + 1); await reload()
    } catch (e) { setMsg({ t: 'e', m: e.message }) } finally { setEditSaving(false) }
  }

  const doDelete = async (type, id, name) => {
    if (!confirm(`"${name}" wirklich löschen?\n\nDiese Aktion wird in der Historie gespeichert und kann wiederhergestellt werden.`)) return
    try {
      const r = await del(`/sort/delete?type=${type}&id=${id}`)
      setMsg({ t: 's', m: `"${r.name}" gelöscht${r.warning || ''}` }); setChangeCount(c => c + 1); setEditItem(null); await reload()
    } catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const doCreate = async (type, pid) => {
    try { await post('/sort/create', { type, parent_id: pid, fields: {} }); setChangeCount(c => c + 1); await reload(); setMsg({ t: 's', m: `${type} erstellt` }) }
    catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const restoreHistory = async (entryId) => {
    if (!confirm('Zu diesem Stand wiederherstellen?')) return
    try { await post(`/sort/history/restore/${entryId}`, {}); setMsg({ t: 's', m: 'Wiederhergestellt' }); await reload() }
    catch (e) { setMsg({ t: 'e', m: e.message }) }
  }

  const startEdit = (e, type, id, item) => {
    e.stopPropagation()
    const skip = ['id', 'kunden_id', 'liegenschaft_id', 'leistungen', 'kontakte', 'liegenschaften', '_count_lieg', '_count_leist']
    const fields = {}; for (const [k, v] of Object.entries(item)) { if (!skip.includes(k)) fields[k] = v ?? '' }
    setEditItem({ type, id, fields }); setMoveItem(null)
  }

  const startMove = (e, type, id, name) => {
    e.stopPropagation(); setMoveItem({ type, id, name }); setEditItem(null)
    const t = { liegenschaft: 'Kunden', leistung: 'Liegenschaft', kontakt: 'Kunden/Liegenschaft' }
    setMsg({ t: 'i', m: `Klicke auf ${t[type]} um "${name}" zu verschieben.` })
  }

  const onTarget = (tt, tid) => {
    if (!moveItem) return
    if (moveItem.type === 'liegenschaft' && tt === 'kunde') doMove('liegenschaft', moveItem.id, tid)
    else if (moveItem.type === 'leistung' && tt === 'liegenschaft') doMove('leistung', moveItem.id, tid)
    else if (moveItem.type === 'kontakt' && (tt === 'kunde' || tt === 'liegenschaft')) doMove('kontakt', moveItem.id, tid)
    else setMsg({ t: 'e', m: 'Kann nicht hierher' })
  }

  const isTgt = (t) => moveItem && ((moveItem.type === 'liegenschaft' && t === 'kunde') || (moveItem.type === 'leistung' && t === 'liegenschaft') || (moveItem.type === 'kontakt' && (t === 'kunde' || t === 'liegenschaft')))

  const tK = id => setExpK(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n })
  const tL = id => setExpL(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n })

  const q = search.toLowerCase()
  const filtered = tree?.filter(k => !q || k.name?.toLowerCase().includes(q) || k.liegenschaften?.some(l => l.belegenheit?.toLowerCase().includes(q)))

  const mc = { s: ['#064e3b', '#6ee7b7'], e: ['#7f1d1d', '#fca5a5'], i: ['#1e3a5f', '#93c5fd'] }

  const InlineEdit = ({ type, id }) => {
    if (!editItem || editItem.type !== type || editItem.id !== id) return null
    return (
      <div ref={editRef} style={{ padding: 8, margin: '2px 4px', background: '#1f2937', border: '2px solid #3b82f6', borderRadius: 6 }} onClick={e => e.stopPropagation()}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 4 }}>
          {Object.entries(editItem.fields).map(([key, val]) => (
            <div key={key}>
              <div style={{ color: '#6b7280', fontSize: 9 }}>{key}</div>
              <input value={val ?? ''} onChange={e => setEditItem(p => ({ ...p, fields: { ...p.fields, [key]: e.target.value } }))}
                style={{ width: '100%', padding: '3px 6px', borderRadius: 4, fontSize: 11, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', boxSizing: 'border-box' }} />
            </div>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 4, marginTop: 6 }}>
          <button onClick={doEdit} disabled={editSaving} style={{ ...ab, background: '#10b981', color: '#fff' }}><Save size={10} /> {editSaving ? '...' : 'Speichern'}</button>
          <button onClick={() => setEditItem(null)} style={ab}>Abbrechen</button>
        </div>
      </div>
    )
  }

  const Act = ({ type, id, name, item }) => (
    <span style={{ display: 'inline-flex', gap: 1, marginLeft: 'auto', flexShrink: 0 }} onClick={e => e.stopPropagation()}>
      <button onClick={e => startEdit(e, type, id, item)} title="Bearbeiten" style={ib}><Edit3 size={11} color="#3b82f6" /></button>
      <button onClick={e => startMove(e, type, id, name)} title="Verschieben" style={ib}><MoveRight size={11} color="#f59e0b" /></button>
      <button onClick={e => { e.stopPropagation(); doDelete(type, id, name) }} title="Löschen" style={ib}><Trash2 size={11} color="#ef4444" /></button>
    </span>
  )

  // Start-Screen
  if (!tree) return (
    <div style={{ minHeight: '100vh', background: '#111827', fontFamily: 'system-ui', color: '#e5e7eb' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', padding: '12px 20px', borderBottom: '1px solid #1e293b' }}>
        <span style={{ color: '#10b981', fontWeight: 700 }}>GreenZone Daten-Sortierung</span>
        <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ color: '#6b7280', fontSize: 12 }}>{username}</span>
          <button onClick={onLogout} style={{ ...ab, gap: 4 }}><LogOut size={12} /> Abmelden</button>
        </span>
      </div>
      <div style={{ maxWidth: 500, margin: '60px auto', textAlign: 'center' }}>
        <Package size={48} color="#6b7280" style={{ margin: '0 auto 16px' }} />
        <h2 style={{ fontSize: 20, marginBottom: 8 }}>Daten-Sortierung</h2>
        <p style={{ color: '#6b7280', fontSize: 13, marginBottom: 16 }}>
          Daten bearbeiten, verschieben und sortieren. Alle Änderungen werden sofort gesichert. Die Original-Datenbank wird nicht verändert.
        </p>
        <div style={{ textAlign: 'left', background: '#1f2937', borderRadius: 8, padding: 14, marginBottom: 20, border: '1px solid #374151', fontSize: 12, color: '#9ca3af', lineHeight: 1.6 }}>
          <div style={{ color: '#e5e7eb', fontWeight: 700, marginBottom: 6 }}>Was Sie hier tun können:</div>
          <div>✏️ <strong style={{ color: '#d1d5db' }}>Bearbeiten</strong> — Daten direkt ändern (Name, Adresse, Aufgaben...)</div>
          <div>➡️ <strong style={{ color: '#d1d5db' }}>Verschieben</strong> — Liegenschaften zwischen Kunden, Leistungen zwischen Liegenschaften</div>
          <div>🗑️ <strong style={{ color: '#d1d5db' }}>Löschen</strong> — Einträge entfernen</div>
          <div>➕ <strong style={{ color: '#d1d5db' }}>Neu anlegen</strong> — Kunden, Liegenschaften, Leistungen, Kontakte</div>
          <div>🔶 <strong style={{ color: '#d1d5db' }}>Master-Edit</strong> — Gleiche Leistungen in allen Liegenschaften gleichzeitig ändern</div>
          <div style={{ marginTop: 8, color: '#6b7280', fontSize: 11 }}>Alle Änderungen sind sofort gesichert. Die Original-Datenbank wird erst vom Administrator übernommen.</div>
        </div>
        <button onClick={init} disabled={loading} style={{
          padding: '12px 32px', borderRadius: 8, border: 'none', fontSize: 16, fontWeight: 700, cursor: 'pointer', background: '#10b981', color: '#fff', display: 'inline-flex', alignItems: 'center', gap: 8,
        }}><Play size={18} /> {loading ? 'Erstelle...' : 'Sortierung starten'}</button>
      </div>
    </div>
  )

  return (
    <div style={{ minHeight: '100vh', background: '#111827', fontFamily: 'system-ui', color: '#e5e7eb' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 16px', borderBottom: '1px solid #1e293b', background: '#0f172a' }}>
        <span style={{ color: '#10b981', fontWeight: 700, fontSize: 14 }}>GreenZone Daten-Sortierung</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          {moveItem && (
            <div style={{ padding: '3px 8px', borderRadius: 4, background: '#1e3a5f', color: '#93c5fd', fontSize: 11, display: 'flex', alignItems: 'center', gap: 3, border: '1px solid #3b82f6', animation: 'pulse 1.5s infinite' }}>
              <MoveRight size={11} /> {moveItem.name?.substring(0, 20)}
              <button onClick={() => { setMoveItem(null); setMsg(null) }} style={{ ...ib, color: '#93c5fd' }}><X size={11} /></button>
            </div>
          )}
          <button onClick={() => setShowHistory(!showHistory)} style={{ ...ab, gap: 3 }}><History size={12} /> Historie</button>
          <button onClick={() => setShowHelp(!showHelp)} style={{ ...ab, gap: 3, background: showHelp ? '#1e3a5f' : undefined, border: showHelp ? '1px solid #3b82f6' : undefined }}><HelpCircle size={12} /> Hilfe</button>
          <button onClick={init} style={ab}><RotateCcw size={11} /> Reset</button>
          <span style={{ color: '#6b7280', fontSize: 11 }}>{username}</span>
          <button onClick={onLogout} style={{ ...ab, gap: 3 }}><LogOut size={11} /> Abmelden</button>
        </div>
      </div>

      {/* Hilfe */}
      {showHelp && (
        <div style={{ maxWidth: 1200, margin: '0 auto', padding: '12px 16px' }}>
          <div style={{ background: '#1f2937', borderRadius: 8, border: '1px solid #374151', padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ color: '#e5e7eb', margin: 0, fontSize: 16, display: 'flex', alignItems: 'center', gap: 8 }}><HelpCircle size={18} color="#3b82f6" /> Hilfe — Daten-Sortierung</h3>
              <button onClick={() => setShowHelp(false)} style={{ background: 'none', border: 'none', color: '#6b7280', cursor: 'pointer', fontSize: 18 }}>&times;</button>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, fontSize: 12, color: '#d1d5db', lineHeight: 1.7 }}>
              <div>
                <h4 style={{ color: '#10b981', fontSize: 13, marginBottom: 6 }}>Erste Schritte</h4>
                <ol style={{ paddingLeft: 18, margin: 0 }}>
                  <li><strong>"Sortierung starten"</strong> klicken — erstellt eine Arbeitskopie der Datenbank</li>
                  <li>Der Baum zeigt alle <strong>Kunden → Liegenschaften → Leistungen → Kontakte</strong></li>
                  <li>Kunden mit <strong>▶</strong> aufklappen um den Inhalt zu sehen</li>
                  <li>Alle Änderungen werden <strong>sofort gesichert</strong> — nichts geht verloren</li>
                  <li>Die <strong>Original-Datenbank wird nicht verändert</strong></li>
                </ol>

                <h4 style={{ color: '#3b82f6', fontSize: 13, marginTop: 14, marginBottom: 6 }}>Bearbeiten ✏️</h4>
                <ol style={{ paddingLeft: 18, margin: 0 }}>
                  <li>Klicke auf das <strong>✏️ Stift-Symbol</strong> rechts neben einem Eintrag</li>
                  <li>Ein Formular öffnet sich <strong>direkt unter dem Eintrag</strong></li>
                  <li>Felder ändern und <strong>"Speichern"</strong> klicken</li>
                  <li>Die Änderung gilt nur für diesen einen Eintrag</li>
                </ol>

                <h4 style={{ color: '#f59e0b', fontSize: 13, marginTop: 14, marginBottom: 6 }}>Verschieben ➡️</h4>
                <ol style={{ paddingLeft: 18, margin: 0 }}>
                  <li>Klicke auf das <strong>➡️ Pfeil-Symbol</strong> beim gewünschten Element</li>
                  <li>Oben erscheint: <em>"Verschiebe: [Name] — Klicke auf Ziel"</em></li>
                  <li>Gültige Ziele werden <strong>farbig markiert</strong> mit "← Hierher"</li>
                  <li>Auf das Ziel klicken — Element wird verschoben</li>
                </ol>

                <h4 style={{ color: '#ef4444', fontSize: 13, marginTop: 14, marginBottom: 6 }}>Löschen 🗑️</h4>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  <li>Klicke auf das <strong>🗑️ Mülleimer-Symbol</strong></li>
                  <li>Bestätigungsdialog erscheint</li>
                  <li>Kunden können nur gelöscht werden wenn sie <strong>keine Liegenschaften</strong> mehr haben</li>
                  <li>Bei Liegenschaften werden zugehörige Leistungen <strong>mit-gelöscht</strong></li>
                </ul>
              </div>

              <div>
                <h4 style={{ color: '#10b981', fontSize: 13, marginBottom: 6 }}>Neu anlegen ➕</h4>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  <li><strong>"+ Neuer Kunde"</strong> — ganz oben in der Liste</li>
                  <li><strong>"+ Liegenschaft"</strong> — unter den Liegenschaften eines Kunden</li>
                  <li><strong>"+ Leistung"</strong> und <strong>"+ Kontakt"</strong> — innerhalb einer aufgeklappten Liegenschaft</li>
                  <li>Neue Einträge mit ✏️ bearbeiten um die Felder auszufüllen</li>
                </ul>

                <h4 style={{ color: '#f59e0b', fontSize: 13, marginTop: 14, marginBottom: 6 }}>Master-Bearbeitung</h4>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  <li>In der <strong>"Leistungsübersicht"</strong> eines Kunden</li>
                  <li>Klicke auf <strong>"Master"</strong> neben einem Aufgabentyp</li>
                  <li>Ändert <strong>alle gleichen Leistungen gleichzeitig</strong> (z.B. "Rasenmähen" in allen 180 Liegenschaften)</li>
                  <li>Für <strong>individuelle Abweichungen</strong>: Aufgabe aufklappen (▶) und einzelne Instanz mit ✏️ bearbeiten</li>
                </ul>

                <h4 style={{ color: '#8b5cf6', fontSize: 13, marginTop: 14, marginBottom: 6 }}>Verschiebe-Regeln</h4>
                <table style={{ fontSize: 11, borderCollapse: 'collapse', width: '100%' }}>
                  <tbody>
                    <tr style={{ borderBottom: '1px solid #374151' }}><td style={{ padding: '4px 6px', color: '#9ca3af' }}>Liegenschaft</td><td style={{ padding: '4px 6px' }}>→ auf einen anderen <strong>Kunden</strong></td></tr>
                    <tr style={{ borderBottom: '1px solid #374151' }}><td style={{ padding: '4px 6px', color: '#9ca3af' }}>Leistung</td><td style={{ padding: '4px 6px' }}>→ auf eine andere <strong>Liegenschaft</strong></td></tr>
                    <tr><td style={{ padding: '4px 6px', color: '#9ca3af' }}>Kontakt</td><td style={{ padding: '4px 6px' }}>→ auf einen <strong>Kunden</strong> oder eine <strong>Liegenschaft</strong></td></tr>
                  </tbody>
                </table>

                <h4 style={{ color: '#14b8a6', fontSize: 13, marginTop: 14, marginBottom: 6 }}>Wichtige Hinweise</h4>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  <li>Alle Änderungen werden <strong>sofort gespeichert</strong> — bei Verbindungsabbruch geht nichts verloren</li>
                  <li>Sie arbeiten auf einer <strong>Kopie</strong> — die Original-Datenbank wird <strong>nicht</strong> verändert</li>
                  <li>Nur ein Administrator kann die Änderungen in die Original-Datenbank übernehmen</li>
                  <li><strong>"Reset"</strong> verwirft alle Änderungen und erstellt eine neue Kopie</li>
                  <li><strong>"Diff"</strong> zeigt alle bisherigen Änderungen</li>
                  <li><strong>"Historie"</strong> zeigt wer wann was geändert hat</li>
                  <li>Die <strong>Suche</strong> filtert nach Kunden- und Liegenschaftsnamen</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', maxWidth: 1200, margin: '0 auto' }}>
        {/* Hauptbereich */}
        <div style={{ flex: 1, padding: '8px 12px' }}>
          {/* Suche + Status */}
          <div style={{ display: 'flex', gap: 6, marginBottom: 6, alignItems: 'center' }}>
            <div style={{ position: 'relative', flex: 1 }}>
              <Search size={12} color="#6b7280" style={{ position: 'absolute', left: 8, top: 7 }} />
              <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Kunden oder Liegenschaften suchen..."
                style={{ width: '100%', padding: '5px 8px 5px 26px', borderRadius: 5, border: '1px solid #374151', background: '#1f2937', color: '#e5e7eb', fontSize: 12, boxSizing: 'border-box' }} />
            </div>
            {changeCount > 0 && <span style={{ padding: '3px 8px', borderRadius: 4, background: '#422006', color: '#fbbf24', fontSize: 10, fontWeight: 700 }}>{changeCount} Änderungen</span>}
          </div>

          {msg && <div style={{ padding: '4px 10px', borderRadius: 4, marginBottom: 6, fontSize: 11, background: (mc[msg.t]||mc.i)[0], color: (mc[msg.t]||mc.i)[1], display: 'flex', alignItems: 'center', gap: 4 }}>
            {msg.t === 's' ? <CheckCircle size={11} /> : msg.t === 'e' ? <XCircle size={11} /> : <AlertTriangle size={11} />} {msg.m}
          </div>}

          {check && <div style={{ padding: '3px 8px', borderRadius: 4, marginBottom: 6, fontSize: 9, background: check.ok ? '#064e3b' : '#7f1d1d', color: check.ok ? '#6ee7b7' : '#fca5a5', display: 'flex', gap: 8 }}>
            {check.ok ? <CheckCircle size={9} /> : <XCircle size={9} />} {check.counts?.kunden}K · {check.counts?.liegenschaften}L · {check.counts?.leistungen}A · {check.counts?.kontakte}Ko
          </div>}

          {/* Baum */}
          <div style={{ background: '#1f2937', borderRadius: 8, border: '1px solid #374151' }}>
            <div onClick={() => doCreate('kunde', 0)} style={{ padding: '4px 10px', cursor: 'pointer', fontSize: 10, color: '#10b981', display: 'flex', alignItems: 'center', gap: 3, borderBottom: '1px solid #374151' }}>
              <Plus size={9} /> Neuer Kunde
            </div>

            {(filtered || []).map(kunde => {
              const kt = isTgt('kunde')
              // Alle Leistungen des Kunden sammeln
              const allLeist = []
              for (const l of (kunde.liegenschaften || [])) for (const le of (l.leistungen || [])) allLeist.push({ ...le, _lieg: l.belegenheit })

              return (
                <div key={kunde.id} style={{ borderBottom: '1px solid #374151' }}>
                  <div onClick={() => kt ? onTarget('kunde', kunde.id) : tK(kunde.id)}
                    style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '6px 10px', cursor: 'pointer', borderLeft: kt ? '3px solid #10b981' : '3px solid transparent', background: kt ? 'rgba(16,185,129,0.06)' : 'transparent' }}>
                    {expK.has(kunde.id) ? <ChevronDown size={12} color="#10b981" /> : <ChevronRight size={12} color="#6b7280" />}
                    <Users size={12} color="#10b981" />
                    <span style={{ fontWeight: 700, fontSize: 13 }}>{kunde.name}</span>
                    <span style={{ color: '#6b7280', fontSize: 9 }}>{kunde._count_lieg}L · {allLeist.length}A</span>
                    {kt && <span style={{ color: '#10b981', fontSize: 9, fontWeight: 700 }}>← Hierher</span>}
                    <Act type="kunde" id={kunde.id} name={kunde.name} item={kunde} />
                  </div>
                  <InlineEdit type="kunde" id={kunde.id} />

                  {expK.has(kunde.id) && (
                    <div style={{ paddingLeft: 14 }}>
                      {/* Kontakte */}
                      {kunde.kontakte?.map(c => (
                        <div key={`c${c.id}`}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '2px 8px', fontSize: 10 }}>
                            <User size={9} color="#8b5cf6" /> <span style={{ color: '#d1d5db' }}>{c.name}</span>
                            {c.rolle && <span style={{ color: '#6b7280', fontSize: 8 }}>({c.rolle})</span>}
                            <Act type="kontakt" id={c.id} name={c.name} item={c} />
                          </div>
                          <InlineEdit type="kontakt" id={c.id} />
                        </div>
                      ))}

                      {/* Liegenschaften */}
                      {kunde.liegenschaften?.map(lieg => {
                        const lt = isTgt('liegenschaft')
                        return (
                          <div key={`l${lieg.id}`}>
                            <div onClick={() => lt ? onTarget('liegenschaft', lieg.id) : tL(lieg.id)}
                              style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '3px 8px', cursor: 'pointer', borderLeft: lt ? '2px solid #3b82f6' : '2px solid transparent', background: lt ? 'rgba(59,130,246,0.04)' : 'transparent' }}>
                              {expL.has(lieg.id) ? <ChevronDown size={10} color="#9ca3af" /> : <ChevronRight size={10} color="#6b7280" />}
                              <MapPin size={10} color="#3b82f6" />
                              <span style={{ fontSize: 11, fontWeight: 500 }}>{lieg.belegenheit}</span>
                              {lieg.stadtteil && lieg.stadtteil !== 'Unbekannt' && <span style={{ color: '#6b7280', fontSize: 8 }}>{lieg.stadtteil}</span>}
                              <span style={{ color: '#6b7280', fontSize: 8 }}>{lieg._count_leist}</span>
                              {lt && <span style={{ color: '#3b82f6', fontSize: 8, fontWeight: 700 }}>← Hierher</span>}
                              <Act type="liegenschaft" id={lieg.id} name={lieg.belegenheit} item={lieg} />
                            </div>
                            <InlineEdit type="liegenschaft" id={lieg.id} />

                            {expL.has(lieg.id) && (
                              <div style={{ paddingLeft: 20 }}>
                                {lieg.leistungen?.map(le => (
                                  <div key={`le${le.id}`}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 6px', fontSize: 9 }}>
                                      <ClipboardList size={8} color="#f59e0b" />
                                      <span style={{ color: '#d1d5db' }}>{le.aufgabe}</span>
                                      {le.kategorie && <span style={{ padding: '0 2px', borderRadius: 2, background: 'rgba(139,92,246,0.1)', color: '#8b5cf6', fontSize: 7 }}>{le.kategorie}</span>}
                                      <Act type="leistung" id={le.id} name={le.aufgabe} item={le} />
                                    </div>
                                    <InlineEdit type="leistung" id={le.id} />
                                  </div>
                                ))}
                                {lieg.kontakte?.map(c => (
                                  <div key={`lc${c.id}`}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 6px', fontSize: 9 }}>
                                      <User size={8} color="#8b5cf6" /> <span style={{ color: '#d1d5db' }}>{c.name}</span>
                                      <Act type="kontakt" id={c.id} name={c.name} item={c} />
                                    </div>
                                    <InlineEdit type="kontakt" id={c.id} />
                                  </div>
                                ))}
                                <div style={{ display: 'flex', gap: 6, padding: '2px 6px' }}>
                                  <span onClick={e => { e.stopPropagation(); doCreate('leistung', lieg.id) }} style={{ color: '#f59e0b', fontSize: 8, cursor: 'pointer' }}>+ Leistung</span>
                                  <span onClick={e => { e.stopPropagation(); doCreate('kontakt', lieg.kunden_id) }} style={{ color: '#8b5cf6', fontSize: 8, cursor: 'pointer' }}>+ Kontakt</span>
                                </div>
                              </div>
                            )}
                          </div>
                        )
                      })}
                      <div onClick={e => { e.stopPropagation(); doCreate('liegenschaft', kunde.id) }}
                        style={{ padding: '2px 8px', cursor: 'pointer', fontSize: 9, color: '#3b82f6' }}>+ Liegenschaft</div>

                      {/* Alle Leistungen des Kunden */}
                      {allLeist.length > 0 && <KundeLeistungen items={allLeist} Act={Act} InlineEdit={InlineEdit} kundeId={kunde.id} />}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>

        {/* Historie Sidebar */}
        {showHistory && (
          <div style={{ width: 280, borderLeft: '1px solid #1e293b', padding: '8px', overflowY: 'auto', maxHeight: 'calc(100vh - 50px)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
              <span style={{ color: '#e5e7eb', fontWeight: 700, fontSize: 13 }}><History size={13} /> Historie</span>
              <button onClick={() => setShowHistory(false)} style={{ ...ib, color: '#6b7280' }}><X size={12} /></button>
            </div>
            {history.length === 0 ? <div style={{ color: '#6b7280', fontSize: 11 }}>Keine Einträge</div> : (
              history.map((h, i) => (
                <div key={i} style={{ padding: '6px 8px', marginBottom: 4, borderRadius: 4, background: '#1f2937', border: '1px solid #374151', fontSize: 10 }}>
                  <div style={{ color: '#9ca3af', fontSize: 8 }}>{h.timestamp?.replace('T', ' ')?.substring(0, 19)}</div>
                  <div style={{ color: '#e5e7eb', marginTop: 2 }}>{h.action}: {h.details?.substring(0, 50)}</div>
                  <div style={{ color: '#6b7280' }}>{h.user}</div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
      <style>{`@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.5; } }`}</style>
    </div>
  )
}

// Alle Leistungen eines Kunden
function KundeLeistungen({ items, Act, InlineEdit, kundeId }) {
  const [open, setOpen] = useState(false)
  const [expandedAufg, setExpandedAufg] = useState(new Set())
  const [masterEdit, setMasterEdit] = useState(null)
  const [masterSaving, setMasterSaving] = useState(false)
  const [masterMsg, setMasterMsg] = useState(null)

  const byKat = {}
  for (const le of items) {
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
    if (!masterEdit || !kundeId) return
    setMasterSaving(true); setMasterMsg(null)
    try {
      const r = await put('/sort/bulk-edit', { kategorie: masterEdit.kat, aufgabe: masterEdit.aufgabe, kunden_id: kundeId, fields: masterEdit.fields })
      setMasterMsg({ t: 's', m: `${r.count} Einträge geändert` })
      setMasterEdit(null)
      setTimeout(() => window.location.reload(), 500)
    } catch (e) { setMasterMsg({ t: 'e', m: e.message }) }
    finally { setMasterSaving(false) }
  }

  return (
    <div style={{ borderTop: '1px solid #374151', marginTop: 2 }}>
      <div onClick={() => setOpen(!open)} style={{ display: 'flex', alignItems: 'center', gap: 4, padding: '4px 8px', cursor: 'pointer', background: open ? 'rgba(245,158,11,0.04)' : 'transparent' }}>
        {open ? <ChevronDown size={10} color="#f59e0b" /> : <ChevronRight size={10} color="#6b7280" />}
        <ClipboardList size={10} color="#f59e0b" />
        <span style={{ color: '#f59e0b', fontSize: 10, fontWeight: 700 }}>Leistungsübersicht</span>
        <span style={{ color: '#6b7280', fontSize: 8 }}>{uniqueCount} Typen, {Object.keys(byKat).length} Kat., {items.length} gesamt</span>
      </div>
      {open && (
        <div style={{ paddingLeft: 16 }}>
          {Object.entries(byKat).sort((a, b) => a[0].localeCompare(b[0])).map(([kat, data]) => (
            <div key={kat}>
              <div style={{ padding: '2px 6px', fontSize: 9, fontWeight: 700, color: '#8b5cf6', background: 'rgba(139,92,246,0.05)', borderRadius: 2, marginBottom: 1 }}>
                {kat} ({data.total}x)
              </div>
              {Object.values(data.aufgaben).sort((a, b) => b.count - a.count).map(aufg => {
                const aufgKey = `${kat}_${aufg.name}`
                const isExp = expandedAufg.has(aufgKey)
                return (
                  <div key={aufg.name}>
                    <div onClick={() => toggleAufg(aufgKey)} style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 8px', fontSize: 9, cursor: 'pointer' }}>
                      {aufg.count > 1 ? (isExp ? <ChevronDown size={8} color="#6b7280" /> : <ChevronRight size={8} color="#6b7280" />) : <span style={{ width: 8 }} />}
                      <ClipboardList size={8} color="#f59e0b" />
                      <span style={{ color: '#d1d5db', flex: 1 }}>{aufg.name}</span>
                      {aufg.frequenz && <span style={{ color: '#6b7280', fontSize: 7 }}>{aufg.frequenz}</span>}
                      <span style={{ color: '#3b82f6', fontSize: 7, padding: '0 3px', background: 'rgba(59,130,246,0.08)', borderRadius: 2 }}>
                        {aufg.count}x in {new Set(aufg.items.map(i => i._lieg)).size} Lieg.
                      </span>
                      <button onClick={e => startMasterEdit(e, kat, aufg)} title="Alle gleichzeitig bearbeiten"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 2, padding: '1px 4px', borderRadius: 3, border: '1px solid #f59e0b', background: 'rgba(245,158,11,0.1)', color: '#f59e0b', cursor: 'pointer', fontSize: 7, fontWeight: 700 }}>
                        <Edit3 size={7} /> Master
                      </button>
                    </div>

                    {/* Master-Edit Formular */}
                    {masterEdit && masterEdit.kat === kat && masterEdit.aufgabe === aufg.name && (
                      <div style={{ padding: 6, margin: '2px 8px 4px', background: '#1f2937', border: '2px solid #f59e0b', borderRadius: 6 }} onClick={e => e.stopPropagation()}>
                        <div style={{ color: '#f59e0b', fontSize: 9, fontWeight: 700, marginBottom: 4 }}>Master — ändert alle {aufg.count} Einträge</div>
                        {masterMsg && <div style={{ padding: '2px 4px', borderRadius: 3, marginBottom: 3, fontSize: 8, background: masterMsg.t === 's' ? '#064e3b' : '#7f1d1d', color: masterMsg.t === 's' ? '#6ee7b7' : '#fca5a5' }}>{masterMsg.m}</div>}
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 3 }}>
                          {Object.entries(masterEdit.fields).map(([key, val]) => (
                            <div key={key}>
                              <div style={{ color: '#6b7280', fontSize: 7 }}>{key}</div>
                              <input value={val ?? ''} onChange={e => setMasterEdit(p => ({ ...p, fields: { ...p.fields, [key]: e.target.value } }))}
                                style={{ width: '100%', padding: '2px 4px', borderRadius: 3, fontSize: 9, border: '1px solid #374151', background: '#111827', color: '#e5e7eb', boxSizing: 'border-box' }} />
                            </div>
                          ))}
                        </div>
                        <div style={{ display: 'flex', gap: 3, marginTop: 4 }}>
                          <button onClick={saveMasterEdit} disabled={masterSaving}
                            style={{ ...ab, background: '#f59e0b', color: '#000', border: 'none', fontWeight: 700, fontSize: 9 }}>
                            <Save size={8} /> {masterSaving ? '...' : `Alle ${aufg.count} ändern`}
                          </button>
                          <button onClick={() => { setMasterEdit(null); setMasterMsg(null) }} style={{ ...ab, fontSize: 9 }}>Abbrechen</button>
                        </div>
                      </div>
                    )}

                    {/* Einzelne Instanzen */}
                    {isExp && (
                      <div style={{ paddingLeft: 20 }}>
                        {aufg.items.map(le => (
                          <div key={`ule${le.id}`}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 3, padding: '1px 6px', fontSize: 8 }}>
                              <span style={{ color: '#6b7280' }}>↳</span>
                              <span style={{ color: '#d1d5db' }}>{le.aufgabe}</span>
                              <span style={{ color: '#3b82f6', fontSize: 7, padding: '0 2px', background: 'rgba(59,130,246,0.08)', borderRadius: 2 }}>{le._lieg?.substring(0, 20)}</span>
                              <Act type="leistung" id={le.id} name={le.aufgabe} item={le} />
                            </div>
                            <InlineEdit type="leistung" id={le.id} />
                          </div>
                        ))}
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

const ab = { display: 'inline-flex', alignItems: 'center', gap: 3, padding: '3px 8px', borderRadius: 4, border: '1px solid #374151', background: '#1f2937', color: '#9ca3af', cursor: 'pointer', fontSize: 10 }
const ib = { display: 'inline-flex', alignItems: 'center', padding: 3, borderRadius: 3, border: 'none', background: 'transparent', cursor: 'pointer' }
