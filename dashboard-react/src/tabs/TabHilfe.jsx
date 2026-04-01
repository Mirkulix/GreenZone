import { useState } from 'react'
import {
  HelpCircle, LayoutDashboard, BarChart3, ClipboardList, Database, Mail,
  HardDrive, QrCode, MapPin, TrendingUp, Activity, ChevronDown, ChevronRight,
  Users, Phone, Shield, Search, Download, Pencil, Undo2, Trash2, Copy,
  MousePointer2, Move, Smartphone, Lock, Eye, Save, Filter
} from 'lucide-react'

const sections = [
  {
    id: 'uebersicht',
    title: 'Übersicht',
    icon: LayoutDashboard,
    color: '#10b981',
    content: `
## Was zeigt die Übersicht?

Die Übersicht ist die Startseite des Dashboards. Sie zeigt auf einen Blick den aktuellen Stand aller Arbeiten.

### Ohne Kunden-Auswahl (Dashboard-Ansicht)

- **4 Kennzahlen**: Kunden, Liegenschaften, Leistungen, erledigte Aufgaben im laufenden Jahr
- **Letzte Arbeiten**: Die 15 zuletzt erledigten Aufgaben mit Mitarbeiter, Kunde, Datum
- **Mitarbeiter-Leistung**: Wer hat wie viele Aufgaben erledigt (Balkendiagramm)
- **Top Kunden**: Welche Kunden die meisten erledigten Aufgaben haben
- **Häufigste Kategorien**: Schnittarbeiten, Gartenpflege, Reinigung etc.
- **Standort-Karte**: Alle Liegenschaften auf der Karte mit Einzeichnungen
- **Liegenschaften pro Kunde**: Übersicht als Kacheln

### Mit Kunden-Auswahl (Sidebar)

Wählen Sie links in der Sidebar einen **Kunden** aus:
- Alle Liegenschaften des Kunden werden als Tabelle angezeigt
- Wählen Sie eine **Liegenschaft** aus, um Details zu sehen:
  - Adresse, Stadtteil, Kostenstelle, VE/Block
  - Standort auf der Karte (mit Einzeichnungen)
  - Ansprechpartner (hinzufügen, bearbeiten, löschen)
  - Alle Leistungen gruppiert nach Kategorie

### Ansprechpartner verwalten

Unter jeder Liegenschaft können Sie Ansprechpartner hinzufügen:
1. Liegenschaft auswählen
2. "Ansprechpartner hinzufügen" klicken
3. Name, E-Mail, Telefon, Rolle eingeben
4. Speichern — der Kontakt wird der Liegenschaft zugeordnet
5. Kontakte mit E-Mail stehen beim Mailversand zur Verfügung
    `
  },
  {
    id: 'statistik',
    title: 'Statistik',
    icon: BarChart3,
    color: '#3b82f6',
    content: `
## Statistik

Zeigt grafische Auswertungen über den gesamten Datenbestand:

- **Liegenschaften pro Kunde**: Horizontales Balkendiagramm (Top 15)
- **Leistungen nach Quelle**: Tortendiagramm (ERP-Sync, Modern-DB etc.)
- **Top 20 Kategorien**: Vertikales Balkendiagramm
- **Karte**: Alle Liegenschaften auf der Hamburg-Karte

Die Statistik zeigt den **Gesamtbestand** — für zeitraumbasierte Auswertungen nutzen Sie den **Controlling**-Tab.
    `
  },
  {
    id: 'protokolle',
    title: 'Arbeitsprotokolle',
    icon: ClipboardList,
    color: '#8b5cf6',
    content: `
## Arbeitsprotokolle

Hier sehen Sie alle erfassten Arbeiten der Mitarbeiter.

### Funktionen
- **Alle Protokolle** durchsuchen und filtern
- Sortierung nach Datum, Mitarbeiter, Kunde
- Details: Aufgabe, Kategorie, Belegenheit, Stadtteil, Notiz
- Protokolle werden von der **Mobile App** erstellt wenn Mitarbeiter Aufgaben abschließen

### Wie entstehen Protokolle?
1. Mitarbeiter öffnet die Mobile App (QR-Code scannen)
2. Wählt Kunde und Liegenschaft
3. Hakt erledigte Aufgaben ab
4. Klickt "Erfassen" — Protokoll wird erstellt
    `
  },
  {
    id: 'datenbank',
    title: 'Datenbank',
    icon: Database,
    color: '#f59e0b',
    content: `
## Datenbank-Editor

Direkter Zugriff auf alle Tabellen der Datenbank.

### Sicherheitsmodus
- Die Tabelle wird standardmäßig **nur lesend** angezeigt (Schutz vor versehentlichen Änderungen)
- Zum Bearbeiten: "Bearbeitung aktivieren" klicken → Bestätigung erforderlich
- Geänderte Zellen werden **orange markiert**
- Nach dem Speichern: **Verifikation** — Daten werden aus der Datenbank zurückgelesen und mit den gesendeten Werten verglichen

### Schema anzeigen
Klicken Sie auf **"Schema"** um alle Tabellen mit Spalten, Datentypen und Zeilenzahlen zu sehen.

### Tabellen
| Tabelle | Inhalt | Bearbeitbar |
|---------|--------|-------------|
| Kunden | Auftraggeber | Ja |
| Liegenschaften | Objekte/Adressen | Ja |
| Leistungen | Aufgaben pro Objekt | Ja |
| Kontakte | Ansprechpartner | Ja |
| Arbeitsprotokolle | Erledigte Arbeiten | Nur lesen |
| Mitarbeiter | Mitarbeiterprofile | Nur lesen |
| Mail-Vorlagen | E-Mail Templates | Nur lesen |
| Mail-Historie | Gesendete E-Mails | Nur lesen |

### CSV Export
Jede Tabelle kann als CSV-Datei exportiert werden (Button oben rechts).
    `
  },
  {
    id: 'mail',
    title: 'Mail-Verwaltung',
    icon: Mail,
    color: '#ec4899',
    content: `
## Mail-Verwaltung

Konfiguration und Verwaltung des E-Mail-Systems.

### Bereiche (Sub-Tabs)

**SMTP-Konfiguration**: E-Mail Server-Einstellungen. Das System nutzt Microsoft Graph API für den Versand (kein SMTP Port nötig).

**OAuth2**: Microsoft 365 Anmeldung. Hier wurde die Verbindung zu Microsoft eingerichtet. Der Mailversand läuft über die Graph API.

**Vorlagen**: E-Mail-Vorlagen mit Platzhaltern erstellen und bearbeiten:
- {empfaenger_name}, {belegenheit}, {adresse}
- {arbeiten_liste}, {signatur}, {mitarbeiter}
- Eine Vorlage kann als Standard markiert werden

**Mitarbeiter**: Profile mit E-Mail-Signatur für den Mailversand anlegen.

**Historie**: Alle gesendeten E-Mails mit Datum, Empfänger, Betreff, Status (gesendet/fehler).

**Test-Mail**: Verbindung testen — sendet eine Testmail über die konfigurierte Verbindung.

### Wie wird eine Mail versendet?
1. In der Mobile App: Aufgaben erledigen → "Mail senden"
2. Empfänger wird aus den Ansprechpartnern der Liegenschaft vorgeschlagen
3. Vorlage wird automatisch befüllt
4. Mail wird über Microsoft Graph API versendet
    `
  },
  {
    id: 'backup',
    title: 'Backup',
    icon: HardDrive,
    color: '#14b8a6',
    content: `
## Backup-System

Sicherung und Wiederherstellung der Datenbank.

### Backup erstellen
- Klick auf "Backup erstellen" — erzeugt eine ZIP-Datei der Datenbank
- Optional: Fotos mit einschließen
- Notiz zum Backup hinzufügen (z.B. "Vor Datenimport")
- Hot-Backup: funktioniert während das System läuft

### Backup verwalten
- **Liste** aller vorhandenen Backups mit Datum und Größe
- **Verifizieren**: Prüft die Integrität einer Backup-Datei (SHA256)
- **Wiederherstellen**: Stellt die Datenbank aus einem Backup wieder her
- **Löschen**: Entfernt ein Backup

### Datenbank-Statistiken
Zeigt aktuelle Größe, Tabellenanzahl und Zeilenzahlen.

### Automatische Rotation
Maximal 30 Backups werden aufbewahrt. Ältere werden automatisch gelöscht.
    `
  },
  {
    id: 'qrcode',
    title: 'QR-Codes',
    icon: QrCode,
    color: '#6366f1',
    content: `
## QR-Code Verwaltung

QR-Codes für den Zugang zur Mobile App und zum Dashboard.

### Mobile App QR-Codes
- Für jeden Mitarbeiter einen eigenen QR-Code erstellen
- Mitarbeiter scannt den Code mit dem Handy → App öffnet sich und ist eingeloggt
- Kein Passwort nötig — der Token ist im QR-Code enthalten

### Dashboard QR-Codes
- Für den schnellen Dashboard-Zugang (z.B. an einem geteilten Computer)
- Scannen → Dashboard öffnet sich eingeloggt

### Token verwalten
- Alle aktiven Tokens anzeigen
- Tokens deaktivieren oder löschen
- Letzter Zugriff wird angezeigt

### So erstellen Sie einen QR-Code
1. "QR-Code erstellen" klicken
2. Typ wählen: Mobile oder Dashboard
3. Mitarbeiter auswählen
4. QR-Code wird angezeigt — ausdrucken oder Screenshot machen
    `
  },
  {
    id: 'karte',
    title: 'Karten-Editor',
    icon: MapPin,
    color: '#f97316',
    content: `
## Karten-Editor

Interaktive Karte zum Bearbeiten von Liegenschaften und Einzeichnen von Bereichen.

### Liegenschaft auswählen
1. Links in der Liste eine Liegenschaft anklicken (Suche verfügbar)
2. Die Karte fliegt zum Standort
3. Der Name wird am Marker angezeigt

### Positionen korrigieren
- **Marker greifen und ziehen** — die neue Position wird automatisch in der Datenbank gespeichert
- Beim Verschieben wird der Liegenschaftsname angezeigt
- "Namen an/aus" Button blendet die Beschriftungen ein/aus

### Zeichenwerkzeuge
| Werkzeug | Beschreibung |
|----------|-------------|
| ⬠ Polygon | Geschlossene Fläche Punkt für Punkt zeichnen |
| 🌿 Freihand-Fläche | Geschlossene Fläche freihand zeichnen |
| 📐 Rechteck | Rechteck aufziehen |
| ⭕ Kreis | Kreis mit Mittelpunkt und Radius |
| 〰️ Linie / Weg | Linie mit Klick pro Punkt, Doppelklick beendet |
| ✏️ Freihand-Stift | Frei zeichnen (Maus gedrückt halten) |
| 📍 Markierung | Einzelnen Punkt setzen |
| 🏷️ Beschriftung | Text auf die Karte schreiben |

### Gartenpflege-Symbole
Klicken Sie ein Symbol (🌳🌲🌸🚿🗑️ etc.) und dann auf die Karte um es zu platzieren.

### Bearbeiten
| Aktion | Beschreibung | Tastenkürzel |
|--------|-------------|--------------|
| Auswählen | Annotation anklicken | — |
| Verschieben | "Verschieben"-Modus aktivieren, dann ziehen | — |
| Kopieren | Ausgewählte Annotation duplizieren | Ctrl+C |
| Löschen | Ausgewählte Annotation entfernen | Entf |
| Rückgängig | Letzte Aktion zurücknehmen | Ctrl+Z |
| Wiederherstellen | Zurückgenommene Aktion wiederholen | Ctrl+Shift+Z |
| Abbrechen | Werkzeug/Auswahl abbrechen | Esc |

### Farbe und Stärke
- **8 Farben** zur Auswahl in der Toolbar
- **4 Linienstärken** (2px, 3px, 5px, 8px)
- Farbe und Stärke vor dem Zeichnen auswählen

### Daten
- Alle Einzeichnungen werden **sofort in der Datenbank** gespeichert
- Einzeichnungen erscheinen auch in der **Übersicht**
- Bis zu **30 Schritte** können rückgängig gemacht werden
    `
  },
  {
    id: 'controlling',
    title: 'Controlling',
    icon: TrendingUp,
    color: '#10b981',
    content: `
## Controlling

Arbeitsauswertungen mit Filtern und Kennzahlen.

### Filter
- **Zeitraum**: Von / Bis Datum
- **Kunde**: Einzelnen Kunden auswählen
- **Mitarbeiter**: Nach bestimmtem Mitarbeiter filtern
- **Kategorie**: Nur bestimmte Aufgabenart anzeigen

### Kennzahlen (KPIs)
| KPI | Bedeutung |
|-----|-----------|
| Erledigte Aufgaben | Anzahl im gewählten Zeitraum |
| Erfüllungsquote | Erledigte vs. geplante Aufgaben (%) |
| Besuchte Objekte | Wie viele Liegenschaften wurden bearbeitet |
| Aktive Mitarbeiter | Wer hat im Zeitraum gearbeitet |

### Auswertungen
- **Aufgaben pro Kunde**: Welcher Kunde bekommt wie viel Leistung
- **Aufgaben pro Mitarbeiter**: Wer hat wie viel gearbeitet
- **Zeitverlauf**: Tagesübersicht als Liniendiagramm
- **Verteilung nach Kategorie**: Tortendiagramm
- **Nicht besuchte Liegenschaften**: Welche Objekte wurden nicht bearbeitet
- **Einzelaufstellungen**: Alle Einträge als Tabelle (ausklappbar)

### CSV Export
Oben rechts: "CSV Export" — lädt alle gefilterten Daten als CSV-Datei herunter.
    `
  },
  {
    id: 'monitoring',
    title: 'Monitoring & Einstellungen',
    icon: Activity,
    color: '#ef4444',
    content: `
## Monitoring & Einstellungen

System-Überwachung und Benutzerverwaltung.

### System-Status
- **Dienste-Status**: Backend, Mobile App, Dashboard, Nginx — grün = online
- **System-Ressourcen**: RAM, Festplatte, CPU-Last
- **Request-Statistik**: Gesamtzahl, Fehlerrate, Methoden

### Logs
- **Request-Log**: Letzte API-Aufrufe mit Methode, Pfad, Status, Dauer
- **Fehler-Log**: Alle 4xx/5xx Fehler mit Details
- **Top Endpoints**: Meistgenutzte API-Pfade

### Dashboard-Benutzer
Hier verwalten Sie alle Benutzer, die sich am Dashboard anmelden können:

1. **"+ Benutzer anlegen"** — Benutzername, Passwort, Anzeigename
2. **Passwort ändern** — pro Benutzer einzeln
3. **Deaktivieren** — Benutzer sperren ohne zu löschen
4. **Löschen** — Benutzer entfernen (nicht den letzten)
5. **2FA zurücksetzen** — falls Handy verloren

### Zwei-Faktor-Authentifizierung (2FA)
Jeder Benutzer kann 2FA für sein Konto aktivieren:

1. Im Monitoring-Tab nach unten scrollen → "Zwei-Faktor-Authentifizierung"
2. "Einrichten" klicken
3. QR-Code mit Authenticator-App scannen (Google Authenticator, Microsoft Authenticator, Authy)
4. Code aus der App eingeben → 2FA ist aktiviert
5. Ab sofort wird beim Login der 6-stellige Code abgefragt

**2FA deaktivieren**: Code eingeben → "Deaktivieren"
    `
  },
  {
    id: 'mobile',
    title: 'Mobile App',
    icon: Smartphone,
    color: '#22d3ee',
    content: `
## Mobile App (für Mitarbeiter im Feld)

Die Mobile App ist unter **greenzone.hopto.org/mobile/** erreichbar.

### Zugang
- Mitarbeiter bekommt einen **QR-Code** (erstellt im Dashboard unter "QR-Codes")
- QR-Code scannen → App öffnet sich eingeloggt
- Kein Passwort nötig — Token im QR-Code

### Funktionen

**Aufgaben-Tab**:
1. Kunde auswählen
2. Liegenschaft auswählen
3. Aufgaben werden angezeigt (gruppiert nach Kategorie)
4. Erledigte Aufgaben abhaken
5. Optional: Notiz eingeben, Fotos aufnehmen
6. "Erfassen" klicken → Arbeitsprotokoll wird erstellt

**Karte-Tab**: Alle Liegenschaften auf der Karte, ausgewählte wird grün markiert

**Verlauf-Tab**: Bisherige Arbeiten an der ausgewählten Liegenschaft

### PWA (Installation)
Die App kann als PWA auf dem Homescreen installiert werden:
- **Android**: Banner "App installieren" erscheint automatisch
- **iPhone**: Teilen → "Zum Home-Bildschirm"
    `
  },
  {
    id: 'sicherheit',
    title: 'Sicherheit',
    icon: Shield,
    color: '#f43f5e',
    content: `
## Sicherheit

### Login
- Dashboard-Login mit Benutzername + Passwort
- Optional: 2FA mit Authenticator-App
- Rate-Limiting: Nach 10 fehlgeschlagenen Versuchen wird die IP für 5 Minuten gesperrt

### API-Schutz
- Alle API-Aufrufe benötigen einen API-Key (wird automatisch vom Frontend geladen)
- Dashboard-Endpunkte benötigen zusätzlich einen JWT-Token (nach Login)
- Tokens laufen nach 24 Stunden ab

### Datenschutz
- Alle Daten liegen auf dem eigenen Server (kein Cloud-Dienst)
- HTTPS-Verschlüsselung über Let's Encrypt
- GeoIP-Sperre: Nur Zugriffe aus Deutschland erlaubt
- CrowdSec: Automatische Erkennung und Sperrung von Angriffsversuchen

### Passwörter
- Superuser-Passwort wird nur als Hash gespeichert (SHA256)
- Passwörter und Secrets liegen in der .env Datei (nicht im Code)
- JWT-Secret wird beim Serverstart aus .env geladen

### Backup
- Regelmäßig Backups erstellen (Tab "Backup")
- Backups werden mit SHA256 verifiziert
- Maximal 30 Backups werden aufbewahrt
    `
  },
  {
    id: 'installation',
    title: 'Installation',
    icon: HardDrive,
    color: '#64748b',
    content: `
## Installation

GreenZone kann auf zwei Arten betrieben werden:

### Option 1: Direkt auf Linux-Server

Voraussetzungen: Python 3.11+, Node.js 18+, Nginx, SQLite3

1. Repository klonen: \`git clone https://github.com/Mirkulix/GreenZone.git\`
2. Python-Pakete installieren: \`pip install -r requirements.txt\`
3. Node-Pakete installieren: \`cd dashboard-react && npm install && cd ../frontend && npm install\`
4. \`.env\` Datei anlegen (siehe README)
5. System starten: \`./scripts/start.sh start\`

**Befehle:**
- \`./scripts/start.sh start\` — Alle Dienste starten
- \`./scripts/start.sh stop\` — Alle Dienste stoppen
- \`./scripts/start.sh restart\` — Neustart
- \`./scripts/start.sh status\` — Status anzeigen
- \`./scripts/start.sh logs backend\` — Logs anzeigen

### Option 2: Docker

Voraussetzungen: Docker + Docker Compose

1. Repository klonen
2. \`.env\` Datei anlegen mit API_KEY, JWT_SECRET, SUPERUSER_PASSWORD
3. Starten: \`docker-compose up -d\`
4. Öffnen: \`http://localhost/dashboard/\`

**Docker-Befehle:**
- \`docker-compose up -d\` — Container starten
- \`docker-compose down\` — Container stoppen
- \`docker-compose up -d --build\` — Neu bauen und starten
- \`docker-compose logs -f\` — Logs anzeigen

**Persistente Daten (Volumes):**
- \`./data/\` — Datenbank (Master.db)
- \`./uploads/\` — Hochgeladene Fotos
- \`./backups/\` — Backup-Dateien
- \`./.env\` — Konfiguration und Secrets

**Wichtig:** Die Datenbank und Fotos liegen in Volumes außerhalb des Containers. Bei Container-Updates bleiben alle Daten erhalten.

### .env Datei (Pflichtfelder)

- **API_KEY** — Zufälliger Schlüssel für API-Zugriff
- **JWT_SECRET** — Zufälliger Schlüssel für Token-Signierung
- **SUPERUSER_USERNAME** — Admin-Benutzername
- **SUPERUSER_PASSWORD** — Admin-Passwort
- **ALLOWED_ORIGINS** — Erlaubte Domains (kommagetrennt)
    `
  },
]

