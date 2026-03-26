import { useState, useEffect, useCallback } from 'react'
import { api } from '../api'

const SUB_TABS = ['SMTP', 'Vorlagen', 'Mitarbeiter', 'Historie', 'Test-Mail']
const ARBEITEN_OPTIONS = ['Gehoelzschnitt', 'Heckenschnitt', 'Rasenmähen', 'Laub', 'Krauten']

const EMPTY_VORLAGE = { name: '', betreff: '', text_body: '', kategorie: '', ist_standard: false }
const EMPTY_MITARBEITER = { name: '', email: '', telefon: '', signatur: '', ist_aktiv: true }

export default function TabMail() {
  const [sub, setSub] = useState('SMTP')

  return (
    <div>
      <div className="pill-group">
        {SUB_TABS.map(t => (
          <button key={t} className={`pill${sub === t ? ' active' : ''}`} onClick={() => setSub(t)}>
            {t}
          </button>
        ))}
      </div>

      {sub === 'SMTP' && <SubSmtp />}
      {sub === 'Vorlagen' && <SubVorlagen />}
      {sub === 'Mitarbeiter' && <SubMitarbeiter />}
      {sub === 'Historie' && <SubHistorie />}
      {sub === 'Test-Mail' && <SubTestMail />}
    </div>
  )
}

