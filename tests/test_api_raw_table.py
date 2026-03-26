"""
Tests für die Raw-Table API (Datenbank-Editor)
===============================================
Testet GET, PUT, DELETE auf /api/raw_table/{table}
inkl. Whitelist-Schutz und SQL-Injection-Prävention
"""
import pytest


ALLOWED_TABLES = [
    "kunden", "liegenschaften", "leistungen", "kontakte",
    "arbeitsprotokolle", "fotos", "mail_config", "mail_vorlagen",
    "mail_historie", "mitarbeiter_profile", "mail_oauth"
]


class TestRawTableRead:
    """GET /api/raw_table/{table}"""

    @pytest.mark.parametrize("table", ALLOWED_TABLES)
    def test_get_allowed_table(self, test_client, table):
        resp = test_client.get(f"/api/raw_table/{table}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["table"] == table
        assert "columns" in data
        assert "rows" in data
        assert "count" in data
        assert isinstance(data["columns"], list)
        assert isinstance(data["rows"], list)

    def test_get_forbidden_table(self, test_client):
        """Zugriff auf nicht-erlaubte Tabellen muss blockiert werden."""
        resp = test_client.get("/api/raw_table/sqlite_master")
        assert resp.status_code == 400

    def test_get_nonexistent_table(self, test_client):
        """Nicht-existierende Tabelle muss blockiert werden."""
        resp = test_client.get("/api/raw_table/gibts_nicht")
        assert resp.status_code == 400

    def test_sql_injection_in_table_name(self, test_client):
        """SQL-Injection über den Tabellennamen verhindern."""
        injections = [
            "kunden; DROP TABLE kunden",
            "kunden UNION SELECT * FROM sqlite_master",
            "kunden' OR '1'='1",
            "kunden--",
        ]
        for injection in injections:
            resp = test_client.get(f"/api/raw_table/{injection}")
            assert resp.status_code in [400, 422], f"Injection nicht blockiert: {injection}"

    def test_columns_have_metadata(self, test_client):
        """Spalten-Info muss Name, Typ und PK enthalten."""
        resp = test_client.get("/api/raw_table/kunden")
        data = resp.json()
        for col in data["columns"]:
            assert "name" in col
            assert "type" in col
            assert "pk" in col

    def test_kunden_has_data(self, test_client):
        """Testdatenbank hat 3 Kunden."""
        resp = test_client.get("/api/raw_table/kunden")
        data = resp.json()
        assert data["count"] >= 3
        names = [r["name"] for r in data["rows"]]
        assert "Kaifu" in names or "Altoba" in names


class TestRawTableUpdate:
    """PUT /api/raw_table/{table}/{row_id}"""

    def test_update_valid_field(self, test_client):
        """Gültiges Feld aktualisieren."""
        # Original lesen
        resp = test_client.get("/api/raw_table/kunden")
        rows = resp.json()["rows"]
        if not rows:
            pytest.skip("Keine Kunden zum Testen")

        row = rows[0]
        original_name = row["name"]

        # Aktualisieren
        resp = test_client.put(f"/api/raw_table/kunden/{row['id']}", json={"name": "TEST_UPDATE"})
        assert resp.status_code == 200
        assert resp.json()["ok"] == True

        # Zurücksetzen
        resp = test_client.put(f"/api/raw_table/kunden/{row['id']}", json={"name": original_name})
        assert resp.status_code == 200

    def test_update_invalid_fields_rejected(self, test_client):
        """Ungültige Felder müssen abgelehnt werden."""
        resp = test_client.put("/api/raw_table/kunden/1", json={"nicht_existierendes_feld": "test"})
        assert resp.status_code == 400

    def test_update_id_ignored(self, test_client):
        """ID-Feld darf nicht aktualisiert werden."""
        resp = test_client.put("/api/raw_table/kunden/1", json={"id": 999})
        assert resp.status_code == 400  # Nur ID → keine gültigen Felder

    def test_update_forbidden_table(self, test_client):
        """Update auf nicht-erlaubte Tabelle muss blockiert werden."""
        resp = test_client.put("/api/raw_table/sqlite_master/1", json={"name": "test"})
        assert resp.status_code == 400


class TestRawTableDelete:
    """DELETE /api/raw_table/{table}/{row_id}"""

    def test_delete_forbidden_table(self, test_client):
        """Delete auf nicht-erlaubte Tabelle muss blockiert werden."""
        resp = test_client.delete("/api/raw_table/sqlite_master/1")
        assert resp.status_code == 400

    def test_delete_nonexistent_row(self, test_client):
        """Delete einer nicht-existierenden Zeile - sollte trotzdem 200 zurückgeben (0 rows affected)."""
        resp = test_client.delete("/api/raw_table/kunden/999999")
        # SQLite DELETE mit nicht-existierender ID gibt keinen Fehler
        assert resp.status_code in [200, 404]


class TestRawTableSecurity:
    """Sicherheitstests für die Raw-Table API"""

    def test_path_traversal_in_table_name(self, test_client):
        resp = test_client.get("/api/raw_table/../data/Master.db")
        assert resp.status_code in [400, 404, 422]

    def test_empty_table_name(self, test_client):
        resp = test_client.get("/api/raw_table/ ")
        assert resp.status_code in [400, 404, 422]
