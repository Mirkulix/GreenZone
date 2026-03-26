import { useState, useEffect } from 'react'
import Header from './components/Header'
import TasksPage from './components/TasksPage'
import HistoryPage from './components/HistoryPage'
import MapPage from './components/MapPage'
import './index.css'
import { API_BASE, apiHeaders, apiFetch } from './config'

function App() {
  const [activeTab, setActiveTab] = useState('tasks')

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
  const [workerName, setWorkerName] = useState(() => localStorage.getItem('worker_name') || '')

  // Worker-Name in localStorage speichern (nur zur Info, nicht Session-relevant)
  useEffect(() => {
    if (workerName) localStorage.setItem('worker_name', workerName)
  }, [workerName])

  useEffect(() => {
    apiFetch(`${API_BASE}/customers`)
      .then(res => { if (!res.ok) throw new Error(res.statusText); return res.json() })
      .then(data => setCustomers(data))
      .catch(err => console.error('Error fetching customers:', err))
  }, [])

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

  const selectedPropName = properties.find(p => p.id.toString() === property)?.name || ''

  return (
    <div className="app-shell">
      <Header
        workerName={workerName}
        setWorkerName={setWorkerName}
        checkedCount={checkedTasks.size}
        totalTasks={tasks.length}
        hasProperty={!!property}
        hasCustomer={!!customer}
        onLogout={null}
      />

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
