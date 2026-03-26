"""
Hohenberg Pflegemanager — Master.db Frontend
=============================================
Streamlit-Dashboard fuer die zentrale Gartenpflege-Datenbank.

Tabs:
  1. Uebersicht  — Kunde > Belegenheit > Leistungen + Karte
  2. Statistik   — Charts und Auswertungen
  3. Datenbank   — Rohdaten-Explorer mit Export

Start:  streamlit run app.py
"""

import streamlit as st
import pandas as pd
import sqlite3
import os
import html
import plotly.express as px

# ─── Folium (optional, graceful fallback) ─────────────────────────────────────
try:
    import folium
    from streamlit_folium import st_folium
    HAS_FOLIUM = True
except ImportError:
    HAS_FOLIUM = False

# ─── Konfiguration ────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "Master.db")
HAMBURG_CENTER = [53.55, 10.0]

st.set_page_config(
    page_title="Hohenberg Pflegemanager",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── CSS Styling ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;700&family=Inter:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}
h1, h2, h3, h4 {
    font-family: 'Outfit', sans-serif !important;
    letter-spacing: -0.02em;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
}
section[data-testid="stSidebar"] * {
    color: #e2e8f0 !important;
}
section[data-testid="stSidebar"] .stSelectbox label {
    color: #94a3b8 !important;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    font-weight: 600;
}
/* Sidebar Selectbox Input - dunkler Hintergrund, heller Text */
section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] {
    background: #1e293b !important;
    border: 1px solid #334155 !important;
    border-radius: 10px !important;
}
section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] * {
    color: #e2e8f0 !important;
    background: transparent !important;
}
section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"]:hover {
    border-color: #4f6b8a !important;
}
/* Dropdown-Menu dunkles Theme */
[data-baseweb="popover"] {
    background: #1e293b !important;
    border: 1px solid #334155 !important;
}
[data-baseweb="popover"] li {
    color: #e2e8f0 !important;
    background: #1e293b !important;
}
[data-baseweb="popover"] li:hover {
    background: #334155 !important;
}

