"""Tests für Datenbank-Schreibvorgänge und Verifikation."""
import pytest


class TestRawTableRead:
    def test_read_kunden(self, test_client):
        resp = test_client.get("/api/raw_table/kunden")
        assert resp.status_code == 200
        data = resp.json()
        assert "rows" in data
        assert "columns" in data
        assert data["count"] >= 2

    def test_read_forbidden_table(self, test_client):
        resp = test_client.get("/api/raw_table/sqlite_master")
        assert resp.status_code == 400

    def test_schema_endpoint(self, auth_client):
        resp = auth_client.get("/api/db/schema")
        assert resp.status_code == 200
        data = resp.json()
        assert "tables" in data
        assert "kunden" in data["tables"]
        assert "liegenschaften" in data["tables"]
        assert data["tables"]["kunden"]["row_count"] >= 2


class TestRawTableWrite:
    def test_update_row_verified(self, auth_client):
        resp = auth_client.put("/api/raw_table/kunden/1", json={"name": "Kaifu Updated"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["verified"] is True
        assert data["mismatches"] == []
        assert "db_path" in data
        # Zurücksetzen
        auth_client.put("/api/raw_table/kunden/1", json={"name": "Kaifu"})

    def test_update_nonexistent_column(self, auth_client):
        resp = auth_client.put("/api/raw_table/kunden/1", json={"fake_column": "value"})
        assert resp.status_code == 400

    def test_delete_row(self, auth_client, db_conn):
        # Erstelle eine temporäre Zeile
        db_conn.execute("INSERT INTO kontakte (kunden_id, name, email) VALUES (1, 'Temp', 'temp@test.de')")
        db_conn.commit()
        row = db_conn.execute("SELECT id FROM kontakte WHERE name='Temp'").fetchone()
        cid = row["id"]

        resp = auth_client.delete(f"/api/raw_table/kontakte/{cid}")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

        # Verifiziere dass gelöscht
        check = db_conn.execute(f"SELECT * FROM kontakte WHERE id={cid}").fetchone()
        assert check is None


class TestAuditLog:
    def test_audit_log_login(self, auth_client):
        resp = auth_client.get("/api/audit_log?limit=10")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] >= 1
        # Login sollte geloggt sein
        logins = [e for e in data["entries"] if e["action"] == "login"]
        assert len(logins) >= 1
        assert logins[0]["user"] == "admin"

    def test_audit_log_db_update(self, auth_client):
        # Update durchführen
        auth_client.put("/api/raw_table/kunden/1", json={"name": "Audit-Test"})
        auth_client.put("/api/raw_table/kunden/1", json={"name": "Kaifu"})

        resp = auth_client.get("/api/audit_log?limit=10")
        data = resp.json()
        db_updates = [e for e in data["entries"] if e["action"] == "db_update"]
        assert len(db_updates) >= 1
        assert db_updates[0]["target"] == "kunden"