export default function TabHilfe() {
  const [openSection, setOpenSection] = useState('uebersicht')

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 20 }}>
        <HelpCircle size={24} color="#10b981" />
        <div>
          <h2 style={{ color: '#e5e7eb', fontSize: 22, fontWeight: 700, margin: 0 }}>
            Hilfe &amp; Dokumentation
          </h2>
          <p style={{ color: '#6b7280', fontSize: 13, margin: 0 }}>
            Hohenberg Pflegemanager (GreenZone) — Vollständige Anleitung
          </p>
        </div>
      </div>

      {/* Schnellnavigation */}
      <div style={{
        display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 20,
        padding: 12, background: '#1f2937', borderRadius: 8, border: '1px solid #374151',
      }}>
        {sections.map(s => (
          <button key={s.id} onClick={() => setOpenSection(s.id)}
            style={{
              display: 'flex', alignItems: 'center', gap: 5, padding: '5px 12px', borderRadius: 6,
              border: openSection === s.id ? `1px solid ${s.color}` : '1px solid #374151',
              background: openSection === s.id ? s.color + '22' : '#111827',
              color: openSection === s.id ? s.color : '#9ca3af',
              cursor: 'pointer', fontSize: 12, fontWeight: 500,
            }}>
            <s.icon size={13} /> {s.title}
          </button>
        ))}
      </div>

      {/* Sektionen */}
      {sections.map(s => (
        <div key={s.id} style={{ marginBottom: 8 }}>
          <button onClick={() => setOpenSection(openSection === s.id ? null : s.id)}
            style={{
              display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '14px 16px',
              background: openSection === s.id ? '#1f2937' : '#111827',
              border: `1px solid ${openSection === s.id ? s.color + '66' : '#1e293b'}`,
              borderRadius: openSection === s.id ? '8px 8px 0 0' : 8,
              cursor: 'pointer', textAlign: 'left',
            }}>
            <div style={{
              width: 32, height: 32, borderRadius: 6, background: s.color + '22',
              display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
            }}>
              <s.icon size={18} color={s.color} />
            </div>
            <span style={{ color: '#e5e7eb', fontSize: 15, fontWeight: 600, flex: 1 }}>{s.title}</span>
            {openSection === s.id
              ? <ChevronDown size={18} color="#6b7280" />
              : <ChevronRight size={18} color="#6b7280" />
            }
          </button>

          {openSection === s.id && (
            <div style={{
              padding: '16px 20px', background: '#1f2937',
              border: `1px solid ${s.color}66`, borderTop: 'none',
              borderRadius: '0 0 8px 8px',
            }}>
              <MarkdownContent content={s.content} />
            </div>
          )}
        </div>
      ))}

      {/* Footer */}
      <div style={{
        marginTop: 24, padding: 16, background: '#111827', borderRadius: 8,
        border: '1px solid #1e293b', textAlign: 'center',
      }}>
        <div style={{ color: '#6b7280', fontSize: 12 }}>
          Hohenberg Pflegemanager (GreenZone) | Version 1.0
        </div>
        <div style={{ color: '#4b5563', fontSize: 11, marginTop: 4 }}>
          Bei Fragen oder Problemen wenden Sie sich an den Administrator.
        </div>
      </div>
    </div>
  )
}

