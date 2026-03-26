import { useState, useEffect } from 'react'
import {
  LayoutDashboard,
  BarChart3,
  ClipboardList,
  Database,
  Mail,
  HardDrive,
  Phone,
  MapPin,
  User,
} from 'lucide-react'
import { api } from './api.js'
import TabUebersicht from './tabs/TabUebersicht.jsx'
import TabStatistik from './tabs/TabStatistik.jsx'
import TabProtokolle from './tabs/TabProtokolle.jsx'
import TabDatenbank from './tabs/TabDatenbank.jsx'
import TabMail from './tabs/TabMail.jsx'
import TabBackup from './tabs/TabBackup.jsx'

const TABS = [
  { key: 'uebersicht', label: 'Übersicht', icon: LayoutDashboard },
  { key: 'statistik', label: 'Statistik', icon: BarChart3 },
  { key: 'protokolle', label: 'Arbeitsprotokolle', icon: ClipboardList },
  { key: 'datenbank', label: 'Datenbank', icon: Database },
  { key: 'mail', label: 'Mail-Verwaltung', icon: Mail },
  { key: 'backup', label: 'Backup', icon: HardDrive },
]

export default function App() {
  const [activeTab, setActiveTab] = useState('uebersicht')
  const [customers, setCustomers] = useState([])
  const [properties, setProperties] = useState([])
  const [contacts, setContacts] = useState([])
  const [selectedKunde, setSelectedKunde] = useState(null)
  const [selectedLiegenschaft, setSelectedLiegenschaft] = useState(null)

  useEffect(() => {
    api.getCustomers().then((data) => {
      setCustomers(data)
      if (data.length > 0) {
        setSelectedKunde(data[0].id)
      }
    }).catch(() => {})
  }, [])

  useEffect(() => {
    if (!selectedKunde) {
      setProperties([])
      setContacts([])
      setSelectedLiegenschaft(null)
      return
    }
    api.getProperties(selectedKunde).then((data) => {
      setProperties(data)
      if (data.length > 0) {
        setSelectedLiegenschaft(data[0].id)
      } else {
        setSelectedLiegenschaft(null)
      }
    }).catch(() => setProperties([]))

    api.getContacts(selectedKunde).then(setContacts).catch(() => setContacts([]))
  }, [selectedKunde])

  function handleKundeChange(e) {
    const id = e.target.value ? Number(e.target.value) : null
    setSelectedKunde(id)
  }

  function handleLiegenschaftChange(e) {
    const id = e.target.value ? Number(e.target.value) : null
    setSelectedLiegenschaft(id)
  }

  function renderTab() {
    const ctx = { selectedKunde, selectedLiegenschaft, customers, properties, contacts }
    switch (activeTab) {
      case 'uebersicht':
        return <TabUebersicht {...ctx} />
      case 'statistik':
        return <TabStatistik {...ctx} />
      case 'protokolle':
        return <TabProtokolle {...ctx} />
      case 'datenbank':
        return <TabDatenbank {...ctx} />
      case 'mail':
        return <TabMail {...ctx} />
      case 'backup':
        return <TabBackup {...ctx} />
      default:
        return null
    }
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <h2>Hohenberg</h2>
          <p>Pflegemanager</p>
        </div>

        <div className="sidebar-divider" />

        <div className="sidebar-section">
          <div className="sidebar-label">Kunde</div>
          <select
            className="sidebar-select"
            value={selectedKunde ?? ''}
            onChange={handleKundeChange}
          >
            <option value="">— Kunde wählen —</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>

        <div className="sidebar-section">
          <div className="sidebar-label">Liegenschaft</div>
          <select
            className="sidebar-select"
            value={selectedLiegenschaft ?? ''}
            onChange={handleLiegenschaftChange}
          >
            <option value="">— Liegenschaft wählen —</option>
            {properties.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </div>

        <div className="sidebar-divider" />

        <div className="sidebar-section">
          <div className="sidebar-label">Kontakte</div>
          {contacts.length === 0 && (
            <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>Keine Kontakte</p>
          )}
          {contacts.map((c, i) => (
            <div className="contact-card" key={i}>
              <div className="name">
                <User size={12} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                {c.name}
              </div>
              {c.telefon && (
                <div className="detail">
                  <Phone size={10} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                  {c.telefon}
                </div>
              )}
              {c.email && (
                <div className="detail">
                  <Mail size={10} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                  {c.email}
                </div>
              )}
              {c.adresse && (
                <div className="detail">
                  <MapPin size={10} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                  {c.adresse}
                </div>
              )}
              {c.rolle && <span className="role">{c.rolle}</span>}
            </div>
          ))}
        </div>
      </aside>

      <main className="main-content">
        <nav className="tab-bar">
          {TABS.map((tab) => {
            const Icon = tab.icon
            return (
              <button
                key={tab.key}
                className={`tab-btn${activeTab === tab.key ? ' active' : ''}`}
                onClick={() => setActiveTab(tab.key)}
              >
                <Icon size={15} style={{ marginRight: 6, verticalAlign: 'middle' }} />
                {tab.label}
              </button>
            )
          })}
        </nav>

        <div className="tab-content">
          {renderTab()}
        </div>
      </main>
    </div>
  )
}
