"""
Production-Readiness Tests gegen die echte Master.db.
Diese Tests pruefen die tatsaechlichen Daten auf Vollstaendigkeit und Qualitaet.
Wird nur ausgefuehrt wenn Master.db existiert (skip bei CI).
"""
import os
import sqlite3
import pytest

MASTER_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Master.db")

pytestmark = pytest.mark.skipif(
    not os.path.exists(MASTER_DB),
    reason="Master.db nicht vorhanden"
)


@pytest.fixture
def prod_db():
    conn = sqlite3.connect(MASTER_DB)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


class TestProductionData:
    """Prueft die echten Produktionsdaten."""

    def test_has_customers(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT COUNT(*) FROM kunden")
        count = cursor.fetchone()[0]
        assert count >= 3, f"Nur {count} Kunden - mindestens 3 erwartet"

    def test_has_properties(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT COUNT(*) FROM liegenschaften")
        count = cursor.fetchone()[0]
        assert count >= 5, f"Nur {count} Liegenschaften - mindestens 5 erwartet"

    def test_has_services(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT COUNT(*) FROM leistungen")
        count = cursor.fetchone()[0]
        assert count >= 10, f"Nur {count} Leistungen - mindestens 10 erwartet"

    def test_properties_have_coordinates(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT COUNT(*) FROM liegenschaften WHERE latitude IS NOT NULL")
        with_coords = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM liegenschaften")
        total = cursor.fetchone()[0]
        ratio = with_coords / total if total > 0 else 0
        assert ratio >= 0.8, f"Nur {ratio*100:.0f}% der Liegenschaften haben Koordinaten (mind. 80% erwartet)"

    def test_no_orphaned_leistungen(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM leistungen le
            LEFT JOIN liegenschaften l ON l.id = le.liegenschaft_id
            WHERE l.id IS NULL
        """)
        orphans = cursor.fetchone()[0]
        assert orphans == 0, f"{orphans} verwaiste Leistungen ohne Liegenschaft"

    def test_no_orphaned_liegenschaften(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM liegenschaften l
            LEFT JOIN kunden k ON k.id = l.kunden_id
            WHERE k.id IS NULL
        """)
        orphans = cursor.fetchone()[0]
        assert orphans == 0, f"{orphans} verwaiste Liegenschaften ohne Kunden"

    def test_mail_tables_exist(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cursor.fetchall()]
        for t in ["mail_config", "mail_vorlagen", "mail_historie", "mitarbeiter_profile"]:
            assert t in tables, f"Mail-Tabelle '{t}' fehlt in Master.db"

    def test_has_mail_vorlagen(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT COUNT(*) FROM mail_vorlagen")
        count = cursor.fetchone()[0]
        assert count >= 1, "Keine Mail-Vorlagen vorhanden"

    def test_coordinates_in_hamburg(self, prod_db):
        """Alle Koordinaten muessen im Raum Hamburg liegen."""
        cursor = prod_db.cursor()
        cursor.execute("""
            SELECT belegenheit, latitude, longitude FROM liegenschaften
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        """)
        out_of_range = []
        for row in cursor.fetchall():
            lat, lng = row["latitude"], row["longitude"]
            if not (53.0 <= lat <= 54.0 and 9.5 <= lng <= 10.5):
                out_of_range.append(f"{row['belegenheit']} ({lat}, {lng})")
        assert len(out_of_range) == 0, f"Koordinaten ausserhalb Hamburg: {out_of_range}"

    def test_kunden_have_liegenschaften(self, prod_db):
        """Jeder Kunde sollte mindestens eine Liegenschaft haben."""
        cursor = prod_db.cursor()
        cursor.execute("""
            SELECT k.name, COUNT(l.id) as cnt FROM kunden k
            LEFT JOIN liegenschaften l ON l.kunden_id = k.id
            GROUP BY k.id
            HAVING cnt = 0
        """)
        empty = [r["name"] for r in cursor.fetchall()]
        if empty:
            pytest.warn(UserWarning(f"Kunden ohne Liegenschaften: {empty}"))

    def test_leistungen_have_kategorie(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM leistungen
            WHERE kategorie IS NULL OR kategorie = ''
        """)
        missing = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM leistungen")
        total = cursor.fetchone()[0]
        ratio = 1 - (missing / total) if total > 0 else 1
        assert ratio >= 0.9, f"Nur {ratio*100:.0f}% der Leistungen haben eine Kategorie"


class TestProductionSchema:
    """Prueft ob das Schema der Master.db alle benoetigten Spalten hat."""

    def test_fotos_table_columns(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("PRAGMA table_info(fotos)")
        cols = [r[1] for r in cursor.fetchall()]
        for c in ["liegenschaft_id", "dateiname", "dateipfad", "datum"]:
            assert c in cols, f"Spalte '{c}' fehlt in fotos"

    def test_arbeitsprotokolle_columns(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("PRAGMA table_info(arbeitsprotokolle)")
        cols = [r[1] for r in cursor.fetchall()]
        for c in ["liegenschaft_id", "leistung_id", "mitarbeiter", "datum", "status"]:
            assert c in cols, f"Spalte '{c}' fehlt in arbeitsprotokolle"

    def test_mail_oauth_table(self, prod_db):
        cursor = prod_db.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='mail_oauth'")
        assert cursor.fetchone(), "mail_oauth Tabelle fehlt - OAuth2 nicht moeglich"