// Einfacher Markdown-zu-HTML Renderer
function MarkdownContent({ content }) {
  const lines = content.trim().split('\n')
  const elements = []
  let i = 0
  let inTable = false
  let tableRows = []

  const flushTable = () => {
    if (tableRows.length < 2) return
    const headers = tableRows[0].split('|').map(c => c.trim()).filter(Boolean)
    const rows = tableRows.slice(2).map(r => r.split('|').map(c => c.trim()).filter(Boolean))
    elements.push(
      <div key={`table-${i}`} style={{ overflowX: 'auto', marginBottom: 12 }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr>{headers.map((h, j) => <th key={j} style={{ padding: '6px 10px', textAlign: 'left', borderBottom: '2px solid #374151', color: '#9ca3af' }}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row, ri) => (
              <tr key={ri}>{row.map((cell, ci) => <td key={ci} style={{ padding: '5px 10px', borderBottom: '1px solid #1e293b', color: '#d1d5db' }}>{cell}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
    )
    tableRows = []
    inTable = false
  }

  while (i < lines.length) {
    const line = lines[i]

    if (line.match(/^\|/)) {
      if (!inTable) inTable = true
      tableRows.push(line)
      i++
      if (i >= lines.length || !lines[i]?.match(/^\|/)) flushTable()
      continue
    }
    if (inTable) flushTable()

    if (line.match(/^### /)) {
      elements.push(<h4 key={i} style={{ color: '#e5e7eb', fontSize: 14, fontWeight: 700, marginTop: 16, marginBottom: 6 }}>{line.replace(/^### /, '')}</h4>)
    } else if (line.match(/^## /)) {
      elements.push(<h3 key={i} style={{ color: '#e5e7eb', fontSize: 16, fontWeight: 700, marginTop: 8, marginBottom: 8 }}>{line.replace(/^## /, '')}</h3>)
    } else if (line.match(/^\d+\. /)) {
      const items = [line]
      while (i + 1 < lines.length && lines[i + 1].match(/^\d+\. /)) { i++; items.push(lines[i]) }
      elements.push(
        <ol key={i} style={{ paddingLeft: 20, margin: '6px 0', color: '#d1d5db', fontSize: 13, lineHeight: 1.7 }}>
          {items.map((item, j) => <li key={j}>{renderInline(item.replace(/^\d+\. /, ''))}</li>)}
        </ol>
      )
    } else if (line.match(/^- /)) {
      const items = [line]
      while (i + 1 < lines.length && lines[i + 1].match(/^- /)) { i++; items.push(lines[i]) }
      elements.push(
        <ul key={i} style={{ paddingLeft: 20, margin: '6px 0', color: '#d1d5db', fontSize: 13, lineHeight: 1.7 }}>
          {items.map((item, j) => <li key={j}>{renderInline(item.replace(/^- /, ''))}</li>)}
        </ul>
      )
    } else if (line.trim() === '') {
      // skip
    } else {
      elements.push(<p key={i} style={{ color: '#d1d5db', fontSize: 13, lineHeight: 1.7, margin: '6px 0' }}>{renderInline(line)}</p>)
    }
    i++
  }
  if (inTable) flushTable()

  return <div>{elements}</div>
}

function renderInline(text) {
  const parts = []
  let remaining = text
  let key = 0

  while (remaining.length > 0) {
    const boldMatch = remaining.match(/\*\*(.+?)\*\*/)
    const codeMatch = remaining.match(/`(.+?)`/)

    let firstMatch = null
    let firstIdx = remaining.length

    if (boldMatch && boldMatch.index < firstIdx) { firstMatch = 'bold'; firstIdx = boldMatch.index }
    if (codeMatch && codeMatch.index < firstIdx) { firstMatch = 'code'; firstIdx = codeMatch.index }

    if (!firstMatch) {
      parts.push(<span key={key++}>{remaining}</span>)
      break
    }

    if (firstIdx > 0) parts.push(<span key={key++}>{remaining.substring(0, firstIdx)}</span>)

    if (firstMatch === 'bold') {
      parts.push(<strong key={key++} style={{ color: '#f3f4f6' }}>{boldMatch[1]}</strong>)
      remaining = remaining.substring(firstIdx + boldMatch[0].length)
    } else {
      parts.push(<code key={key++} style={{ background: '#374151', color: '#e5e7eb', padding: '1px 5px', borderRadius: 3, fontSize: '0.9em' }}>{codeMatch[1]}</code>)
      remaining = remaining.substring(firstIdx + codeMatch[0].length)
    }
  }

  return parts
}
