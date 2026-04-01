"""Tests für die wichtigsten API-Endpoints."""
import pytest
import json


class TestCustomers:
    def test_get_customers(self, test_client):
        resp = test_client.get("/api/customers")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 2
        assert any(c["name"] == "Kaifu" for c in data)

    def test_get_properties(self, test_client):
        resp = test_client.get("/api/properties/1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

    def test_get_tasks(self, test_client):
        resp = test_client.get("/api/tasks/1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1


class TestMapProperties:
    def test_get_map_properties(self, test_client):
        resp = test_client.get("/api/map_properties")
        assert resp.status_code == 200
        data = resp.json()
        # Nur Liegenschaften mit Koordinaten
        assert all(p.get("lat") and p.get("lng") for p in data)

    def test_map_properties_have_kunde(self, test_client):
        resp = test_client.get("/api/map_properties")
        data = resp.json()
        if data:
            assert "kunde" in data[0]
            assert "name" in data[0]


class TestStats:
    def test_get_stats(self, test_client):
        resp = test_client.get("/api/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_kunden" in data
        assert "total_liegenschaften" in data
        assert "total_leistungen" in data
        assert data["total_kunden"] >= 2
        assert data["total_liegenschaften"] >= 2


class TestControlling:
    def test_controlling_no_filter(self, test_client):
        resp = test_client.get("/api/controlling")
        assert resp.status_code == 200
        data = resp.json()
        assert "kpis" in data
        assert "pro_kunde" in data
        assert "pro_mitarbeiter" in data
        assert "zeitverlauf" in data
        assert "nicht_besucht" in data
        assert "filter_optionen" in data

    def test_controlling_filter_kunde(self, test_client):
        resp = test_client.get("/api/controlling?kunde_id=1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["kpis"]["total_liegenschaften"] <= 3  # Nur Kaifu

    def test_controlling_filter_mitarbeiter(self, test_client):
        resp = test_client.get("/api/controlling?mitarbeiter=Aleksandar")
        assert resp.status_code == 200
        data = resp.json()
        for entry in data["details"]:
            assert entry["mitarbeiter"] == "Aleksandar"


class TestHistory:
    def test_history_all(self, test_client):
        resp = test_client.get("/api/history_all")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        if data:
            assert "aufgabe" in data[0]
            assert "mitarbeiter" in data[0]
            assert "kunde" in data[0]

    def test_history_property(self, test_client):
        resp = test_client.get("/api/history/1")
        assert resp.status_code == 200


class TestContacts:
    def test_get_contacts(self, test_client):
        resp = test_client.get("/api/contacts/1")
        assert resp.status_code == 200

    def test_get_contacts_full(self, test_client):
        resp = test_client.get("/api/contacts_full/1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

    def test_create_contact(self, auth_client):
        resp = auth_client.post("/api/contacts", json={
            "kunden_id": 1, "liegenschaft_id": 1,
            "name": "Test Kontakt", "email": "test@test.de", "rolle": "Tester"
        })
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    def test_delete_contact(self, auth_client, db_conn):
        # Erstelle und lösche
        resp = auth_client.post("/api/contacts", json={
            "kunden_id": 1, "name": "Zum Loeschen", "email": "", "rolle": ""
        })
        cid = resp.json()["id"]
        resp = auth_client.delete(f"/api/contacts/{cid}")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True


class TestHealthcheck:
    def test_healthcheck_no_auth(self, test_client):
        # Healthcheck braucht keinen API-Key
        del test_client.headers["X-API-Key"]
        resp = test_client.get("/api/healthcheck")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        test_client.headers["X-API-Key"] = "test-api-key"
