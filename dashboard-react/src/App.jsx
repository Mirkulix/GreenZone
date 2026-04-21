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
  QrCode,
  LogOut,
  Activity,
  TrendingUp,
  HelpCircle,
  Sun,
  Moon,
} from 'lucide-react'
import { api } from './api.js'
import { useTheme, ThemeProvider } from './theme.jsx'
import LoginPage from './LoginPage.jsx'
import TabUebersicht from './tabs/TabUebersicht.jsx'
import TabStatistik from './tabs/TabStatistik.jsx'
import TabProtokolle from './tabs/TabProtokolle.jsx'
import TabDatenbank from './tabs/TabDatenbank.jsx'
import TabMail from './tabs/TabMail.jsx'
import TabBackup from './tabs/TabBackup.jsx'
import TabQRCode from './tabs/TabQRCode.jsx'
import TabMonitoring from './tabs/TabMonitoring.jsx'
import TabControlling from './tabs/TabControlling.jsx'
import TabKarte from './tabs/TabKarte.jsx'
import TabSortierung from './tabs/TabSortierung.jsx'
import TabHilfe from './tabs/TabHilfe.jsx'

const TABS = [
  { key: 'uebersicht', label: 'Übersicht', icon: LayoutDashboard },
  { key: 'statistik', label: 'Statistik', icon: BarChart3 },
  { key: 'protokolle', label: 'Arbeitsprotokolle', icon: ClipboardList },
  { key: 'datenbank', label: 'Datenbank', icon: Database },
  { key: 'mail', label: 'Mail-Verwaltung', icon: Mail },
  { key: 'backup', label: 'Backup', icon: HardDrive },
  { key: 'qrcode', label: 'QR-Codes', icon: QrCode },
  { key: 'karte', label: 'Karte', icon: MapPin },
  { key: 'sortierung', label: 'Sortierung', icon: Database },
  { key: 'controlling', label: 'Controlling', icon: TrendingUp },
  { key: 'monitoring', label: 'Monitoring', icon: Activity },
  { key: 'hilfe', label: 'Hilfe', icon: HelpCircle },
]

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [authChecking, setAuthChecking] = useState(true)
  const [activeTab, setActiveTab] = useState('uebersicht')
  const { theme, toggle: toggleTheme, t } = useTheme()
  const [customers, setCustomers] = useState([])
  const [properties, setProperties] = useState([])
  const [contacts, setContacts] = useState([])
  const [selectedKunde, setSelectedKunde] = useState(null)
  const [selectedLiegenschaft, setSelectedLiegenschaft] = useState(null)

  // Session prüfen beim Laden (inkl. QR-Token-Login)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const qrToken = params.get('token')

    // QR-Code Dashboard-Token → automatisch einloggen
    if (qrToken) {
      api.tokenLogin(qrToken)
        .then(data => {
          sessionStorage.setItem('dashboard_token', data.token)
          setIsAuthenticated(true)
          window.history.replaceState({}, '', window.location.pathname)
        })
        .catch(() => {
          // Ungültiger Token, normal weiter zur Login-Seite
        })
        .finally(() => setAuthChecking(false))
      return
    }

    // Bestehende Session prüfen
    const token = sessionStorage.getItem('dashboard_token')
    if (!token) {
      setAuthChecking(false)
      return
    }
    api.verifyToken()
      .then(() => setIsAuthenticated(true))
      .catch(() => sessionStorage.removeItem('dashboard_token'))
      .finally(() => setAuthChecking(false))
  }, [])

  useEffect(() => {
    if (!isAuthenticated) return
    api.getCustomers().then((data) => {
      setCustomers(data)
      // Kein automatisches Auswählen — Dashboard-Übersicht zuerst zeigen
    }).catch(() => {})
  }, [isAuthenticated])

  useEffect(() => {
    if (!selectedKunde) {
      setProperties([])
      setContacts([])
      setSelectedLiegenschaft(null)
      return
    }
    const kundeId = selectedKunde?.id || selectedKunde?.kunde_id
    if (!kundeId) return
    api.getProperties(kundeId).then((data) => {
      setProperties(data)
      // Keine automatische Liegenschaft-Auswahl
      setSelectedLiegenschaft(null)
    }).catch(() => setProperties([]))

    if (kundeId) api.getContacts(kundeId).then(setContacts).catch(() => setContacts([]))
  }, [selectedKunde])

  function handleLogout() {
    sessionStorage.removeItem('dashboard_token')
    setIsAuthenticated(false)
  }

  function handleKundeChange(e) {
    const id = e.target.value ? Number(e.target.value) : null
    if (!id) { setSelectedKunde(null); return }
    const kunde = customers.find(c => c.id === id)
    setSelectedKunde(kunde || null)
  }

  function handleLiegenschaftChange(e) {
    const id = e.target.value ? Number(e.target.value) : null
    if (!id) { setSelectedLiegenschaft(null); return }
    const prop = properties.find(p => (p.id || p.liegenschaft_id) === id)
    setSelectedLiegenschaft(prop || null)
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
      case 'qrcode':
        return <TabQRCode />
      case 'sortierung':
        return <TabSortierung />
      case 'karte':
        return <TabKarte />
      case 'controlling':
        return <TabControlling />
      case 'monitoring':
        return <TabMonitoring />
      case 'hilfe':
        return <TabHilfe />
      default:
        return null
    }
  }

  if (authChecking) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg)', color: 'var(--text-muted)' }}>
        Laden...
      </div>
    )
  }

  if (!isAuthenticated) {
    return <LoginPage onLogin={() => setIsAuthenticated(true)} />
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
            value={selectedKunde?.id ?? ''}
            onChange={handleKundeChange}
          >
            <option value="">— Alle Kunden —</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>

        <div className="sidebar-section">
          <div className="sidebar-label">Liegenschaft</div>
          <select
            className="sidebar-select"
            value={selectedLiegenschaft?.id ?? selectedLiegenschaft?.liegenschaft_id ?? ''}
            onChange={handleLiegenschaftChange}
            disabled={!selectedKunde}
          >
            <option value="">— Alle Liegenschaften —</option>
            {properties.map((p) => (
              <option key={p.id || p.liegenschaft_id} value={p.id || p.liegenschaft_id}>{p.name || p.belegenheit || p.liegenschaft || '-'}</option>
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

        <div style={{ flex: 1 }} />

        <div className="sidebar-section" style={{ paddingBottom: '1rem', display: 'flex', flexDirection: 'column', gap: 6 }}>
          <button
            onClick={toggleTheme}
            style={{
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 6,
              padding: '0.5rem',
              borderRadius: 6,
              border: '1px solid var(--border)',
              background: 'var(--bg-input)',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              fontSize: '0.85rem',
            }}
          >
            {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
            {theme === 'dark' ? 'Hell' : 'Dunkel'}
          </button>
          <button
            onClick={handleLogout}
            style={{
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 6,
              padding: '0.5rem',
              borderRadius: 6,
              border: '1px solid var(--border)',
              background: 'transparent',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              fontSize: '0.85rem',
            }}
          >
            <LogOut size={14} />
            Abmelden
          </button>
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
