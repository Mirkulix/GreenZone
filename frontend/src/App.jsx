import { useState, useEffect } from 'react'
import Header from './components/Header'
import TasksPage from './components/TasksPage'
import HistoryPage from './components/HistoryPage'
import MapPage from './components/MapPage'
import './index.css'
import { API_BASE, apiHeaders, apiFetch } from './config'

function App() {
  const [authState, setAuthState] = useState('checking') // 'checking' | 'authenticated' | 'denied'
  const [activeTab, setActiveTab] = useState('tasks')
  const [installPrompt, setInstallPrompt] = useState(null)
  const [showInstallBanner, setShowInstallBanner] = useState(false)

  // PWA Install-Prompt abfangen (Android Chrome)
  useEffect(() => {
    const handler = (e) => {
      e.preventDefault()
      setInstallPrompt(e)
      // Nur zeigen wenn noch nicht installiert und nicht schon dismissed
      if (!window.matchMedia('(display-mode: standalone)').matches && !sessionStorage.getItem('pwa_dismissed')) {
        setShowInstallBanner(true)
      }
    }
    window.addEventListener('beforeinstallprompt', handler)
    return () => window.removeEventListener('beforeinstallprompt', handler)
  }, [])

  // iOS-Hinweis: wenn Safari und nicht standalone
  useEffect(() => {
    const isIos = /iphone|ipad|ipod/.test(navigator.userAgent.toLowerCase())
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone
    if (isIos && !isStandalone && !sessionStorage.getItem('pwa_dismissed')) {
      setShowInstallBanner(true)
    }
  }, [])

  const [customers, setCustomers] = useState([])
  const [properties, setProperties] = useState([])
  const [tasks, setTasks] = useState([])

  const [customer, setCustomer] = useState('')
  const [property, setProperty] = useState('')
  const [checkedTasks, setCheckedTasks] = useState(new Set())
  const [generalNote, setGeneralNote] = useState('')
  const [photos, setPhotos] = useState([])
  const [showSuccess, setShowSuccess] = useState(false)
  const [loading, setLoading] = useState(false)
  const [workerName, setWorkerName] = useState('')

  // Token-Validierung beim Start — wartet auf API-Key, zeigt sofort gecachten Namen
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const urlToken = params.get('token')
    const savedToken = localStorage.getItem('mobile_token')
    const tokenToValidate = urlToken || savedToken

    if (!tokenToValidate) {
      setAuthState('denied')
      return
    }

    // Gecachten Namen sofort anzeigen (kein Warten auf Netzwerk)
    const cachedName = localStorage.getItem('worker_name')
    if (cachedName) {
      setWorkerName(cachedName)
    }

    // Warten bis API-Key geladen ist, dann Token validieren
    const validate = () => {
      apiFetch(`${API_BASE}/auth/validate-token?token=${encodeURIComponent(tokenToValidate)}`)
        .then(res => res.json())
        .then(data => {
          if (data.valid) {
            setWorkerName(data.mitarbeiter_name)
            localStorage.setItem('worker_name', data.mitarbeiter_name)
            localStorage.setItem('mobile_token', tokenToValidate)
            setAuthState('authenticated')
            if (urlToken) {
              window.history.replaceState({}, '', window.location.pathname)
            }
          } else {
            localStorage.removeItem('mobile_token')
            localStorage.removeItem('worker_name')
            setAuthState('denied')
          }
        })
        .catch(() => {
          setAuthState('denied')
        })
    }

    // Kurz warten bis API-Key da ist (loadApiKey läuft parallel in main.jsx)
    import('./config').then(({ getApiKey }) => {
      if (getApiKey()) {
        validate()
      } else {
        // API-Key noch nicht da, kurz warten und nochmal
        setTimeout(validate, 300)
      }
    })
  }, [])

  useEffect(() => {
    if (authState !== 'authenticated') return
    apiFetch(`${API_BASE}/customers`)
      .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
      .then(data => setCustomers(data))
      .catch(err => console.error('Error fetching customers:', err))
  }, [authState])

  useEffect(() => {
    if (customer) {
      setProperties([])
      apiFetch(`${API_BASE}/properties/${customer}`)
        .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
        .then(data => setProperties(data))
        .catch(err => console.error('Error fetching properties:', err))
    }
  }, [customer])

  useEffect(() => {
    if (property) {
      setTasks([])
      setLoading(true)
      apiFetch(`${API_BASE}/tasks/${property}`)
        .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
        .then(data => { setTasks(data); setLoading(false) })
        .catch(() => setLoading(false))
    }
  }, [property])

  const handleCustomerChange = (val) => {
    setCustomer(val)
    setProperty('')
    setCheckedTasks(new Set())
    setTasks([])
    setPhotos([])
  }

  const handlePropertyChange = (val) => {
    setProperty(val)
    setCheckedTasks(new Set())
    setPhotos([])
  }

  const toggleTask = (taskId) => {
    const next = new Set(checkedTasks)
    next.has(taskId) ? next.delete(taskId) : next.add(taskId)
    setCheckedTasks(next)
  }

  const submitWork = async () => {
    if (checkedTasks.size === 0 && !generalNote.trim()) {
      alert('Bitte mindestens eine Aufgabe oder eine Notiz eingeben.')
      return
    }
    if (!workerName.trim()) {
      alert('Bitte gib deinen Namen ein.')
      return
    }

    try {
      const res = await apiFetch(`${API_BASE}/log_work`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          liegenschaft_id: parseInt(property),
          task_ids: Array.from(checkedTasks),
          mitarbeiter: workerName.trim(),
          general_note: generalNote
        })
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err.detail || `Server-Fehler (${res.status})`)
      }

      setShowSuccess(true)
      setTimeout(() => {
        setShowSuccess(false)
        setCheckedTasks(new Set())
        setGeneralNote('')
        setPhotos([])
        if (property) {
          fetch(`${API_BASE}/tasks/${property}`)
            .then(r => { if (!r.ok) throw new Error(r.statusText); return r.json() })
            .then(data => setTasks(data))
        }
      }, 2000)
    } catch (e) {
      alert(e.message || 'Fehler beim Speichern der Daten.')
    }
  }

  const handleLogout = () => {
    localStorage.removeItem('mobile_token')
    localStorage.removeItem('worker_name')
    setAuthState('denied')
  }

  const selectedPropName = properties.find(p => p.id.toString() === property)?.name || ''

  // Ladebildschirm
  if (authState === 'checking') {
    return (
      <div style={{
        minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: '#0a0a0a', color: '#6b7280', fontFamily: 'system-ui',
      }}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '2rem', marginBottom: 8 }}>GreenZone</div>
          <div>Wird geladen...</div>
        </div>
      </div>
    )
  }

  // Zugriff verweigert
  if (authState === 'denied') {
    return (
      <div style={{
        minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: '#0a0a0a', color: '#e5e7eb', fontFamily: 'system-ui',
      }}>
        <div style={{ textAlign: 'center', padding: '2rem' }}>
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>
            <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#ef4444" strokeWidth="1.5" style={{ margin: '0 auto' }}>
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
              <path d="M7 11V7a5 5 0 0110 0v4"/>
            </svg>
          </div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: '0.5rem' }}>Zugriff verweigert</h1>
          <p style={{ color: '#9ca3af', maxWidth: 300, margin: '0 auto', lineHeight: 1.5 }}>
            Bitte scannen Sie einen gültigen QR-Code, um die App zu verwenden.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="app-shell">
      <Header
        workerName={workerName}
        setWorkerName={null}
        checkedCount={checkedTasks.size}
        totalTasks={tasks.length}
        hasProperty={!!property}
        hasCustomer={!!customer}
        onLogout={handleLogout}
      />

      {/* PWA Install Banner */}
      {showInstallBanner && authState === 'authenticated' && (
        <div style={{
          background: 'linear-gradient(135deg, #065f46, #0a3d2e)',
          padding: '12px 16px',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10,
          borderBottom: '1px solid rgba(16,185,129,0.3)',
        }}>
          <div style={{ fontSize: '0.85rem', color: '#d1fae5', flex: 1 }}>
            {installPrompt
              ? 'App installieren für schnelleren Zugriff!'
              : 'Zum Homescreen: Teilen → "Zum Home-Bildschirm"'
            }
          </div>
          {installPrompt && (
            <button
              onClick={async () => {
                installPrompt.prompt()
                await installPrompt.userChoice
                setShowInstallBanner(false)
                setInstallPrompt(null)
              }}
              style={{
                background: '#10b981', color: '#fff', border: 'none', borderRadius: 6,
                padding: '6px 14px', fontWeight: 600, fontSize: '0.8rem', cursor: 'pointer', whiteSpace: 'nowrap',
              }}
            >Installieren</button>
          )}
          <button
            onClick={() => { setShowInstallBanner(false); sessionStorage.setItem('pwa_dismissed', '1') }}
            style={{ background: 'none', border: 'none', color: '#6ee7b7', fontSize: '1.2rem', cursor: 'pointer', padding: '0 4px' }}
          >&times;</button>
        </div>
      )}

      {/* Page Content */}
      <main className="main-scroll">
        {activeTab === 'tasks' && (
          <TasksPage
            customers={customers}
            properties={properties}
            tasks={tasks}
            customer={customer}
            property={property}
            loading={loading}
            checkedTasks={checkedTasks}
            generalNote={generalNote}
            workerName={workerName}
            onCustomerChange={handleCustomerChange}
            onPropertyChange={handlePropertyChange}
            onToggleTask={toggleTask}
            onNoteChange={setGeneralNote}
            onSubmit={submitWork}
            photos={photos}
            setPhotos={setPhotos}
          />
        )}
        {activeTab === 'history' && (
          <HistoryPage property={property} propertyName={selectedPropName} />
        )}
        {activeTab === 'map' && (
          <MapPage property={property} properties={properties} />
        )}
      </main>

      {/* Success Overlay */}
      <div className={`success-overlay ${showSuccess ? 'success-overlay--visible' : ''}`}>
        <div className={`success-icon ${showSuccess ? 'success-icon--visible' : ''}`}>
          <svg className="w-14 h-14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
            <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
          </svg>
        </div>
        <h2 className={`text-3xl font-bold font-[Outfit] text-white tracking-tight mb-2 transition-all duration-500 delay-100 ${showSuccess ? 'translate-y-0 opacity-100' : 'translate-y-4 opacity-0'}`}>
          Erfasst!
        </h2>
        <p className={`text-emerald-400/80 text-base text-center px-8 font-medium transition-all duration-500 delay-200 ${showSuccess ? 'translate-y-0 opacity-100' : 'translate-y-4 opacity-0'}`}>
          Daten wurden synchronisiert.
        </p>
      </div>

      {/* Bottom Navigation */}
      <nav className="bottom-nav">
        <NavItem
          active={activeTab === 'tasks'}
          onClick={() => setActiveTab('tasks')}
          label="Aufgaben"
          icon={<svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 7h3m-3 4h3m-6-4h.01M9 16h.01" /></svg>}
          badge={checkedTasks.size > 0 ? checkedTasks.size : null}
        />
        <NavItem
          active={activeTab === 'map'}
          onClick={() => setActiveTab('map')}
          label="Karte"
          icon={<svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M9 20l-5.447-2.724A1 1 0 013 16.382V5.618a1 1 0 011.447-.894L9 7m0 13l6-3m-6 3V7m6 10l4.553 2.276A1 1 0 0021 18.382V7.618a1 1 0 00-.553-.894L15 4m0 13V4m0 0L9 7" /></svg>}
        />
        <NavItem
          active={activeTab === 'history'}
          onClick={() => setActiveTab('history')}
          label="Verlauf"
          icon={<svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>}
        />
      </nav>
    </div>
  )
}

function NavItem({ active, onClick, label, icon, badge }) {
  return (
    <button className={`nav-item ${active ? 'nav-item--active' : ''}`} onClick={onClick}>
      <div className="relative">
        {icon}
        {badge && <span className="nav-badge">{badge}</span>}
      </div>
      <span className="nav-label">{label}</span>
    </button>
  )
}

export default App