/* ── SMTP ────────────────────────────────────────────── */
function SubSmtp() {
  const [providers, setProviders] = useState({})
  const [cfg, setCfg] = useState({
    host: '', port: 587, user: '', pass: '', from: '', tls: true,
    absender_name: '', signatur: '', firmenname: '', firmen_telefon: '', firmen_website: ''
  })
  const [alert, setAlert] = useState(null)

  useEffect(() => {
    api.getProviders().then(setProviders).catch(() => {})
    api.getMailConfig().then(c => setCfg(prev => ({ ...prev, ...c }))).catch(() => {})
  }, [])

  const field = (key, val) => setCfg(prev => ({ ...prev, [key]: val }))

  const selectProvider = async (key) => {
    try {
      const p = providers[key]
      if (p) {
        field('host', p.host)
        field('port', p.port)
        field('tls', p.tls !== undefined ? p.tls : true)
        setCfg(prev => ({ ...prev, host: p.host, port: p.port, tls: p.tls !== undefined ? p.tls : true }))
      }
      await api.selectProvider(key)
      setAlert({ type: 'success', msg: `Provider "${p?.name || key}" ausgewählt` })
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const save = async () => {
    try {
      await api.saveMailConfig(cfg)
      setAlert({ type: 'success', msg: 'Konfiguration gespeichert!' })
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const test = async () => {
    try {
      const r = await api.testMail()
      setAlert({ type: 'success', msg: r.message || 'Test-Mail gesendet!' })
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  return (
    <div>
      <h3>Provider</h3>
      <div className="provider-grid">
        {Object.entries(providers).map(([key, p]) => (
          <button key={key} className="provider-btn" onClick={() => selectProvider(key)}>
            {p.name || key}
          </button>
        ))}
      </div>

      {alert && (
        <div className={`alert ${alert.type === 'success' ? 'alert-success' : 'alert-error'}`}>
          {alert.msg}
        </div>
      )}

      <h3>SMTP-Konfiguration</h3>
      <div className="form-row">
        <div className="form-group">
          <label className="form-label">Host</label>
          <input className="form-input" value={cfg.host} onChange={e => field('host', e.target.value)} />
        </div>
        <div className="form-group">
          <label className="form-label">Port</label>
          <input className="form-input" type="number" value={cfg.port} onChange={e => field('port', Number(e.target.value))} />
        </div>
      </div>

      <div className="form-row">
        <div className="form-group">
          <label className="form-label">Benutzer</label>
          <input className="form-input" value={cfg.user} onChange={e => field('user', e.target.value)} />
        </div>
        <div className="form-group">
          <label className="form-label">Passwort</label>
          <input className="form-input" type="password" value={cfg.pass} onChange={e => field('pass', e.target.value)} />
        </div>
      </div>

      <div className="form-row">
        <div className="form-group">
          <label className="form-label">Absender E-Mail (From)</label>
          <input className="form-input" value={cfg.from} onChange={e => field('from', e.target.value)} />
        </div>
        <div className="form-group">
          <label className="form-label">Absender Name</label>
          <input className="form-input" value={cfg.absender_name} onChange={e => field('absender_name', e.target.value)} />
        </div>
      </div>

      <div className="form-group">
        <label className="form-checkbox">
          <input type="checkbox" checked={cfg.tls} onChange={e => field('tls', e.target.checked)} />
          TLS aktivieren
        </label>
      </div>

      <div className="form-group">
        <label className="form-label">Signatur</label>
        <textarea className="form-textarea" rows={4} value={cfg.signatur} onChange={e => field('signatur', e.target.value)} />
      </div>

      <h3>Firmendaten</h3>
      <div className="form-row">
        <div className="form-group">
          <label className="form-label">Firmenname</label>
          <input className="form-input" value={cfg.firmenname} onChange={e => field('firmenname', e.target.value)} />
        </div>
        <div className="form-group">
          <label className="form-label">Telefon</label>
          <input className="form-input" value={cfg.firmen_telefon} onChange={e => field('firmen_telefon', e.target.value)} />
        </div>
        <div className="form-group">
          <label className="form-label">Website</label>
          <input className="form-input" value={cfg.firmen_website} onChange={e => field('firmen_website', e.target.value)} />
        </div>
      </div>

      <div className="form-row">
        <button className="btn btn-primary" onClick={save}>Speichern</button>
        <button className="btn btn-secondary" onClick={test}>Test-Mail senden</button>
      </div>
    </div>
  )
}

/* ── Vorlagen ────────────────────────────────────────── */
function SubVorlagen() {
  const [vorlagen, setVorlagen] = useState([])
  const [expanded, setExpanded] = useState(null)
  const [editing, setEditing] = useState(null)
  const [editData, setEditData] = useState({})
  const [newForm, setNewForm] = useState({ ...EMPTY_VORLAGE })
  const [showNew, setShowNew] = useState(false)
  const [alert, setAlert] = useState(null)

  const load = useCallback(() => {
    api.getVorlagen().then(setVorlagen).catch(e => setAlert({ type: 'error', msg: e.message }))
  }, [])

  useEffect(() => { load() }, [load])

  const toggle = (id) => setExpanded(prev => prev === id ? null : id)

  const startEdit = (v) => {
    setEditing(v.id)
    setEditData({ ...v })
  }

  const saveEdit = async () => {
    try {
      await api.updateVorlage(editing, editData)
      setEditing(null)
      setAlert({ type: 'success', msg: 'Vorlage gespeichert!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const remove = async (id) => {
    if (!window.confirm('Vorlage wirklich löschen?')) return
    try {
      await api.deleteVorlage(id)
      setAlert({ type: 'success', msg: 'Vorlage gelöscht!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const createNew = async () => {
    try {
      await api.createVorlage(newForm)
      setNewForm({ ...EMPTY_VORLAGE })
      setShowNew(false)
      setAlert({ type: 'success', msg: 'Vorlage erstellt!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const ef = (key, val) => setEditData(prev => ({ ...prev, [key]: val }))
  const nf = (key, val) => setNewForm(prev => ({ ...prev, [key]: val }))

  return (
    <div>
      {alert && <div className={`alert ${alert.type === 'success' ? 'alert-success' : 'alert-error'}`}>{alert.msg}</div>}

      <button className="btn btn-primary" onClick={() => setShowNew(!showNew)} style={{ marginBottom: 16 }}>
        {showNew ? 'Abbrechen' : '+ Neue Vorlage'}
      </button>

      {showNew && (
        <div className="card" style={{ marginBottom: 16 }}>
          <h4>Neue Vorlage erstellen</h4>
          <div className="form-group">
            <label className="form-label">Name</label>
            <input className="form-input" value={newForm.name} onChange={e => nf('name', e.target.value)} />
          </div>
          <div className="form-group">
            <label className="form-label">Betreff</label>
            <input className="form-input" value={newForm.betreff} onChange={e => nf('betreff', e.target.value)} />
          </div>
          <div className="form-group">
            <label className="form-label">Text</label>
            <textarea className="form-textarea" rows={5} value={newForm.text_body} onChange={e => nf('text_body', e.target.value)} />
          </div>
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Kategorie</label>
              <input className="form-input" value={newForm.kategorie} onChange={e => nf('kategorie', e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-checkbox">
                <input type="checkbox" checked={newForm.ist_standard} onChange={e => nf('ist_standard', e.target.checked)} />
                Standard-Vorlage
              </label>
            </div>
          </div>
          <button className="btn btn-primary" onClick={createNew}>Erstellen</button>
        </div>
      )}

      {vorlagen.map(v => (
        <div key={v.id} className={`card expandable${expanded === v.id ? ' open' : ''}`}>
          <div className="expandable-header" onClick={() => toggle(v.id)}>
            <span><strong>{v.name}</strong> {v.ist_standard && <span className="badge badge-success">Standard</span>}</span>
            <span>{v.kategorie || '–'}</span>
          </div>
          {expanded === v.id && (
            <div className="expandable-body">
              {editing === v.id ? (
                <>
                  <div className="form-group">
                    <label className="form-label">Name</label>
                    <input className="form-input" value={editData.name} onChange={e => ef('name', e.target.value)} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Betreff</label>
                    <input className="form-input" value={editData.betreff} onChange={e => ef('betreff', e.target.value)} />
                  </div>
                  <div className="form-group">
                    <label className="form-label">Text</label>
                    <textarea className="form-textarea" rows={5} value={editData.text_body} onChange={e => ef('text_body', e.target.value)} />
                  </div>
                  <div className="form-row">
                    <div className="form-group">
                      <label className="form-label">Kategorie</label>
                      <input className="form-input" value={editData.kategorie} onChange={e => ef('kategorie', e.target.value)} />
                    </div>
                    <div className="form-group">
                      <label className="form-checkbox">
                        <input type="checkbox" checked={editData.ist_standard} onChange={e => ef('ist_standard', e.target.checked)} />
                        Standard-Vorlage
                      </label>
                    </div>
                  </div>
                  <div className="form-row">
                    <button className="btn btn-primary" onClick={saveEdit}>Speichern</button>
                    <button className="btn btn-secondary" onClick={() => setEditing(null)}>Abbrechen</button>
                  </div>
                </>
              ) : (
                <>
                  <p><strong>Betreff:</strong> {v.betreff}</p>
                  <pre style={{ whiteSpace: 'pre-wrap' }}>{v.text_body}</pre>
                  <div className="form-row">
                    <button className="btn btn-secondary" onClick={() => startEdit(v)}>Bearbeiten</button>
                    <button className="btn btn-danger" onClick={() => remove(v.id)}>Löschen</button>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

/* ── Mitarbeiter ─────────────────────────────────────── */
function SubMitarbeiter() {
  const [list, setList] = useState([])
  const [expanded, setExpanded] = useState(null)
  const [editing, setEditing] = useState(null)
  const [editData, setEditData] = useState({})
  const [newForm, setNewForm] = useState({ ...EMPTY_MITARBEITER })
  const [showNew, setShowNew] = useState(false)
  const [alert, setAlert] = useState(null)

  const load = useCallback(() => {
    api.getMitarbeiter().then(setList).catch(e => setAlert({ type: 'error', msg: e.message }))
  }, [])

  useEffect(() => { load() }, [load])

  const toggle = (id) => setExpanded(prev => prev === id ? null : id)

  const startEdit = (m) => {
    setEditing(m.id)
    setEditData({ ...m })
  }

  const saveEdit = async () => {
    try {
      await api.updateMitarbeiter(editing, editData)
      setEditing(null)
      setAlert({ type: 'success', msg: 'Mitarbeiter gespeichert!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const remove = async (id) => {
    if (!window.confirm('Mitarbeiter wirklich löschen?')) return
    try {
      await api.deleteMitarbeiter(id)
      setAlert({ type: 'success', msg: 'Mitarbeiter gelöscht!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const createNew = async () => {
    try {
      await api.createMitarbeiter(newForm)
      setNewForm({ ...EMPTY_MITARBEITER })
      setShowNew(false)
      setAlert({ type: 'success', msg: 'Mitarbeiter erstellt!' })
      load()
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    }
  }

  const ef = (key, val) => setEditData(prev => ({ ...prev, [key]: val }))
  const nf = (key, val) => setNewForm(prev => ({ ...prev, [key]: val }))

  return (
    <div>
      {alert && <div className={`alert ${alert.type === 'success' ? 'alert-success' : 'alert-error'}`}>{alert.msg}</div>}

      <button className="btn btn-primary" onClick={() => setShowNew(!showNew)} style={{ marginBottom: 16 }}>
        {showNew ? 'Abbrechen' : '+ Neuer Mitarbeiter'}
      </button>

      {showNew && (
        <div className="card" style={{ marginBottom: 16 }}>
          <h4>Neuen Mitarbeiter anlegen</h4>
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Name</label>
              <input className="form-input" value={newForm.name} onChange={e => nf('name', e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label">E-Mail</label>
              <input className="form-input" type="email" value={newForm.email} onChange={e => nf('email', e.target.value)} />
            </div>
          </div>
          <div className="form-row">
            <div className="form-group">
              <label className="form-label">Telefon</label>
              <input className="form-input" value={newForm.telefon} onChange={e => nf('telefon', e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-checkbox">
                <input type="checkbox" checked={newForm.ist_aktiv} onChange={e => nf('ist_aktiv', e.target.checked)} />
                Aktiv
              </label>
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Signatur</label>
            <textarea className="form-textarea" rows={3} value={newForm.signatur} onChange={e => nf('signatur', e.target.value)} />
          </div>
          <button className="btn btn-primary" onClick={createNew}>Erstellen</button>
        </div>
      )}

      {list.map(m => (
        <div key={m.id} className={`card expandable${expanded === m.id ? ' open' : ''}`}>
          <div className="expandable-header" onClick={() => toggle(m.id)}>
            <span>
              <strong>{m.name}</strong>{' '}
              <span className={`badge ${m.ist_aktiv ? 'badge-success' : 'badge-error'}`}>
                {m.ist_aktiv ? 'Aktiv' : 'Inaktiv'}
              </span>
            </span>
            <span>{m.email}</span>
          </div>
          {expanded === m.id && (
            <div className="expandable-body">
              {editing === m.id ? (
                <>
                  <div className="form-row">
                    <div className="form-group">
                      <label className="form-label">Name</label>
                      <input className="form-input" value={editData.name} onChange={e => ef('name', e.target.value)} />
                    </div>
                    <div className="form-group">
                      <label className="form-label">E-Mail</label>
                      <input className="form-input" type="email" value={editData.email} onChange={e => ef('email', e.target.value)} />
                    </div>
                  </div>
                  <div className="form-row">
                    <div className="form-group">
                      <label className="form-label">Telefon</label>
                      <input className="form-input" value={editData.telefon} onChange={e => ef('telefon', e.target.value)} />
                    </div>
                    <div className="form-group">
                      <label className="form-checkbox">
                        <input type="checkbox" checked={editData.ist_aktiv} onChange={e => ef('ist_aktiv', e.target.checked)} />
                        Aktiv
                      </label>
                    </div>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Signatur</label>
                    <textarea className="form-textarea" rows={3} value={editData.signatur} onChange={e => ef('signatur', e.target.value)} />
                  </div>
                  <div className="form-row">
                    <button className="btn btn-primary" onClick={saveEdit}>Speichern</button>
                    <button className="btn btn-secondary" onClick={() => setEditing(null)}>Abbrechen</button>
                  </div>
                </>
              ) : (
                <>
                  <p><strong>Telefon:</strong> {m.telefon || '–'}</p>
                  {m.signatur && <pre style={{ whiteSpace: 'pre-wrap' }}>{m.signatur}</pre>}
                  <div className="form-row">
                    <button className="btn btn-secondary" onClick={() => startEdit(m)}>Bearbeiten</button>
                    <button className="btn btn-danger" onClick={() => remove(m.id)}>Löschen</button>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

/* ── Historie ────────────────────────────────────────── */
function SubHistorie() {
  const [entries, setEntries] = useState([])
  const [filter, setFilter] = useState('alle')
  const [expanded, setExpanded] = useState(null)
  const [alert, setAlert] = useState(null)

  useEffect(() => {
    api.getHistorie()
      .then(data => setEntries(Array.isArray(data) ? data : data.historie || []))
      .catch(e => setAlert({ type: 'error', msg: e.message }))
  }, [])

  const counts = {
    total: entries.length,
    gesendet: entries.filter(e => e.status === 'gesendet').length,
    vorschau: entries.filter(e => e.status === 'vorschau').length,
    fehler: entries.filter(e => e.status === 'fehler').length,
  }

  const filtered = filter === 'alle' ? entries : entries.filter(e => e.status === filter)

  return (
    <div>
      {alert && <div className={`alert alert-error`}>{alert.msg}</div>}

      <div className="metrics-grid">
        <div className="metric-card"><div className="metric-value">{counts.total}</div><div className="metric-label">Total</div></div>
        <div className="metric-card"><div className="metric-value">{counts.gesendet}</div><div className="metric-label">Gesendet</div></div>
        <div className="metric-card"><div className="metric-value">{counts.vorschau}</div><div className="metric-label">Vorschau</div></div>
        <div className="metric-card"><div className="metric-value">{counts.fehler}</div><div className="metric-label">Fehler</div></div>
      </div>

      <div className="pill-group" style={{ marginBottom: 16 }}>
        {['alle', 'gesendet', 'vorschau', 'fehler'].map(s => (
          <button key={s} className={`pill${filter === s ? ' active' : ''}`} onClick={() => setFilter(s)}>
            {s.charAt(0).toUpperCase() + s.slice(1)}
          </button>
        ))}
      </div>

      {filtered.map((e, i) => (
        <div key={e.id || i} className={`card expandable${expanded === i ? ' open' : ''}`}>
          <div className="expandable-header" onClick={() => setExpanded(prev => prev === i ? null : i)}>
            <span>
              <strong>{e.empfaenger || e.empfaenger_email || '–'}</strong>{' '}
              <span className={`badge ${e.status === 'gesendet' ? 'badge-success' : e.status === 'fehler' ? 'badge-error' : ''}`}>
                {e.status}
              </span>
            </span>
            <span>{e.datum || e.erstellt_am || ''}</span>
          </div>
          {expanded === i && (
            <div className="expandable-body">
              <p><strong>Betreff:</strong> {e.betreff || '–'}</p>
              <p><strong>Empfänger:</strong> {e.empfaenger_email || e.empfaenger || '–'}</p>
              {e.vorlage && <p><strong>Vorlage:</strong> {e.vorlage}</p>}
              {e.fehler_nachricht && <p><strong>Fehler:</strong> {e.fehler_nachricht}</p>}
              {e.text_body && <pre style={{ whiteSpace: 'pre-wrap', maxHeight: 200, overflow: 'auto' }}>{e.text_body}</pre>}
            </div>
          )}
        </div>
      ))}

      {filtered.length === 0 && <p style={{ textAlign: 'center', opacity: 0.6 }}>Keine Einträge</p>}
    </div>
  )
}

/* ── Test-Mail ───────────────────────────────────────── */
function SubTestMail() {
  const [form, setForm] = useState({ empfaenger_email: '', empfaenger_name: '', arbeiten: [] })
  const [alert, setAlert] = useState(null)
  const [sending, setSending] = useState(false)

  const toggleArbeit = (a) => {
    setForm(prev => ({
      ...prev,
      arbeiten: prev.arbeiten.includes(a)
        ? prev.arbeiten.filter(x => x !== a)
        : [...prev.arbeiten, a]
    }))
  }

  const send = async () => {
    setSending(true)
    setAlert(null)
    try {
      const r = await api.sendTestMail(form)
      setAlert({ type: 'success', msg: r.message || 'Test-Mail gesendet!' })
    } catch (e) {
      setAlert({ type: 'error', msg: e.message })
    } finally {
      setSending(false)
    }
  }

  return (
    <div>
      {alert && <div className={`alert ${alert.type === 'success' ? 'alert-success' : 'alert-error'}`}>{alert.msg}</div>}

      <div className="form-row">
        <div className="form-group">
          <label className="form-label">Empfänger E-Mail</label>
          <input className="form-input" type="email" value={form.empfaenger_email}
            onChange={e => setForm(prev => ({ ...prev, empfaenger_email: e.target.value }))} />
        </div>
        <div className="form-group">
          <label className="form-label">Empfänger Name</label>
          <input className="form-input" value={form.empfaenger_name}
            onChange={e => setForm(prev => ({ ...prev, empfaenger_name: e.target.value }))} />
        </div>
      </div>

      <div className="form-group">
        <label className="form-label">Arbeiten</label>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          {ARBEITEN_OPTIONS.map(a => (
            <label key={a} className="form-checkbox">
              <input type="checkbox" checked={form.arbeiten.includes(a)} onChange={() => toggleArbeit(a)} />
              {a}
            </label>
          ))}
        </div>
      </div>

      <button className="btn btn-primary" onClick={send} disabled={sending}>
        {sending ? 'Wird gesendet...' : 'Test-Mail senden'}
      </button>
    </div>
  )
}