/* Info Card */
.info-card {
    background: linear-gradient(135deg, #f0fdf4, #ecfdf5);
    border: 1px solid #bbf7d0;
    border-radius: 16px;
    padding: 24px;
    margin-bottom: 16px;
}
.info-card h3 {
    margin: 0 0 12px 0;
    color: #166534;
    font-size: 1.1rem;
}
.info-row {
    display: flex;
    justify-content: space-between;
    padding: 6px 0;
    border-bottom: 1px solid #dcfce7;
    font-size: 0.9rem;
}
.info-label { color: #64748b; font-weight: 500; }
.info-value { color: #0f172a; font-weight: 600; }

/* Leistung Cards */
.kategorie-header {
    background: linear-gradient(135deg, #1e293b, #334155);
    color: white;
    padding: 10px 18px;
    border-radius: 12px 12px 0 0;
    font-family: 'Outfit', sans-serif;
    font-weight: 600;
    font-size: 0.95rem;
    margin-top: 16px;
}
.leistung-item {
    background: white;
    border: 1px solid #e2e8f0;
    border-top: none;
    padding: 12px 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.88rem;
}
.leistung-item:last-child {
    border-radius: 0 0 12px 12px;
}
.leistung-aufgabe { color: #1e293b; font-weight: 500; }
.leistung-freq {
    background: #dbeafe;
    color: #1e40af;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 600;
    white-space: nowrap;
}
.leistung-anmerkung {
    color: #94a3b8;
    font-size: 0.8rem;
    font-style: italic;
}

/* Metric cards */
.metric-row {
    display: flex;
    gap: 16px;
    margin-bottom: 24px;
}
.metric-card {
    background: white;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 20px 24px;
    flex: 1;
    text-align: center;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}
.metric-value {
    font-family: 'Outfit', sans-serif;
    font-size: 2rem;
    font-weight: 700;
    color: #0f172a;
}
.metric-label {
    color: #64748b;
    font-size: 0.8rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 4px;
}

/* No-geo fallback */
.no-geo {
    background: #fef3c7;
    border: 1px solid #fde68a;
    border-radius: 12px;
    padding: 24px;
    text-align: center;
    color: #92400e;
}
</style>
""", unsafe_allow_html=True)


# ─── Datenbank-Funktionen ─────────────────────────────────────────────────────
import threading

_db_lock = threading.Lock()


@st.cache_resource
def get_connection():
    """Erstellt eine gecachte DB-Verbindung (thread-safe via Lock)."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.row_factory = sqlite3.Row
    return conn


@st.cache_data(ttl=300)
def load_kunden():
    """Laedt alle Kunden mit Liegenschafts-Anzahl."""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT k.id, k.name, k.kurzname,
               COUNT(l.id) as anz_liegenschaften
        FROM kunden k
        LEFT JOIN liegenschaften l ON k.id = l.kunden_id
        GROUP BY k.id
        HAVING anz_liegenschaften > 0
        ORDER BY k.name
    """, conn)
    return df


@st.cache_data(ttl=300)
def load_liegenschaften(kunden_id):
    """Laedt Liegenschaften eines Kunden."""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT id, belegenheit, ve_block_we, kostenstelle, stadtteil,
               latitude, longitude, quelle
        FROM liegenschaften
        WHERE kunden_id = ?
        ORDER BY belegenheit
    """, conn, params=(kunden_id,))
    return df


@st.cache_data(ttl=300)
def load_leistungen(liegenschaft_id):
    """Laedt alle Leistungen einer Liegenschaft."""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT kategorie, aufgabe, soll_frequenz, code, anmerkung, quelle
        FROM leistungen
        WHERE liegenschaft_id = ?
        ORDER BY kategorie, aufgabe
    """, conn, params=(liegenschaft_id,))
    return df


@st.cache_data(ttl=300)
def load_kontakte(kunden_id):
    """Laedt Kontakte eines Kunden."""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT name, telefon, email, rolle
        FROM kontakte
        WHERE kunden_id = ?
    """, conn, params=(kunden_id,))
    return df


@st.cache_data(ttl=300)
def load_stats():
    """Laedt Statistik-Daten."""
    conn = get_connection()
    stats = {}

    # Gesamt-Metriken
    stats["total_kunden"] = pd.read_sql_query("SELECT COUNT(*) as n FROM kunden", conn).iloc[0]["n"]
    stats["total_lieg"] = pd.read_sql_query("SELECT COUNT(*) as n FROM liegenschaften", conn).iloc[0]["n"]
    stats["total_leist"] = pd.read_sql_query("SELECT COUNT(*) as n FROM leistungen", conn).iloc[0]["n"]
    stats["total_kontakte"] = pd.read_sql_query("SELECT COUNT(*) as n FROM kontakte", conn).iloc[0]["n"]
    stats["mit_geo"] = pd.read_sql_query(
        "SELECT COUNT(*) as n FROM liegenschaften WHERE latitude IS NOT NULL", conn
    ).iloc[0]["n"]

    # Liegenschaften pro Kunde (Top 15)
    stats["lieg_pro_kunde"] = pd.read_sql_query("""
        SELECT COALESCE(k.kurzname, k.name) as Kunde, COUNT(l.id) as Liegenschaften
        FROM kunden k
        JOIN liegenschaften l ON k.id = l.kunden_id
        GROUP BY k.id
        ORDER BY Liegenschaften DESC
        LIMIT 15
    """, conn)

    # Leistungen pro Kategorie (Top 20)
    stats["leist_pro_kat"] = pd.read_sql_query("""
        SELECT kategorie as Kategorie, COUNT(*) as Anzahl
        FROM leistungen
        WHERE kategorie IS NOT NULL AND kategorie != ''
        GROUP BY kategorie
        ORDER BY Anzahl DESC
        LIMIT 20
    """, conn)

    # Leistungen pro Quelle
    stats["leist_pro_quelle"] = pd.read_sql_query("""
        SELECT quelle as Quelle, COUNT(*) as Anzahl
        FROM leistungen
        GROUP BY quelle
        ORDER BY Anzahl DESC
    """, conn)

    # Alle Liegenschaften mit Geo fuer Karte
    stats["geo_all"] = pd.read_sql_query("""
        SELECT l.belegenheit, l.latitude, l.longitude, l.stadtteil,
               COALESCE(k.kurzname, k.name) as kunde
        FROM liegenschaften l
        JOIN kunden k ON l.kunden_id = k.id
        WHERE l.latitude IS NOT NULL AND l.longitude IS NOT NULL
    """, conn)

    return stats


@st.cache_data(ttl=60)
def load_arbeitsprotokolle():
    """Laedt alle Arbeitsprotokolle mit Joins."""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT
            ap.id,
            ap.datum,
            ap.mitarbeiter,
            ap.status,
            ap.notiz,
            l.aufgabe,
            l.kategorie,
            l.soll_frequenz,
            lg.belegenheit,
            lg.stadtteil,
            COALESCE(k.kurzname, k.name) as kunde
        FROM arbeitsprotokolle ap
        JOIN leistungen l ON l.id = ap.leistung_id
        JOIN liegenschaften lg ON lg.id = ap.liegenschaft_id
        JOIN kunden k ON k.id = lg.kunden_id
        ORDER BY ap.datum DESC
    """, conn)
    return df


@st.cache_data(ttl=60)
def load_protokoll_stats():
    """Laedt Arbeitsprotokoll-Statistiken."""
    conn = get_connection()
    stats = {}
    stats["total"] = pd.read_sql_query("SELECT COUNT(*) as n FROM arbeitsprotokolle", conn).iloc[0]["n"]
    stats["today"] = pd.read_sql_query(
        "SELECT COUNT(*) as n FROM arbeitsprotokolle WHERE date(datum) = date('now')", conn
    ).iloc[0]["n"]
    stats["this_year"] = pd.read_sql_query(
        "SELECT COUNT(*) as n FROM arbeitsprotokolle WHERE strftime('%Y', datum) = strftime('%Y', 'now')", conn
    ).iloc[0]["n"]
    stats["workers"] = pd.read_sql_query(
        "SELECT COUNT(DISTINCT mitarbeiter) as n FROM arbeitsprotokolle", conn
    ).iloc[0]["n"]

    stats["per_kunde"] = pd.read_sql_query("""
        SELECT COALESCE(k.kurzname, k.name) as Kunde, COUNT(*) as Anzahl
        FROM arbeitsprotokolle ap
        JOIN liegenschaften lg ON lg.id = ap.liegenschaft_id
        JOIN kunden k ON k.id = lg.kunden_id
        WHERE strftime('%Y', ap.datum) = strftime('%Y', 'now')
        GROUP BY k.id ORDER BY Anzahl DESC
    """, conn)

    stats["per_worker"] = pd.read_sql_query("""
        SELECT mitarbeiter as Mitarbeiter, COUNT(*) as Anzahl
        FROM arbeitsprotokolle
        WHERE strftime('%Y', datum) = strftime('%Y', 'now')
        GROUP BY mitarbeiter ORDER BY Anzahl DESC
    """, conn)

    stats["per_month"] = pd.read_sql_query("""
        SELECT strftime('%Y-%m', datum) as Monat, COUNT(*) as Anzahl
        FROM arbeitsprotokolle
        WHERE strftime('%Y', datum) = strftime('%Y', 'now')
        GROUP BY Monat ORDER BY Monat
    """, conn)

    return stats


@st.cache_data(ttl=60)
def load_fotos(liegenschaft_id=None):
    """Laedt Fotos, optional gefiltert nach Liegenschaft."""
    conn = get_connection()
    if liegenschaft_id:
        return pd.read_sql_query("""
            SELECT f.id, f.datum, f.mitarbeiter, f.dateiname, f.dateipfad,
                   f.beschreibung, lg.belegenheit, COALESCE(k.kurzname, k.name) as kunde
            FROM fotos f
            LEFT JOIN liegenschaften lg ON lg.id = f.liegenschaft_id
            LEFT JOIN kunden k ON k.id = lg.kunden_id
            WHERE f.liegenschaft_id = ?
            ORDER BY f.datum DESC
        """, conn, params=(liegenschaft_id,))
    else:
        return pd.read_sql_query("""
            SELECT f.id, f.datum, f.mitarbeiter, f.dateiname, f.dateipfad,
                   f.beschreibung, f.liegenschaft_id,
                   lg.belegenheit, COALESCE(k.kurzname, k.name) as kunde
            FROM fotos f
            LEFT JOIN liegenschaften lg ON lg.id = f.liegenschaft_id
            LEFT JOIN kunden k ON k.id = lg.kunden_id
            ORDER BY lg.belegenheit, f.datum DESC
        """, conn)


FOTO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "uploads", "fotos")


@st.cache_data(ttl=300)
def load_table(table_name):
    """Laedt eine komplette Tabelle."""
    conn = get_connection()
    if table_name == "kunden":
        return pd.read_sql_query("""
            SELECT k.id, k.name, k.kurzname, k.kategorie, k.quelle,
                   COUNT(l.id) as anz_liegenschaften
            FROM kunden k
            LEFT JOIN liegenschaften l ON k.id = l.kunden_id
            GROUP BY k.id
            ORDER BY k.name
        """, conn)
    elif table_name == "liegenschaften":
        return pd.read_sql_query("""
            SELECT l.id, COALESCE(k.kurzname, k.name) as kunde,
                   l.belegenheit, l.ve_block_we, l.kostenstelle, l.stadtteil,
                   l.latitude, l.longitude, l.quelle
            FROM liegenschaften l
            JOIN kunden k ON l.kunden_id = k.id
            ORDER BY k.name, l.belegenheit
        """, conn)
    elif table_name == "leistungen":
        return pd.read_sql_query("""
            SELECT le.id, COALESCE(k.kurzname, k.name) as kunde,
                   l.belegenheit, le.kategorie, le.aufgabe,
                   le.soll_frequenz, le.code, le.anmerkung, le.quelle
            FROM leistungen le
            JOIN liegenschaften l ON le.liegenschaft_id = l.id
            JOIN kunden k ON l.kunden_id = k.id
            ORDER BY k.name, l.belegenheit, le.kategorie
        """, conn)
    elif table_name == "kontakte":
        return pd.read_sql_query("""
            SELECT c.id, COALESCE(k.kurzname, k.name) as kunde,
                   c.name, c.telefon, c.email, c.rolle
            FROM kontakte c
            JOIN kunden k ON c.kunden_id = k.id
            ORDER BY k.name, c.name
        """, conn)
    elif table_name == "arbeitsprotokolle":
        return pd.read_sql_query("""
            SELECT ap.id, ap.datum, ap.mitarbeiter, ap.status, ap.notiz,
                   l.aufgabe, l.kategorie,
                   lg.belegenheit, COALESCE(k.kurzname, k.name) as kunde
            FROM arbeitsprotokolle ap
            JOIN leistungen l ON l.id = ap.leistung_id
            JOIN liegenschaften lg ON lg.id = ap.liegenschaft_id
            JOIN kunden k ON k.id = lg.kunden_id
            ORDER BY ap.datum DESC
        """, conn)
    elif table_name == "fotos":
        return pd.read_sql_query("""
            SELECT f.id, f.datum, f.mitarbeiter, f.dateiname, f.dateipfad,
                   f.beschreibung, f.protokoll_id,
                   lg.belegenheit, COALESCE(k.kurzname, k.name) as kunde
            FROM fotos f
            LEFT JOIN liegenschaften lg ON lg.id = f.liegenschaft_id
            LEFT JOIN kunden k ON k.id = lg.kunden_id
            ORDER BY f.datum DESC
        """, conn)
    return pd.DataFrame()


# ─── Sidebar ──────────────────────────────────────────────────────────────────
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "hohenberg_logo.png")

with st.sidebar:
    if os.path.exists(LOGO_PATH):
        st.image(LOGO_PATH, use_container_width=True)
    else:
        st.markdown("### 🌿 Hohenberg")
    st.markdown("##### Pflegemanager")
    st.divider()

    # Kunden-Auswahl
    kunden_df = load_kunden()
    kunden_options = {
        row["id"]: f"{row['kurzname']} — {row['name']}" if row["kurzname"] else row["name"]
        for _, row in kunden_df.iterrows()
    }

    selected_kunde_id = st.selectbox(
        "KUNDE",
        options=list(kunden_options.keys()),
        format_func=lambda x: kunden_options[x],
        index=None,
        placeholder="Kunde waehlen..."
    )

    # Belegenheit-Auswahl (gefiltert)
    selected_lieg_id = None
    if selected_kunde_id:
        lieg_df = load_liegenschaften(selected_kunde_id)

        if len(lieg_df) > 0:
            lieg_options = {}
            for _, row in lieg_df.iterrows():
                label = row["belegenheit"] or "(ohne Adresse)"
                if row["ve_block_we"]:
                    label = f"{row['ve_block_we']} — {label}"
                lieg_options[row["id"]] = label

            selected_lieg_id = st.selectbox(
                "BELEGENHEIT",
                options=list(lieg_options.keys()),
                format_func=lambda x: lieg_options[x],
                index=None,
                placeholder="Liegenschaft waehlen..."
            )
        else:
            st.info("Keine Liegenschaften fuer diesen Kunden.")

    # Kontakte anzeigen
    if selected_kunde_id:
        kontakte_df = load_kontakte(selected_kunde_id)
        if len(kontakte_df) > 0:
            st.divider()
            st.markdown("##### Kontakte")
            for _, k in kontakte_df.iterrows():
                name = k["name"] or "-"
                tel = k["telefon"] or ""
                email = k["email"] or ""
                st.markdown(f"**{name}**")
                if tel:
                    st.markdown(f"📞 {tel}")
                if email:
                    st.markdown(f"✉️ {email}")
                st.markdown("---")


# ─── Hauptbereich: Tabs ──────────────────────────────────────────────────────
tab1, tab2, tab4, tab3, tab5, tab6 = st.tabs(["📋 Uebersicht", "📊 Statistik", "📝 Arbeitsprotokolle", "🗄️ Datenbank", "✉️ Mail-Verwaltung", "💾 Backup"])

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1: UEBERSICHT
# ═══════════════════════════════════════════════════════════════════════════════
with tab1:
    if not selected_kunde_id:
        st.markdown("## Willkommen beim Hohenberg Pflegemanager")
        st.markdown("Waehle links einen **Kunden** und eine **Belegenheit** aus, um die Details zu sehen.")

        # Quick Stats
        stats = load_stats()
        st.markdown(f"""
        <div class="metric-row">
            <div class="metric-card">
                <div class="metric-value">{stats['total_kunden']}</div>
                <div class="metric-label">Kunden</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{stats['total_lieg']}</div>
                <div class="metric-label">Liegenschaften</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{stats['total_leist']}</div>
                <div class="metric-label">Leistungen</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{stats['mit_geo']}</div>
                <div class="metric-label">Mit Geo-Daten</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    elif not selected_lieg_id:
        # Kunde gewaehlt, aber keine Liegenschaft
        kunde_row = kunden_df[kunden_df["id"] == selected_kunde_id].iloc[0]
        kunde_name = kunde_row["kurzname"] if kunde_row["kurzname"] else kunde_row["name"]
        st.markdown(f"## {kunde_name}")
        st.markdown(f"**{kunde_row['anz_liegenschaften']}** Liegenschaften — waehle eine aus der Sidebar.")

        # Tabelle der Liegenschaften
        if len(lieg_df) > 0:
            display_df = lieg_df[["belegenheit", "ve_block_we", "stadtteil", "kostenstelle"]].copy()
            display_df = display_df.fillna("-")
            display_df.columns = ["Belegenheit", "VE/Block/WE", "Stadtteil", "Kostenstelle"]
            st.dataframe(display_df, use_container_width=True, hide_index=True)

    else:
        # Kunde + Liegenschaft gewaehlt -> Vollansicht
        lieg_row = lieg_df[lieg_df["id"] == selected_lieg_id].iloc[0]
        kunde_row = kunden_df[kunden_df["id"] == selected_kunde_id].iloc[0]
        kunde_name = kunde_row["kurzname"] if kunde_row["kurzname"] else kunde_row["name"]
        leistungen_df = load_leistungen(selected_lieg_id)

        st.markdown(f"## {lieg_row['belegenheit'] or 'Unbekannt'}")

        col_left, col_right = st.columns([3, 2])

        with col_left:
            # Info-Card
            ve = html.escape(str(lieg_row["ve_block_we"] or "-"))
            stadtteil = html.escape(str(lieg_row["stadtteil"] or "-"))
            kst = html.escape(str(lieg_row["kostenstelle"] or "-"))
            quelle = html.escape(str(lieg_row["quelle"] or "-"))
            kunde_name_safe = html.escape(str(kunde_name))

            st.markdown(f"""
            <div class="info-card">
                <h3>📍 Liegenschafts-Info</h3>
                <div class="info-row">
                    <span class="info-label">Kunde</span>
                    <span class="info-value">{kunde_name_safe}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">VE / Block / WE</span>
                    <span class="info-value">{ve}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Stadtteil</span>
                    <span class="info-value">{stadtteil}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Kostenstelle</span>
                    <span class="info-value">{kst}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Quelle</span>
                    <span class="info-value">{quelle}</span>
                </div>
                <div class="info-row" style="border-bottom:none;">
                    <span class="info-label">Leistungen</span>
                    <span class="info-value">{len(leistungen_df)}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Leistungen gruppiert nach Kategorie
            if len(leistungen_df) > 0:
                st.markdown("#### Leistungsverzeichnis")
                kategorien = leistungen_df["kategorie"].fillna("Sonstige").unique()

                for kat in kategorien:
                    kat_df = leistungen_df[leistungen_df["kategorie"].fillna("Sonstige") == kat]
                    items_html = ""
                    for _, row in kat_df.iterrows():
                        freq_badge = ""
                        if row["soll_frequenz"]:
                            freq_badge = f'<span class="leistung-freq">{html.escape(str(row["soll_frequenz"]))}</span>'

                        anm = ""
                        if row["anmerkung"] and str(row["anmerkung"]).strip() and str(row["anmerkung"]).strip() != "nan":
                            anm = f'<div class="leistung-anmerkung">{html.escape(str(row["anmerkung"]))}</div>'

                        items_html += (
                            f'<div class="leistung-item">'
                            f'<div><span class="leistung-aufgabe">{html.escape(str(row["aufgabe"]))}</span>{anm}</div>'
                            f'{freq_badge}'
                            f'</div>'
                        )

                    block_html = f'<div class="kategorie-header">{html.escape(str(kat))} ({len(kat_df)})</div>{items_html}'
                    st.markdown(block_html, unsafe_allow_html=True)
            else:
                st.info("Keine Leistungen fuer diese Liegenschaft hinterlegt.")

        with col_right:
            # Karte
            lat = lieg_row["latitude"]
            lon = lieg_row["longitude"]

            if lat and lon and HAS_FOLIUM:
                st.markdown("#### Karte")
                m = folium.Map(location=[lat, lon], zoom_start=16, tiles="OpenStreetMap")
                folium.Marker(
                    [lat, lon],
                    popup=f"<b>{html.escape(str(lieg_row['belegenheit']))}</b><br>{html.escape(str(stadtteil))}",
                    tooltip=lieg_row["belegenheit"],
                    icon=folium.Icon(color="green", icon="leaf", prefix="fa")
                ).add_to(m)

                # Kreis um die Liegenschaft
                folium.Circle(
                    [lat, lon],
                    radius=80,
                    color="#16a34a",
                    fill=True,
                    fill_opacity=0.1
                ).add_to(m)

                st_folium(m, width=None, height=450)

                st.caption(f"📍 {lat:.6f}, {lon:.6f}")
            elif lat and lon and not HAS_FOLIUM:
                st.warning("Folium nicht installiert. `pip install folium streamlit-folium`")
                st.metric("Latitude", f"{lat:.6f}")
                st.metric("Longitude", f"{lon:.6f}")
            else:
                st.markdown("""
                <div class="no-geo">
                    <div style="font-size:2rem; margin-bottom:8px;">🗺️</div>
                    <strong>Keine Geo-Daten vorhanden</strong><br>
                    Fuer diese Liegenschaft wurden noch keine Koordinaten hinterlegt.
                </div>
                """, unsafe_allow_html=True)

            # Fotos dieser Liegenschaft
            lieg_fotos = load_fotos(selected_lieg_id)
            if len(lieg_fotos) > 0:
                st.markdown(f"#### 📸 Fotos ({len(lieg_fotos)})")
                foto_cols = st.columns(3)
                for idx, (_, frow) in enumerate(lieg_fotos.iterrows()):
                    col = foto_cols[idx % 3]
                    foto_path = os.path.join(FOTO_DIR, frow["dateipfad"]) if frow["dateipfad"] else None
                    with col:
                        if foto_path and os.path.exists(foto_path):
                            st.image(foto_path, use_container_width=True)
                            st.caption(f"{frow.get('mitarbeiter', '')} — {frow['datum'][:10]}")
                        else:
                            st.warning(f"Nicht gefunden: {frow['dateipfad']}")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2: STATISTIK
# ═══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown("## Statistik & Auswertung")

    stats = load_stats()

    # Metriken
    st.markdown(f"""
    <div class="metric-row">
        <div class="metric-card">
            <div class="metric-value">{stats['total_kunden']}</div>
            <div class="metric-label">Kunden</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{stats['total_lieg']}</div>
            <div class="metric-label">Liegenschaften</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{stats['total_leist']}</div>
            <div class="metric-label">Leistungen</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{100 * stats['mit_geo'] / max(stats['total_lieg'], 1):.0f}%</div>
            <div class="metric-label">Geo-Abdeckung</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Charts in 2 Spalten
    col1, col2 = st.columns(2)

    with col1:
        # Liegenschaften pro Kunde
        st.markdown("#### Liegenschaften pro Kunde")
        fig1 = px.bar(
            stats["lieg_pro_kunde"],
            x="Liegenschaften", y="Kunde",
            orientation="h",
            color="Liegenschaften",
            color_continuous_scale="Greens"
        )
        fig1.update_layout(
            height=450, showlegend=False,
            yaxis=dict(autorange="reversed"),
            coloraxis_showscale=False,
            margin=dict(l=0, r=20, t=10, b=0)
        )
        st.plotly_chart(fig1, use_container_width=True)

    with col2:
        # Leistungen pro Quelle (Pie)
        st.markdown("#### Leistungen pro Quelle")
        fig2 = px.pie(
            stats["leist_pro_quelle"],
            values="Anzahl", names="Quelle",
            color_discrete_sequence=px.colors.qualitative.Set3,
            hole=0.4
        )
        fig2.update_layout(height=450, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig2, use_container_width=True)

    # Leistungen pro Kategorie
    st.markdown("#### Top 20 Leistungs-Kategorien")
    fig3 = px.bar(
        stats["leist_pro_kat"],
        x="Anzahl", y="Kategorie",
        orientation="h",
        color="Anzahl",
        color_continuous_scale="Blues"
    )
    fig3.update_layout(
        height=600, showlegend=False,
        yaxis=dict(autorange="reversed"),
        coloraxis_showscale=False,
        margin=dict(l=0, r=20, t=10, b=0)
    )
    st.plotly_chart(fig3, use_container_width=True)

    # Uebersichtskarte
    st.markdown("#### Alle Liegenschaften auf der Karte")
    geo_df = stats["geo_all"]

    if len(geo_df) > 0 and HAS_FOLIUM:
        from folium.plugins import MarkerCluster

        m_all = folium.Map(location=HAMBURG_CENTER, zoom_start=11, tiles="OpenStreetMap")
        cluster = MarkerCluster().add_to(m_all)

        # Farbzuordnung pro Kunde
        kunden_colors = {}
        color_palette = ["green", "blue", "red", "orange", "purple", "darkgreen", "cadetblue", "darkred", "pink", "darkblue"]

        for _, row in geo_df.iterrows():
            kunde = row["kunde"]
            if kunde not in kunden_colors:
                kunden_colors[kunde] = color_palette[len(kunden_colors) % len(color_palette)]

            folium.Marker(
                [row["latitude"], row["longitude"]],
                popup=f"<b>{row['belegenheit']}</b><br>{row['kunde']}<br>{row['stadtteil'] or ''}",
                tooltip=f"{row['kunde']}: {row['belegenheit']}",
                icon=folium.Icon(color=kunden_colors[kunde], icon="leaf", prefix="fa")
            ).add_to(cluster)

        st_folium(m_all, width=None, height=550)
        st.caption(f"{len(geo_df)} Liegenschaften mit Koordinaten dargestellt")
    elif not HAS_FOLIUM:
        st.warning("Folium nicht installiert. `pip install folium streamlit-folium`")
    else:
        st.info("Keine Geo-Daten vorhanden.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4: ARBEITSPROTOKOLLE
# ═══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("## Arbeitsprotokolle — Dokumentation")

    proto_stats = load_protokoll_stats()

    # Metriken
    st.markdown(f"""
    <div class="metric-row">
        <div class="metric-card">
            <div class="metric-value">{proto_stats['today']}</div>
            <div class="metric-label">Heute</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{proto_stats['this_year']}</div>
            <div class="metric-label">Dieses Jahr</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{proto_stats['total']}</div>
            <div class="metric-label">Gesamt</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{proto_stats['workers']}</div>
            <div class="metric-label">Mitarbeiter</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Charts
    proto_col1, proto_col2 = st.columns(2)

    with proto_col1:
        if len(proto_stats["per_kunde"]) > 0:
            st.markdown("#### Erledigte Arbeiten pro Kunde")
            fig_pk = px.bar(
                proto_stats["per_kunde"],
                x="Anzahl", y="Kunde",
                orientation="h",
                color="Anzahl",
                color_continuous_scale="Greens"
            )
            fig_pk.update_layout(
                height=300, showlegend=False,
                yaxis=dict(autorange="reversed"),
                coloraxis_showscale=False,
                margin=dict(l=0, r=20, t=10, b=0)
            )
            st.plotly_chart(fig_pk, use_container_width=True)

    with proto_col2:
        if len(proto_stats["per_worker"]) > 0:
            st.markdown("#### Arbeiten pro Mitarbeiter")
            fig_pw = px.pie(
                proto_stats["per_worker"],
                values="Anzahl", names="Mitarbeiter",
                color_discrete_sequence=px.colors.qualitative.Set2,
                hole=0.4
            )
            fig_pw.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig_pw, use_container_width=True)

    if len(proto_stats["per_month"]) > 0:
        st.markdown("#### Arbeiten pro Monat")
        fig_pm = px.bar(
            proto_stats["per_month"],
            x="Monat", y="Anzahl",
            color="Anzahl",
            color_continuous_scale="Greens"
        )
        fig_pm.update_layout(
            height=300, showlegend=False,
            coloraxis_showscale=False,
            margin=dict(l=0, r=20, t=10, b=0)
        )
        st.plotly_chart(fig_pm, use_container_width=True)

    # Detaillierte Tabelle
    st.markdown("#### Alle Protokoll-Eintraege")
    proto_df = load_arbeitsprotokolle()

    if len(proto_df) > 0:
        # Filter
        filter_col1, filter_col2, filter_col3 = st.columns(3)
        with filter_col1:
            kunde_filter = st.selectbox(
                "Kunde filtern",
                options=["Alle"] + sorted(proto_df["kunde"].unique().tolist()),
                key="proto_kunde_filter"
            )
        with filter_col2:
            worker_filter = st.selectbox(
                "Mitarbeiter filtern",
                options=["Alle"] + sorted(proto_df["mitarbeiter"].unique().tolist()),
                key="proto_worker_filter"
            )
        with filter_col3:
            search_proto = st.text_input("Suche", placeholder="Aufgabe suchen...", key="proto_search")

        filtered_df = proto_df.copy()
        if kunde_filter != "Alle":
            filtered_df = filtered_df[filtered_df["kunde"] == kunde_filter]
        if worker_filter != "Alle":
            filtered_df = filtered_df[filtered_df["mitarbeiter"] == worker_filter]
        if search_proto:
            mask = filtered_df.astype(str).apply(
                lambda col: col.str.contains(search_proto, case=False, na=False)
            ).any(axis=1)
            filtered_df = filtered_df[mask]

        display_proto = filtered_df[["datum", "kunde", "belegenheit", "kategorie", "aufgabe", "mitarbeiter", "status", "notiz"]].copy()
        display_proto.columns = ["Datum", "Kunde", "Belegenheit", "Kategorie", "Aufgabe", "Mitarbeiter", "Status", "Notiz"]
        display_proto = display_proto.fillna("-")

        st.caption(f"{len(display_proto)} Eintraege")
        st.dataframe(display_proto, use_container_width=True, hide_index=True, height=400)

        # CSV Export
        csv_proto = display_proto.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Arbeitsprotokolle.csv herunterladen",
            data=csv_proto,
            file_name="arbeitsprotokolle.csv",
            mime="text/csv",
            key="proto_export"
        )
    else:
        st.info("Noch keine Arbeitsprotokolle vorhanden. Erfasse Arbeiten ueber die Mobile App.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3: DATENBANK
# ═══════════════════════════════════════════════════════════════════════════════

# Editierbare Spalten pro Tabelle (ohne id und berechnete Felder)
EDITABLE_COLUMNS = {
    "kunden": {
        "raw_query": "SELECT id, name, kurzname, kategorie, quelle FROM kunden ORDER BY name",
        "columns": ["name", "kurzname", "kategorie", "quelle"],
        "labels": {"name": "Name", "kurzname": "Kurzname", "kategorie": "Kategorie", "quelle": "Quelle"},
    },
    "liegenschaften": {
        "raw_query": """SELECT l.id, COALESCE(k.kurzname, k.name) as kunde, l.kunden_id,
                        l.belegenheit, l.ve_block_we, l.kostenstelle, l.stadtteil,
                        l.latitude, l.longitude, l.gemarkung, l.flurstueck, l.quelle
                        FROM liegenschaften l JOIN kunden k ON l.kunden_id = k.id
                        ORDER BY k.name, l.belegenheit""",
        "columns": ["belegenheit", "ve_block_we", "kostenstelle", "stadtteil", "latitude", "longitude", "gemarkung", "flurstueck", "quelle"],
        "labels": {"kunde": "Kunde", "belegenheit": "Belegenheit", "ve_block_we": "VE/Block/WE",
                   "kostenstelle": "Kostenstelle", "stadtteil": "Stadtteil", "latitude": "Lat",
                   "longitude": "Lon", "gemarkung": "Gemarkung", "flurstueck": "Flurstueck", "quelle": "Quelle"},
    },
    "leistungen": {
        "raw_query": """SELECT le.id, COALESCE(k.kurzname, k.name) as kunde, l.belegenheit,
                        le.liegenschaft_id, le.kategorie, le.aufgabe,
                        le.soll_frequenz, le.code, le.anmerkung, le.quelle
                        FROM leistungen le
                        JOIN liegenschaften l ON le.liegenschaft_id = l.id
                        JOIN kunden k ON l.kunden_id = k.id
                        ORDER BY k.name, l.belegenheit, le.kategorie""",
        "columns": ["kategorie", "aufgabe", "soll_frequenz", "code", "anmerkung", "quelle"],
        "labels": {"kunde": "Kunde", "belegenheit": "Belegenheit", "kategorie": "Kategorie",
                   "aufgabe": "Aufgabe", "soll_frequenz": "Soll-Frequenz", "code": "Code",
                   "anmerkung": "Anmerkung", "quelle": "Quelle"},
    },
    "kontakte": {
        "raw_query": """SELECT c.id, COALESCE(k.kurzname, k.name) as kunde, c.kunden_id,
                        c.name, c.telefon, c.email, c.rolle
                        FROM kontakte c JOIN kunden k ON c.kunden_id = k.id
                        ORDER BY k.name, c.name""",
        "columns": ["name", "telefon", "email", "rolle"],
        "labels": {"kunde": "Kunde", "name": "Name", "telefon": "Telefon", "email": "E-Mail", "rolle": "Rolle"},
    },
}

def load_raw_table(table_name):
    """Laedt rohe Tabellendaten fuer Bearbeitung."""
    conn = get_connection()
    cfg = EDITABLE_COLUMNS.get(table_name)
    if cfg:
        return pd.read_sql_query(cfg["raw_query"], conn)
    return pd.DataFrame()

def save_table_changes(table_name, original_df, edited_df):
    """Speichert Aenderungen zurueck in die DB. Gibt Liste der Aenderungen zurueck."""
    conn = get_connection()
    editable_cols = EDITABLE_COLUMNS[table_name]["columns"]
    changes = []

    for idx in edited_df.index:
        if idx >= len(original_df):
            continue
        row_id = original_df.loc[idx, "id"]
        for col in editable_cols:
            old_val = original_df.loc[idx, col] if col in original_df.columns else None
            new_val = edited_df.loc[idx, col] if col in edited_df.columns else None
            # Normalize None/NaN
            if pd.isna(old_val):
                old_val = None
            if pd.isna(new_val):
                new_val = None
            if str(old_val) != str(new_val):
                conn.execute(
                    f"UPDATE {table_name} SET {col} = ? WHERE id = ?",
                    (new_val, row_id)
                )
                changes.append(f"ID {row_id}: {col} '{old_val}' → '{new_val}'")
    if changes:
        conn.commit()
        # Cache leeren damit neue Daten geladen werden
        load_table.clear()
    return changes

def delete_row(table_name, row_id):
    """Loescht eine Zeile aus der Tabelle."""
    conn = get_connection()
    conn.execute(f"DELETE FROM {table_name} WHERE id = ?", (row_id,))
    conn.commit()
    load_table.clear()

with tab3:
    db_sub1, db_sub2 = st.tabs(["📝 Daten bearbeiten", "📋 Daten-Explorer"])

    # ─── Sub-Tab 1: Daten bearbeiten ─────────────────────────────────────────
    with db_sub1:
        st.markdown("## Daten bearbeiten")
        st.caption("Direkt in der Tabelle klicken und Werte aendern. Dann 'Aenderungen speichern' druecken.")

        edit_table = st.radio(
            "Tabelle waehlen",
            ["kunden", "liegenschaften", "leistungen", "kontakte"],
            horizontal=True,
            format_func=lambda x: {
                "kunden": "Kunden",
                "liegenschaften": "Liegenschaften",
                "leistungen": "Leistungen",
                "kontakte": "Kontakte",
            }[x],
            key="edit_table_choice"
        )

        cfg = EDITABLE_COLUMNS[edit_table]
        raw_df = load_raw_table(edit_table)

        if len(raw_df) == 0:
            st.info("Keine Daten vorhanden.")
        else:
            # Suchfeld fuer Filterung
            edit_search = st.text_input("🔍 Filtern", placeholder="Suchbegriff zum Filtern...", key="edit_search")
            if edit_search:
                mask = raw_df.astype(str).apply(lambda col: col.str.contains(edit_search, case=False, na=False)).any(axis=1)
                filtered_df = raw_df[mask].reset_index(drop=True)
                st.caption(f"{len(filtered_df)} Treffer")
            else:
                filtered_df = raw_df.copy()

            # Metriken
            mc1, mc2 = st.columns(2)
            mc1.metric("Zeilen", len(filtered_df))
            mc2.metric("Editierbare Spalten", len(cfg["columns"]))

            # Spalten-Konfiguration: id + nicht-editierbare Spalten disabled
            disabled_cols = [c for c in filtered_df.columns if c not in cfg["columns"]]
            column_config = {"id": st.column_config.NumberColumn("ID", disabled=True, width="small")}
            for col_name, label in cfg["labels"].items():
                if col_name in disabled_cols and col_name != "id":
                    column_config[col_name] = st.column_config.TextColumn(label, disabled=True)

            # Editierbarer Daten-Editor
            # Session-Key fuer Original-Daten
            session_key = f"original_{edit_table}"
            if session_key not in st.session_state or st.session_state.get(f"reload_{edit_table}", False):
                st.session_state[session_key] = filtered_df.copy()
                st.session_state[f"reload_{edit_table}"] = False

            edited_df = st.data_editor(
                filtered_df,
                use_container_width=True,
                hide_index=True,
                height=500,
                num_rows="fixed",
                disabled=disabled_cols,
                column_config=column_config,
                key=f"editor_{edit_table}"
            )

            # Speichern-Button
            col_save, col_reset = st.columns([1, 1])
            with col_save:
                if st.button("💾 Aenderungen speichern", type="primary", use_container_width=True, key="save_changes"):
                    original = st.session_state[session_key]
                    changes = save_table_changes(edit_table, original, edited_df)
                    if changes:
                        st.success(f"{len(changes)} Aenderung(en) gespeichert!")
                        for c in changes:
                            st.caption(f"  {c}")
                        st.session_state[f"reload_{edit_table}"] = True
                        st.rerun()
                    else:
                        st.info("Keine Aenderungen erkannt.")
            with col_reset:
                if st.button("🔄 Zuruecksetzen", use_container_width=True, key="reset_changes"):
                    st.session_state[f"reload_{edit_table}"] = True
                    st.rerun()

            st.divider()

            # Zeile loeschen
            with st.expander("🗑️ Zeile loeschen"):
                st.warning("Achtung: Geloeschte Daten koennen nicht wiederhergestellt werden!")
                del_id = st.number_input(f"ID der zu loeschenden Zeile ({edit_table})", min_value=1, step=1, key="del_id")
                if st.button(f"Zeile {int(del_id)} loeschen", type="secondary", key="del_row"):
                    try:
                        delete_row(edit_table, int(del_id))
                        st.success(f"Zeile {int(del_id)} aus {edit_table} geloescht.")
                        st.session_state[f"reload_{edit_table}"] = True
                        st.rerun()
                    except Exception as e:
                        st.error(f"Fehler: {e}")

    # ─── Sub-Tab 2: Daten-Explorer (readonly, wie vorher) ────────────────────
    with db_sub2:
        st.markdown("## Datenbank-Explorer")

        table_choice = st.radio(
            "Tabelle waehlen",
            ["kunden", "liegenschaften", "leistungen", "kontakte", "arbeitsprotokolle", "fotos"],
            horizontal=True,
            format_func=lambda x: {
                "kunden": "Kunden",
                "liegenschaften": "Liegenschaften",
                "leistungen": "Leistungen",
                "kontakte": "Kontakte",
                "arbeitsprotokolle": "Arbeitsprotokolle",
                "fotos": "Fotos"
            }[x],
            key="explorer_table"
        )

        table_df = load_table(table_choice)

        # Metriken
        st.markdown(f"""
        <div class="metric-row">
            <div class="metric-card">
                <div class="metric-value">{len(table_df)}</div>
                <div class="metric-label">Zeilen</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{len(table_df.columns)}</div>
                <div class="metric-label">Spalten</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Suchfeld
        search = st.text_input("🔍 Suche in Tabelle", placeholder="Suchbegriff eingeben...", key="explorer_search")
        if search:
            mask = table_df.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False)).any(axis=1)
            table_df = table_df[mask]
            st.caption(f"{len(table_df)} Treffer fuer '{search}'")

        # Tabelle (readonly)
        st.dataframe(table_df, use_container_width=True, hide_index=True, height=500)

        # Foto-Galerie anzeigen wenn Fotos-Tab aktiv
        if table_choice == "fotos" and len(table_df) > 0:
            st.markdown("#### Foto-Galerie — nach Liegenschaft")
            all_fotos = load_fotos()
            if len(all_fotos) > 0:
                grouped = all_fotos.groupby("belegenheit", dropna=False)
                for belegenheit, group_df in grouped:
                    label = belegenheit if belegenheit else "Ohne Zuordnung"
                    kunde = group_df.iloc[0].get("kunde", "")
                    st.markdown(f"##### 📍 {label}")
                    if kunde:
                        st.caption(f"Kunde: {kunde} — {len(group_df)} Fotos")
                    foto_cols = st.columns(4)
                    for idx, (_, row) in enumerate(group_df.iterrows()):
                        col = foto_cols[idx % 4]
                        foto_path = os.path.join(FOTO_DIR, row["dateipfad"]) if row["dateipfad"] else None
                        with col:
                            if foto_path and os.path.exists(foto_path):
                                st.image(foto_path, use_container_width=True)
                                st.caption(f"{row.get('mitarbeiter', '')} — {row['datum'][:10]}")
                            else:
                                st.warning(f"Nicht gefunden: {row['dateipfad']}")
                    st.divider()

        # CSV Export
        csv = table_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=f"📥 {table_choice}.csv herunterladen",
            data=csv,
            file_name=f"{table_choice}.csv",
            mime="text/csv",
            key="csv_download"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 5: MAIL-VERWALTUNG
# ═══════════════════════════════════════════════════════════════════════════════
with tab5:
    import requests

    BACKEND_URL = "http://localhost:8510/api"

    st.markdown("## ✉️ Mail-Verwaltung")
    st.caption("SMTP-Server konfigurieren, Vorlagen und Mitarbeiter verwalten, Mail-Historie einsehen")

    mail_tab_a, mail_tab_b, mail_tab_c, mail_tab_d, mail_tab_e = st.tabs([
        "⚙️ SMTP-Einstellungen", "📄 Vorlagen", "👷 Mitarbeiter", "📋 Mail-Historie", "📨 Test-Mail"
    ])

    # ── SMTP-Einstellungen ──
    with mail_tab_a:
        st.markdown("### Mailserver-Einstellungen")

        # ── 1. OAuth2 Status ──
        try:
            oauth_resp = requests.get(f"{BACKEND_URL}/mail/oauth/status", timeout=5)
            oauth_status = oauth_resp.json() if oauth_resp.ok else {"connected": False}
        except Exception:
            oauth_status = {"connected": False}

        if oauth_status.get("connected"):
            st.success(f"🔗 **Microsoft OAuth2 verbunden** — {oauth_status.get('user_name', '')} ({oauth_status.get('user_email', '')})")
            oc1, oc2, oc3 = st.columns(3)
            with oc1:
                st.metric("Status", "Verbunden")
            with oc2:
                st.metric("Token", "Gueltig" if not oauth_status.get("is_expired") else "Abgelaufen")
            with oc3:
                st.metric("Auto-Refresh", "Ja" if oauth_status.get("has_refresh_token") else "Nein")

            dc1, dc2 = st.columns(2)
            with dc1:
                if st.button("🔄 Token erneuern", use_container_width=True):
                    try:
                        ref_resp = requests.post(f"{BACKEND_URL}/mail/oauth/refresh", timeout=15)
                        ref_data = ref_resp.json()
                        if ref_data.get("status") == "success":
                            st.success("Token erfolgreich erneuert!")
                            st.rerun()
                        else:
                            st.error(ref_data.get("message", "Fehler"))
                    except Exception as e:
                        st.error(f"Fehler: {e}")
            with dc2:
                if st.button("🔌 Verbindung trennen", type="secondary", use_container_width=True):
                    try:
                        requests.post(f"{BACKEND_URL}/mail/oauth/disconnect", timeout=5)
                        st.success("OAuth-Verbindung getrennt.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Fehler: {e}")

            st.markdown("---")

        # ── 2. Provider-Auswahl (Quick Setup) ──
        st.markdown("#### Schnelleinrichtung — Provider waehlen")
        st.caption("Klicke auf einen Provider um die SMTP-Einstellungen automatisch auszufuellen")

        try:
            prov_resp = requests.get(f"{BACKEND_URL}/mail/providers", timeout=5)
            providers = prov_resp.json() if prov_resp.ok else {}
        except Exception:
            providers = {}

        if providers:
            # Provider Icons
            prov_icons = {
                "microsoft": "🟦",
                "google": "🟥",
                "mail": "📧",
                "test": "🧪"
            }

            # Separiere Test-Provider von normalen
            test_providers = {k: v for k, v in providers.items() if v.get("is_test")}
            normal_providers = {k: v for k, v in providers.items() if not v.get("is_test")}

            # Test-Provider oben hervorheben
            if test_providers:
                st.markdown("##### 🧪 Test-Modus (keine echten Mails)")
                for pkey, prov in test_providers.items():
                    col_t1, col_t2 = st.columns([3, 1])
                    with col_t1:
                        st.info(f"**{prov['name']}** — {prov.get('description', '')}")
                    with col_t2:
                        if st.button(f"🧪 {prov['name']} aktivieren", key=f"prov_{pkey}", use_container_width=True):
                            try:
                                resp = requests.post(f"{BACKEND_URL}/mail/provider/{pkey}", timeout=5)
                                if resp.ok:
                                    st.success(f"Test-Modus aktiv! Mails gehen an Mailtrap-Sandbox.")
                                    st.rerun()
                                else:
                                    st.error(resp.text)
                            except Exception as e:
                                st.error(f"Fehler: {e}")
                st.markdown("---")

            # Normale Provider
            st.markdown("##### 📧 E-Mail-Provider")
            cols = st.columns(3)
            norm_keys = list(normal_providers.keys())
            for i, pkey in enumerate(norm_keys):
                prov = normal_providers[pkey]
                icon = prov_icons.get(prov.get("icon", "mail"), "📧")
                with cols[i % 3]:
                    btn_label = f"{icon} {prov['name']}"
                    if st.button(btn_label, key=f"prov_{pkey}", use_container_width=True):
                        try:
                            resp = requests.post(f"{BACKEND_URL}/mail/provider/{pkey}", timeout=5)
                            if resp.ok:
                                st.success(f"{prov['name']} eingestellt! ({prov['smtp_host']}:{prov['smtp_port']})")
                                st.rerun()
                            else:
                                st.error(resp.text)
                        except Exception as e:
                            st.error(f"Fehler: {e}")
                    st.caption(prov.get("description", ""))

        # ── 3. Microsoft 365 Direkt-Anmeldung ──
        st.markdown("---")
        st.markdown("#### 🟦 Microsoft 365 / Outlook — Anmeldung")

        ms_method = st.radio(
            "Anmeldemethode waehlen:",
            ["E-Mail & Passwort (SMTP AUTH)", "E-Mail & App-Passwort (MFA-Konto)", "OAuth2 ohne Passwort (empfohlen)"],
            horizontal=True,
            key="ms_auth_method"
        )

        if ms_method in ["E-Mail & Passwort (SMTP AUTH)", "E-Mail & App-Passwort (MFA-Konto)"]:
            if ms_method == "E-Mail & Passwort (SMTP AUTH)":
                st.info(
                    "**Voraussetzung:** SMTP AUTH muss fuer dein Postfach aktiviert sein.  \n"
                    "Ein Microsoft 365 Admin muss das im [Admin Center](https://admin.microsoft.com) aktivieren:  \n"
                    "**Benutzer → Aktive Benutzer → Dein Konto → E-Mail → E-Mail-Apps verwalten → 'Authentifiziertes SMTP' aktivieren**"
                )
            else:
                st.info(
                    "**Fuer Konten mit MFA (Multi-Faktor-Authentifizierung):**  \n"
                    "Erstelle ein App-Passwort unter [mysignins.microsoft.com](https://mysignins.microsoft.com/security-info)  \n"
                    "**Sicherheitsinformationen → Methode hinzufuegen → App-Kennwort**"
                )

            with st.form("ms365_login_form", clear_on_submit=False):
                ms_col1, ms_col2 = st.columns(2)
                with ms_col1:
                    ms_email = st.text_input("E-Mail-Adresse", placeholder="vorname.nachname@firma.de", key="ms365_email")
                with ms_col2:
                    pw_label = "App-Passwort" if "App-Passwort" in ms_method else "Passwort"
                    ms_password = st.text_input(pw_label, type="password", key="ms365_password")

                ms_absender = st.text_input("Absender-Name (optional)", placeholder="z.B. Gartenpflege GmbH", key="ms365_absender")

                ms_submitted = st.form_submit_button("Anmelden & Verbindung testen", type="primary", use_container_width=True)

                if ms_submitted:
                    if not ms_email or not ms_password:
                        st.error("Bitte E-Mail und Passwort eingeben!")
                    else:
                        config_data = {
                            "smtp_host": "smtp.office365.com",
                            "smtp_port": 587,
                            "smtp_user": ms_email,
                            "smtp_pass": ms_password,
                            "smtp_from": ms_email,
                            "smtp_tls": True,
                            "absender_name": ms_absender if ms_absender else ms_email.split("@")[0]
                        }
                        try:
                            save_resp = requests.put(f"{BACKEND_URL}/mail/config", json=config_data, timeout=10)
                            if save_resp.ok:
                                with st.spinner("Teste Verbindung zu smtp.office365.com:587 ..."):
                                    test_resp = requests.post(f"{BACKEND_URL}/mail/test", timeout=30)
                                    if test_resp.ok:
                                        test_data = test_resp.json()
                                        if test_data.get("status") == "success":
                                            st.success(f"Verbindung erfolgreich! {test_data.get('message', '')}")
                                            st.balloons()
                                        else:
                                            # Detaillierte Fehlermeldung anzeigen
                                            error_type = test_data.get("error_type", "unknown")
                                            st.error(f"**{test_data.get('message', 'Verbindung fehlgeschlagen')}**")

                                            # Hilfe-Schritte anzeigen
                                            help_steps = test_data.get("help_steps", [])
                                            if help_steps:
                                                st.warning("**Loesung:**")
                                                for i, step in enumerate(help_steps, 1):
                                                    st.markdown(f"{i}. {step}")

                                            # Detail anzeigen
                                            if test_data.get("detail"):
                                                with st.expander("Technische Details"):
                                                    st.code(test_data["detail"])

                                            # Spezifische Empfehlung je nach Fehlertyp
                                            if error_type == "smtp_auth_disabled":
                                                st.markdown("---")
                                                st.markdown("##### SMTP AUTH aktivieren (Admin-Anleitung):")
                                                st.markdown("""
1. Oeffne das [Microsoft 365 Admin Center](https://admin.microsoft.com)
2. Gehe zu **Benutzer → Aktive Benutzer**
3. Waehle das betroffene Konto aus
4. Klicke auf **E-Mail** → **E-Mail-Apps verwalten**
5. Setze den Haken bei **Authentifiziertes SMTP**
6. Klicke **Aenderungen speichern**
7. Warte 2-5 Minuten und teste erneut

**PowerShell-Befehl (fuer Admins):**
```
Set-CASMailbox -Identity deine@email.de -SmtpClientAuthenticationDisabled $false
```
                                                """)
                                            elif error_type == "basic_auth_disabled":
                                                st.markdown("---")
                                                st.info("**Empfehlung:** Nutze die **OAuth2-Anmeldung** weiter unten — diese funktioniert auch mit Security Defaults.")
                                    else:
                                        st.error(f"Testfehler: {test_resp.text}")
                            else:
                                st.error(f"Fehler beim Speichern: {save_resp.text}")
                        except Exception as e:
                            st.error(f"Verbindungsfehler: {e}")

        # ── 4. OAuth2 Anmeldung ──
        if ms_method == "OAuth2 ohne Passwort (empfohlen)":
            st.success(
                "**OAuth2 ist die sicherste Methode.** Kein Passwort noetig!  \n"
                "Du wirst zu Microsoft weitergeleitet und meldest dich dort an.  \n"
                "Funktioniert auch mit MFA und Security Defaults."
            )

            if "oauth_flow" not in st.session_state:
                st.session_state.oauth_flow = None

            with st.expander("Erweitert: Eigene Azure App-ID"):
                custom_client = st.text_input(
                    "Azure Client-ID (optional)", value="",
                    help="Nur noetig bei eigenem Azure AD App-Registration.",
                    key="oauth_client_id"
                )
                custom_tenant = st.text_input(
                    "Tenant-ID", value="common",
                    help="'common' fuer alle Konten, oder deine Azure Tenant-ID.",
                    key="oauth_tenant_id"
                )

            if not st.session_state.oauth_flow:
                if st.button("Microsoft-Anmeldung starten", type="primary", use_container_width=True):
                    try:
                        params = {"tenant_id": custom_tenant if custom_tenant else "common"}
                        if custom_client:
                            params["client_id"] = custom_client
                        start_resp = requests.post(
                            f"{BACKEND_URL}/mail/oauth/microsoft/start", params=params, timeout=15
                        )
                        if start_resp.ok:
                            st.session_state.oauth_flow = start_resp.json()
                            st.rerun()
                        else:
                            st.error(f"Fehler: {start_resp.text}")
                    except Exception as e:
                        st.error(f"Verbindungsfehler: {e}")

            if st.session_state.oauth_flow:
                flow = st.session_state.oauth_flow
                login_url = flow.get("verification_uri_complete", flow["verification_uri"])

                st.markdown(f"""
                <div style="background: linear-gradient(135deg, #1e3a5f, #2563eb); border-radius: 16px;
                            padding: 28px; text-align: center; margin: 16px 0;">
                    <p style="color: #93c5fd; font-size: 15px; margin-bottom: 16px;">
                        Schritt 1: Klicke auf den Button und melde dich bei Microsoft an
                    </p>
                    <a href="{login_url}" target="_blank"
                       style="display: inline-block; background: white; color: #1e3a5f;
                              font-size: 20px; font-weight: 700; padding: 16px 48px;
                              border-radius: 12px; text-decoration: none;
                              box-shadow: 0 4px 16px rgba(0,0,0,0.3);">
                        Bei Microsoft anmelden
                    </a>
                    <p style="color: #93c5fd; font-size: 13px; margin-top: 20px;">
                        Falls der Code nicht automatisch erscheint, gib diesen Code ein:
                    </p>
                    <p style="color: white; font-size: 36px; font-weight: 800; letter-spacing: 8px;
                              font-family: 'Courier New', monospace; margin: 8px 0;">
                        {flow['user_code']}
                    </p>
                </div>
                """, unsafe_allow_html=True)

                st.markdown("**Schritt 2:** Nachdem du dich angemeldet hast, klicke auf 'Anmeldung pruefen':")

                oc1, oc2, oc3 = st.columns(3)
                with oc1:
                    if st.button("Anmeldung pruefen", type="primary", use_container_width=True):
                        try:
                            poll_resp = requests.post(f"{BACKEND_URL}/mail/oauth/microsoft/poll/{flow['flow_id']}", timeout=30)
                            if poll_resp.ok:
                                pd2 = poll_resp.json()
                                if pd2.get("status") == "success":
                                    st.session_state.oauth_flow = None
                                    st.success(f"Erfolgreich verbunden! {pd2.get('message', '')}")
                                    st.balloons()
                                    import time; time.sleep(2); st.rerun()
                                elif pd2.get("status") == "expired":
                                    st.session_state.oauth_flow = None
                                    st.error("Abgelaufen. Bitte erneut starten."); st.rerun()
                                elif pd2.get("status") == "error":
                                    st.error(pd2.get("message", "Fehler bei der Anmeldung"))
                                else:
                                    st.info("Warte auf Anmeldung... Melde dich im geoeffneten Fenster bei Microsoft an, dann klicke erneut.")
                        except Exception as e:
                            st.error(f"Fehler: {e}")
                with oc2:
                    st.link_button("Login-Seite nochmal oeffnen", login_url, use_container_width=True)
                with oc3:
                    if st.button("Abbrechen", use_container_width=True):
                        st.session_state.oauth_flow = None; st.rerun()

        st.markdown("---")

        # ── 4. Manuelle SMTP-Konfiguration ──
        st.markdown("#### Manuelle SMTP-Konfiguration")
        st.caption("Diese Einstellungen werden automatisch ausgefuellt wenn du einen Provider waehlst oder dich per OAuth2 anmeldest")

        # Aktuelle Config laden
        try:
            cfg_resp = requests.get(f"{BACKEND_URL}/mail/config", timeout=5)
            cfg = cfg_resp.json() if cfg_resp.ok else {}
        except Exception:
            cfg = {}
            st.error("Backend nicht erreichbar (Port 8510). Bitte Backend starten.")

        if cfg:
            # Auth-Methode anzeigen
            if oauth_status.get("connected"):
                st.info("🔐 Authentifizierung: **OAuth2** (Passwort wird nicht benoetigt)")

            with st.form("smtp_form"):
                col1, col2 = st.columns([3, 1])
                with col1:
                    smtp_host = st.text_input("SMTP-Server", value=cfg.get("smtp_host", "smtp.gmail.com"))
                with col2:
                    smtp_port = st.number_input("Port", value=cfg.get("smtp_port", 587), min_value=1, max_value=65535)

                col3, col4 = st.columns(2)
                with col3:
                    smtp_user = st.text_input("Benutzername / E-Mail", value=cfg.get("smtp_user", ""))
                with col4:
                    if not oauth_status.get("connected"):
                        smtp_pass = st.text_input(
                            "Passwort",
                            type="password",
                            value="",
                            placeholder="••••••••" if cfg.get("smtp_pass_set") else "Passwort eingeben",
                            help="Leer lassen um aktuelles Passwort beizubehalten" if cfg.get("smtp_pass_set") else ""
                        )
                    else:
                        smtp_pass = ""
                        st.text_input("Passwort", value="Nicht noetig (OAuth2)", disabled=True)

                smtp_from = st.text_input("Absender-Adresse (FROM)", value=cfg.get("smtp_from", ""))
                absender_name = st.text_input("Absender-Name", value=cfg.get("absender_name", "Gartenpflege-Team"))

                st.markdown("---")
                st.markdown("**Firmen-Informationen** (erscheinen in der Signatur)")
                fc1, fc2 = st.columns(2)
                with fc1:
                    firmenname = st.text_input("Firmenname", value=cfg.get("firmenname", ""))
                    firmen_telefon = st.text_input("Telefon", value=cfg.get("firmen_telefon", ""))
                with fc2:
                    firmen_website = st.text_input("Website", value=cfg.get("firmen_website", ""))

                st.markdown("---")
                signatur = st.text_area("Standard-Signatur", value=cfg.get("signatur", "Mit freundlichen Gruessen"), height=80)

                st.markdown("**Standard CC/BCC** (wird automatisch bei jeder Mail hinzugefuegt)")
                cc1, cc2 = st.columns(2)
                with cc1:
                    default_cc = st.text_input("Standard-CC", value=cfg.get("default_cc", ""),
                                              placeholder="chef@firma.de, buero@firma.de")
                with cc2:
                    default_bcc = st.text_input("Standard-BCC", value=cfg.get("default_bcc", ""),
                                               placeholder="archiv@firma.de")

                smtp_tls = st.checkbox("TLS/STARTTLS verwenden", value=bool(cfg.get("smtp_tls", 1)))

                submitted = st.form_submit_button("💾 Speichern", type="primary", use_container_width=True)

                if submitted:
                    payload = {
                        "smtp_host": smtp_host,
                        "smtp_port": smtp_port,
                        "smtp_user": smtp_user,
                        "smtp_pass": smtp_pass,
                        "smtp_from": smtp_from,
                        "smtp_tls": 1 if smtp_tls else 0,
                        "absender_name": absender_name,
                        "signatur": signatur,
                        "default_cc": default_cc,
                        "default_bcc": default_bcc,
                        "firmenname": firmenname,
                        "firmen_telefon": firmen_telefon,
                        "firmen_website": firmen_website
                    }
                    try:
                        resp = requests.put(f"{BACKEND_URL}/mail/config", json=payload, timeout=5)
                        if resp.ok:
                            st.success("SMTP-Konfiguration gespeichert!")
                            st.rerun()
                        else:
                            st.error(f"Fehler: {resp.text}")
                    except Exception as e:
                        st.error(f"Verbindungsfehler: {e}")

            # Verbindung testen
            if st.button("⚡ Verbindung testen", use_container_width=True):
                try:
                    test_resp = requests.post(f"{BACKEND_URL}/mail/test", timeout=15)
                    result = test_resp.json()
                    if result.get("status") == "success":
                        st.success(f"✅ {result['message']}")
                    else:
                        st.error(f"❌ {result.get('message', 'Unbekannter Fehler')}")
                except Exception as e:
                    st.error(f"Verbindungsfehler: {e}")

    # ── Vorlagen ──
    with mail_tab_b:
        st.markdown("### Mail-Vorlagen")

        # Vorlagen laden
        try:
            vorlagen_resp = requests.get(f"{BACKEND_URL}/mail/vorlagen", timeout=5)
            vorlagen = vorlagen_resp.json() if vorlagen_resp.ok else []
        except Exception:
            vorlagen = []
            st.error("Backend nicht erreichbar.")

        st.markdown("""
        <div style="background: rgba(59,130,246,0.08); border: 1px solid rgba(59,130,246,0.2);
                    border-radius: 10px; padding: 12px 16px; margin-bottom: 16px; font-size: 0.85rem;">
            <strong>Platzhalter:</strong>
            <code>{empfaenger_name}</code> <code>{kunde_name}</code> <code>{belegenheit}</code>
            <code>{adresse}</code> <code>{stadtteil}</code> <code>{arbeiten_liste}</code>
            <code>{mitarbeiter}</code> <code>{signatur}</code> <code>{datum}</code>
        </div>
        """, unsafe_allow_html=True)

        # Vorlagen-Liste
        if vorlagen:
            for v in vorlagen:
                with st.expander(
                    f"{'⭐ ' if v.get('ist_standard') else ''}{v['name']} — {v.get('kategorie', 'Allgemein')}",
                    expanded=False
                ):
                    with st.form(f"vorlage_form_{v['id']}"):
                        v_name = st.text_input("Name", value=v["name"], key=f"vn_{v['id']}")
                        v_betreff = st.text_input("Betreff", value=v["betreff"], key=f"vb_{v['id']}")
                        v_body = st.text_area("Text", value=v["text_body"], height=250, key=f"vt_{v['id']}")

                        vc1, vc2 = st.columns(2)
                        with vc1:
                            v_kat = st.text_input("Kategorie", value=v.get("kategorie", "Allgemein"), key=f"vk_{v['id']}")
                        with vc2:
                            v_std = st.checkbox("Standard-Vorlage", value=bool(v.get("ist_standard")), key=f"vs_{v['id']}")

                        bcol1, bcol2 = st.columns(2)
                        with bcol1:
                            save_v = st.form_submit_button("💾 Speichern", type="primary", use_container_width=True)
                        with bcol2:
                            del_v = st.form_submit_button("🗑️ Loeschen", use_container_width=True)

                        if save_v:
                            payload = {
                                "name": v_name, "betreff": v_betreff,
                                "text_body": v_body, "kategorie": v_kat,
                                "ist_standard": 1 if v_std else 0
                            }
                            try:
                                resp = requests.put(f"{BACKEND_URL}/mail/vorlagen/{v['id']}", json=payload, timeout=5)
                                if resp.ok:
                                    st.success(f"Vorlage '{v_name}' gespeichert!")
                                    st.rerun()
                                else:
                                    st.error(f"Fehler: {resp.text}")
                            except Exception as e:
                                st.error(f"Fehler: {e}")

                        if del_v:
                            try:
                                resp = requests.delete(f"{BACKEND_URL}/mail/vorlagen/{v['id']}", timeout=5)
                                if resp.ok:
                                    st.success(f"Vorlage '{v['name']}' geloescht!")
                                    st.rerun()
                                else:
                                    st.error(f"Fehler: {resp.text}")
                            except Exception as e:
                                st.error(f"Fehler: {e}")
        else:
            st.info("Keine Vorlagen vorhanden.")

        # Neue Vorlage erstellen
        st.markdown("---")
        st.markdown("#### Neue Vorlage erstellen")
        with st.form("new_vorlage_form"):
            new_name = st.text_input("Name", placeholder="z.B. Winterdienst-Ankuendigung")
            new_betreff = st.text_input("Betreff", placeholder="z.B. Winterdienst - {belegenheit}")
            new_body = st.text_area(
                "Text",
                height=200,
                placeholder="Sehr geehrte/r {empfaenger_name},\n\n..."
            )
            nc1, nc2 = st.columns(2)
            with nc1:
                new_kat = st.text_input("Kategorie", value="Allgemein")
            with nc2:
                new_std = st.checkbox("Als Standard setzen")

            create_btn = st.form_submit_button("➕ Vorlage erstellen", type="primary", use_container_width=True)

            if create_btn:
                if not new_name or not new_betreff or not new_body:
                    st.warning("Bitte Name, Betreff und Text ausfuellen.")
                else:
                    payload = {
                        "name": new_name, "betreff": new_betreff,
                        "text_body": new_body, "kategorie": new_kat,
                        "ist_standard": 1 if new_std else 0
                    }
                    try:
                        resp = requests.post(f"{BACKEND_URL}/mail/vorlagen", json=payload, timeout=5)
                        if resp.ok:
                            st.success(f"Vorlage '{new_name}' erstellt!")
                            st.rerun()
                        else:
                            st.error(f"Fehler: {resp.text}")
                    except Exception as e:
                        st.error(f"Fehler: {e}")

    # ── Mitarbeiter-Verwaltung ──
    with mail_tab_c:
        st.markdown("### Mitarbeiter-Profile")
        st.caption("Individuelle Signaturen und E-Mail-Adressen pro Mitarbeiter")

        try:
            ma_resp = requests.get(f"{BACKEND_URL}/mitarbeiter/all", timeout=5)
            mitarbeiter_list = ma_resp.json() if ma_resp.ok else []
        except Exception:
            mitarbeiter_list = []
            st.error("Backend nicht erreichbar.")

        if mitarbeiter_list:
            for ma in mitarbeiter_list:
                aktiv_icon = "🟢" if ma.get("ist_aktiv") else "🔴"
                with st.expander(f"{aktiv_icon} {ma['name']}", expanded=False):
                    with st.form(f"ma_form_{ma['id']}"):
                        ma_name = st.text_input("Name", value=ma["name"], key=f"man_{ma['id']}")
                        mc1, mc2 = st.columns(2)
                        with mc1:
                            ma_email = st.text_input("E-Mail (Reply-To)", value=ma.get("email", ""), key=f"mae_{ma['id']}")
                        with mc2:
                            ma_tel = st.text_input("Telefon", value=ma.get("telefon", ""), key=f"mat_{ma['id']}")
                        ma_sig = st.text_area("Persoenliche Signatur",
                                             value=ma.get("signatur", ""),
                                             height=100, key=f"mas_{ma['id']}",
                                             placeholder="Leer = Standard-Signatur wird verwendet")
                        ma_aktiv = st.checkbox("Aktiv", value=bool(ma.get("ist_aktiv", 1)), key=f"maa_{ma['id']}")

                        bcol1, bcol2 = st.columns(2)
                        with bcol1:
                            save_ma = st.form_submit_button("💾 Speichern", type="primary", use_container_width=True)
                        with bcol2:
                            del_ma = st.form_submit_button("🗑️ Loeschen", use_container_width=True)

                        if save_ma:
                            payload = {"name": ma_name, "email": ma_email, "telefon": ma_tel,
                                       "signatur": ma_sig, "ist_aktiv": 1 if ma_aktiv else 0}
                            try:
                                resp = requests.put(f"{BACKEND_URL}/mitarbeiter/{ma['id']}", json=payload, timeout=5)
                                if resp.ok:
                                    st.success(f"Mitarbeiter '{ma_name}' gespeichert!")
                                    st.rerun()
                            except Exception as e:
                                st.error(f"Fehler: {e}")

                        if del_ma:
                            try:
                                resp = requests.delete(f"{BACKEND_URL}/mitarbeiter/{ma['id']}", timeout=5)
                                if resp.ok:
                                    st.success(f"Mitarbeiter '{ma['name']}' geloescht!")
                                    st.rerun()
                            except Exception as e:
                                st.error(f"Fehler: {e}")

        st.markdown("---")
        st.markdown("#### Neuen Mitarbeiter anlegen")
        with st.form("new_ma_form"):
            new_ma_name = st.text_input("Name", placeholder="z.B. Max Mustermann")
            nmc1, nmc2 = st.columns(2)
            with nmc1:
                new_ma_email = st.text_input("E-Mail", placeholder="max@firma.de")
            with nmc2:
                new_ma_tel = st.text_input("Telefon", placeholder="0171-1234567")
            new_ma_sig = st.text_area("Signatur", height=80, placeholder="Individuelle Signatur...")

            if st.form_submit_button("➕ Mitarbeiter anlegen", type="primary", use_container_width=True):
                if not new_ma_name:
                    st.warning("Bitte Name eingeben.")
                else:
                    payload = {"name": new_ma_name, "email": new_ma_email,
                               "telefon": new_ma_tel, "signatur": new_ma_sig}
                    try:
                        resp = requests.post(f"{BACKEND_URL}/mitarbeiter", json=payload, timeout=5)
                        if resp.ok:
                            st.success(f"Mitarbeiter '{new_ma_name}' angelegt!")
                            st.rerun()
                        else:
                            st.error(resp.json().get("detail", "Fehler"))
                    except Exception as e:
                        st.error(f"Fehler: {e}")

    # ── Mail-Historie ──
    with mail_tab_d:
        st.markdown("### Mail-Historie")
        st.caption("Alle gesendeten und vorgeschauten Mails")

        try:
            hist_resp = requests.get(f"{BACKEND_URL}/mail/historie?limit=200", timeout=5)
            historie = hist_resp.json() if hist_resp.ok else []
        except Exception:
            historie = []
            st.error("Backend nicht erreichbar.")

        if historie:
            # Metriken
            gesendet = sum(1 for h in historie if h.get("status") == "gesendet")
            vorschau = sum(1 for h in historie if h.get("status") == "vorschau")
            fehler = sum(1 for h in historie if "fehler" in (h.get("status") or ""))

            hcol1, hcol2, hcol3, hcol4 = st.columns(4)
            hcol1.metric("Gesamt", len(historie))
            hcol2.metric("Gesendet", gesendet)
            hcol3.metric("Vorschau", vorschau)
            hcol4.metric("Fehler", fehler)

            # Filter
            hf1, hf2 = st.columns(2)
            with hf1:
                status_filter = st.selectbox("Status", ["Alle", "gesendet", "vorschau", "fehler"], key="hist_status")
            with hf2:
                search_hist = st.text_input("Suche", placeholder="Kunde, Adresse...", key="hist_search")

            filtered_hist = historie
            if status_filter != "Alle":
                filtered_hist = [h for h in filtered_hist if status_filter in (h.get("status") or "")]
            if search_hist:
                s = search_hist.lower()
                filtered_hist = [h for h in filtered_hist if
                                s in (h.get("kunde_name") or "").lower() or
                                s in (h.get("belegenheit") or "").lower() or
                                s in (h.get("empfaenger") or "").lower() or
                                s in (h.get("betreff") or "").lower()]

            for h in filtered_hist:
                status_icon = {"gesendet": "✅", "vorschau": "👁️"}.get(h.get("status", ""), "❌")
                with st.expander(
                    f"{status_icon} {h.get('datum', '')[:16]} — {h.get('betreff', '')} → {h.get('empfaenger', '')}",
                    expanded=False
                ):
                    st.markdown(f"""
                    | | |
                    |---|---|
                    | **An** | {h.get('empfaenger', '')} |
                    | **CC** | {h.get('cc', '') or '-'} |
                    | **BCC** | {h.get('bcc', '') or '-'} |
                    | **Betreff** | {h.get('betreff', '')} |
                    | **Kunde** | {h.get('kunde_name', '')} |
                    | **Belegenheit** | {h.get('belegenheit', '')} |
                    | **Mitarbeiter** | {h.get('mitarbeiter', '')} |
                    | **Vorlage** | {h.get('vorlage_name', '') or '-'} |
                    | **Arbeiten** | {h.get('arbeiten', '')} |
                    | **Anhaenge** | {h.get('anhaenge', '') or '-'} |
                    | **Status** | {h.get('status', '')} |
                    """)
                    if h.get("text_body"):
                        st.text_area("Mail-Text", value=h["text_body"], height=200,
                                    disabled=True, key=f"hbody_{h['id']}")
        else:
            st.info("Noch keine Mails gesendet.")

    # ── Test-Mail ──
    with mail_tab_e:
        st.markdown("### Test-Mail senden")
        st.caption("Sende eine Test-Mail um die Konfiguration zu pruefen.")

        with st.form("test_mail_form"):
            test_email = st.text_input("Empfaenger E-Mail", placeholder="deine@email.de")
            test_name = st.text_input("Empfaenger Name", value="Test-Empfaenger")
            test_arbeiten = st.multiselect(
                "Arbeiten",
                ["Gehoelzschnitt", "Heckenschnitt", "Rasenmaehen", "Laub", "Krauten"],
                default=["Rasenmaehen", "Heckenschnitt"]
            )

            send_test = st.form_submit_button("📨 Test-Mail senden", type="primary", use_container_width=True)

            if send_test:
                if not test_email:
                    st.warning("Bitte eine E-Mail-Adresse eingeben.")
                else:
                    payload = {
                        "kunde_name": "Test-Kunde",
                        "belegenheit": "Musterstrasse 1-3",
                        "stadtteil": "Hamburg",
                        "empfaenger_email": test_email,
                        "empfaenger_name": test_name,
                        "arbeiten": test_arbeiten,
                        "mitarbeiter": "Test-Mitarbeiter"
                    }
                    try:
                        resp = requests.post(f"{BACKEND_URL}/send_mail", json=payload, timeout=15)
                        result = resp.json()
                        if result.get("status") == "sent":
                            st.success(f"✅ {result['message']}")
                        elif result.get("status") == "preview":
                            st.info("SMTP nicht konfiguriert. Vorschau:")
                            st.code(result.get("email_body", ""), language=None)
                            st.caption(f"An: {result.get('to')} | Betreff: {result.get('subject')}")
                        else:
                            st.error(result.get("detail", "Unbekannter Fehler"))
                    except Exception as e:
                        st.error(f"Fehler: {e}")

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 6: BACKUP-VERWALTUNG
# ═══════════════════════════════════════════════════════════════════════════════
with tab6:
    st.header("Backup-Verwaltung")
    st.caption("Datenbank und Fotos sichern, wiederherstellen und verwalten")

    bk_tab1, bk_tab2, bk_tab3 = st.tabs(["💾 Backup erstellen", "📋 Backups verwalten", "📊 DB-Status"])

    with bk_tab1:
        st.subheader("Neues Backup erstellen")
        st.info("Backups werden waehrend des laufenden Betriebs erstellt (Hot-Backup). Kein Neustart noetig.")

        bk_col1, bk_col2 = st.columns(2)
        with bk_col1:
            bk_include_photos = st.checkbox("Fotos mitsichern", value=True,
                help="Alle Fotos aus uploads/fotos/ werden ins Backup aufgenommen")
        with bk_col2:
            bk_note = st.text_input("Notiz (optional)", placeholder="z.B. Vor dem Update...")

        if st.button("Backup jetzt erstellen", type="primary", use_container_width=True):
            with st.spinner("Backup wird erstellt..."):
                try:
                    resp = requests.post(
                        f"{BACKEND_URL}/backup/create",
                        params={"include_photos": bk_include_photos, "note": bk_note},
                        timeout=120
                    )
                    if resp.ok:
                        result = resp.json()
                        backup = result.get("backup", {})
                        st.success("Backup erfolgreich erstellt!")
                        col_a, col_b, col_c = st.columns(3)
                        col_a.metric("Datei", backup.get("filename", ""))
                        col_b.metric("Groesse", f"{backup.get('size_mb', 0)} MB")
                        col_c.metric("Integritaet", backup.get("integrity", "?"))
                    else:
                        st.error(f"Fehler: {resp.text}")
                except Exception as ex:
                    st.error(f"Backup-Fehler: {ex}")

    with bk_tab2:
        st.subheader("Vorhandene Backups")
        try:
            resp = requests.get(f"{BACKEND_URL}/backup/list", timeout=10)
            if resp.ok:
                backups_list = resp.json()
                if not backups_list:
                    st.info("Noch keine Backups vorhanden.")
                else:
                    st.metric("Anzahl Backups", len(backups_list))
                    for idx, bk in enumerate(backups_list):
                        with st.expander(f"{bk['filename']} - {bk.get('size_mb', 0)} MB", expanded=(idx == 0)):
                            bc1, bc2, bc3, bc4 = st.columns(4)
                            bc1.write(f"**Datum:** {bk.get('timestamp', '?')[:19]}")
                            bc2.write(f"**Groesse:** {bk.get('size_mb', 0)} MB")
                            bc3.write(f"**Fotos:** {bk.get('foto_count', 0)}")
                            bc4.write(f"**Notiz:** {bk.get('note', '-')}")

                            bb1, bb2, bb3 = st.columns(3)
                            with bb1:
                                if st.button("Pruefen", key=f"verify_{idx}", use_container_width=True):
                                    vr = requests.get(f"{BACKEND_URL}/backup/verify/{bk['filename']}", timeout=60)
                                    if vr.ok and vr.json().get("db_integrity") == "ok":
                                        st.success("Backup ist intakt!")
                                    else:
                                        st.warning("Backup hat Probleme!")
                            with bb2:
                                if st.button("Wiederherstellen", key=f"restore_{idx}", use_container_width=True):
                                    st.warning("Ueberschreibt aktuelle Daten! Sicherheitsbackup wird automatisch erstellt.")
                            with bb3:
                                del_key = f"confirm_del_{idx}"
                                if del_key not in st.session_state:
                                    st.session_state[del_key] = False
                                if st.session_state[del_key]:
                                    st.warning("Wirklich loeschen?")
                                    c1, c2 = st.columns(2)
                                    with c1:
                                        if st.button("Ja", key=f"yes_del_{idx}", use_container_width=True):
                                            requests.delete(f"{BACKEND_URL}/backup/{bk['filename']}", timeout=10)
                                            st.session_state[del_key] = False
                                            st.rerun()
                                    with c2:
                                        if st.button("Nein", key=f"no_del_{idx}", use_container_width=True):
                                            st.session_state[del_key] = False
                                            st.rerun()
                                else:
                                    if st.button("Loeschen", key=f"del_{idx}", use_container_width=True):
                                        st.session_state[del_key] = True
                                        st.rerun()
            else:
                st.error("Backend nicht erreichbar")
        except Exception as ex:
            st.error(f"Fehler: {ex}")

    with bk_tab3:
        st.subheader("Datenbank-Status")
        try:
            resp = requests.get(f"{BACKEND_URL}/backup/db-stats", timeout=10)
            if resp.ok:
                stats = resp.json()
                cs1, cs2, cs3 = st.columns(3)
                cs1.metric("DB-Groesse", f"{stats.get('_db_size_mb', 0)} MB")
                cs2.metric("Foto-Dateien", stats.get("_foto_files", 0))
                cs3.metric("Foto-Groesse", f"{stats.get('_foto_size_mb', 0)} MB")
                st.markdown("#### Tabellen")
                table_stats = {k: v for k, v in stats.items() if not k.startswith("_")}
                if table_stats:
                    df_stats = pd.DataFrame(list(table_stats.items()), columns=["Tabelle", "Eintraege"])
                    df_stats = df_stats.sort_values("Eintraege", ascending=False).reset_index(drop=True)
                    st.dataframe(df_stats, use_container_width=True, hide_index=True)
        except Exception as ex:
            st.error(f"Fehler: {ex}")
