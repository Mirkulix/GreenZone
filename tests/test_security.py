"""Sicherheitstests — API-Key, Rate-Limiting, Input-Validierung."""
import pytest


class TestAPIKey:
    def test_no_api_key_blocked(self, test_client):
        orig = test_client.headers.get("X-API-Key")
        del test_client.headers["X-API-Key"]
        resp = test_client.get("/api/customers")
        assert resp.status_code == 401
        test_client.headers["X-API-Key"] = orig

    def test_wrong_api_key_blocked(self, test_client):
        orig = test_client.headers["X-API-Key"]
        test_client.headers["X-API-Key"] = "wrong-key"
        resp = test_client.get("/api/customers")
        assert resp.status_code == 401
        test_client.headers["X-API-Key"] = orig

    def test_healthcheck_no_key_needed(self, test_client):
        orig = test_client.headers.get("X-API-Key")
        del test_client.headers["X-API-Key"]
        resp = test_client.get("/api/healthcheck")
        assert resp.status_code == 200
        test_client.headers["X-API-Key"] = orig

    def test_login_no_key_needed(self, test_client):
        orig = test_client.headers.get("X-API-Key")
        del test_client.headers["X-API-Key"]
        resp = test_client.post("/api/auth/login", json={"username": "admin", "password": "testpass123"})
        assert resp.status_code == 200
        test_client.headers["X-API-Key"] = orig

    def test_config_api_key_endpoint_removed(self, test_client):
        resp = test_client.get("/api/config/api-key")
        assert resp.status_code in [401, 404, 405]


class TestInputValidation:
    def test_invalid_table_name(self, test_client):
        resp = test_client.get("/api/raw_table/; DROP TABLE kunden")
        assert resp.status_code == 400

    def test_position_bounds_check(self, auth_client):
        resp = auth_client.put("/api/map_property_position/1", json={
            "latitude": 0.0, "longitude": 0.0
        })
        assert resp.status_code == 400

    def test_password_complexity(self, auth_client):
        # Nur Buchstaben
        resp = auth_client.post("/api/auth/users", json={
            "username": "weakpw", "password": "abcdefgh", "display_name": ""
        })
        assert resp.status_code == 400

        # Nur Zahlen
        resp = auth_client.post("/api/auth/users", json={
            "username": "weakpw2", "password": "12345678", "display_name": ""
        })
        assert resp.status_code == 400

        # Zu kurz
        resp = auth_client.post("/api/auth/users", json={
            "username": "weakpw3", "password": "Ab1!", "display_name": ""
        })
        assert resp.status_code == 400


class TestProtectedEndpoints:
    def test_monitoring_needs_jwt(self, test_client):
        resp = test_client.get("/api/monitoring/all")
        assert resp.status_code == 401

    def test_users_needs_jwt(self, test_client):
        resp = test_client.get("/api/auth/users")
        assert resp.status_code == 401

    def test_audit_needs_jwt(self, test_client):
        resp = test_client.get("/api/audit_log")
        assert resp.status_code == 401

    def test_create_annotation_needs_jwt(self, test_client):
        resp = test_client.post("/api/map_annotations", json={
            "liegenschaft_id": 1,
            "geojson": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]}},
            "annotation_type": "Marker"
        })
        assert resp.status_code == 401

    def test_read_annotations_no_jwt_needed(self, test_client):
        resp = test_client.get("/api/map_annotations/1")
        assert resp.status_code == 200
