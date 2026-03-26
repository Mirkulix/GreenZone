"""
Tests fuer Datenbankintegritaet und Schema-Validierung.
Prueft: Tabellen, Relationen, Constraints, Datenqualitaet.
"""
import sqlite3
import pytest


class TestDatabaseSchema:
    """Prueft ob alle erforderlichen Tabellen und Spalten existieren."""

    REQUIRED_TABLES = [
        "kunden", "liegenschaften", "leistungen", "arbeitsprotokolle",
        "kontakte", "fotos", "mail_config", "mail_vorlagen",
        "mail_historie", "mitarbeiter_profile", "mail_oauth"
    ]

    def test_all_tables_exist(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        for table in self.REQUIRED_TABLES:
            assert table in tables, f"Tabelle '{table}' fehlt!"

    def test_kunden_columns(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("PRAGMA table_info(kunden)")
        cols = [row[1] for row in cursor.fetchall()]
        assert "id" in cols
        assert "name" in cols

    def test_liegenschaften_columns(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("PRAGMA table_info(liegenschaften)")
        cols = [row[1] for row in cursor.fetchall()]
        for col in ["id", "kunden_id", "belegenheit", "stadtteil", "latitude", "longitude"]:
            assert col in cols, f"Spalte '{col}' fehlt in liegenschaften"

    def test_leistungen_columns(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("PRAGMA table_info(leistungen)")
        cols = [row[1] for row in cursor.fetchall()]
        for col in ["id", "liegenschaft_id", "kategorie", "aufgabe", "soll_frequenz"]:
            assert col in cols

    def test_mail_config_single_row_constraint(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM mail_config")
        assert cursor.fetchone()[0] <= 1

    def test_mitarbeiter_unique_name(self, db_conn):
        cursor = db_conn.cursor()
        with pytest.raises(sqlite3.IntegrityError):
            cursor.execute(
                "INSERT INTO mitarbeiter_profile (name, ist_aktiv) VALUES ('Aleksandar', 1)"
            )


class TestDataIntegrity:
    """Prueft referentielle Integritaet und Datenqualitaet."""

    def test_all_liegenschaften_have_kunden(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("""
            SELECT l.id, l.belegenheit FROM liegenschaften l
            LEFT JOIN kunden k ON k.id = l.kunden_id
            WHERE k.id IS NULL
        """)
        orphans = cursor.fetchall()
        assert len(orphans) == 0, f"Verwaiste Liegenschaften: {[r[1] for r in orphans]}"

    def test_all_leistungen_have_liegenschaften(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("""
            SELECT le.id, le.aufgabe FROM leistungen le
            LEFT JOIN liegenschaften l ON l.id = le.liegenschaft_id
            WHERE l.id IS NULL
        """)
        orphans = cursor.fetchall()
        assert len(orphans) == 0, f"Verwaiste Leistungen: {[r[1] for r in orphans]}"

    def test_all_protokolle_have_valid_leistungen(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("""
            SELECT ap.id FROM arbeitsprotokolle ap
            LEFT JOIN leistungen l ON l.id = ap.leistung_id
            WHERE l.id IS NULL
        """)
        orphans = cursor.fetchall()
        assert len(orphans) == 0, f"Verwaiste Arbeitsprotokolle: {len(orphans)} Eintraege"

    def test_no_duplicate_kunden_names(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("""
            SELECT name, COUNT(*) as cnt FROM kunden
            GROUP BY name HAVING cnt > 1
        """)
        dupes = cursor.fetchall()
        assert len(dupes) == 0, f"Doppelte Kunden: {[r[0] for r in dupes]}"

    def test_coordinates_in_hamburg_range(self, db_conn):
        """Hamburg coordinates should be roughly 53.4-53.7 lat, 9.7-10.3 lng."""
        cursor = db_conn.cursor()
        cursor.execute("""
            SELECT belegenheit, latitude, longitude FROM liegenschaften
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        """)
        for row in cursor.fetchall():
            lat, lng = row[1], row[2]
            assert 53.0 <= lat <= 54.0, f"{row[0]}: Breitengrad {lat} ausserhalb Hamburg"
            assert 9.5 <= lng <= 10.5, f"{row[0]}: Laengengrad {lng} ausserhalb Hamburg"

    def test_mail_vorlagen_have_required_fields(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT id, name, betreff, text_body FROM mail_vorlagen")
        for row in cursor.fetchall():
            assert row[1], f"Vorlage {row[0]} hat keinen Namen"
            assert row[2], f"Vorlage {row[0]} hat keinen Betreff"
            assert row[3], f"Vorlage {row[0]} hat keinen Text"

    def test_exactly_one_standard_vorlage(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM mail_vorlagen WHERE ist_standard = 1")
        count = cursor.fetchone()[0]
        assert count <= 1, f"Es gibt {count} Standard-Vorlagen, max. 1 erlaubt"
