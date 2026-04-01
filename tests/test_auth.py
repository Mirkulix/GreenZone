"""Tests für Login, JWT, 2FA, Benutzer-Verwaltung."""
import pytest


class TestLogin:
    def test_login_success(self, test_client):
        resp = test_client.post("/api/auth/login", json={"username": "admin", "password": "testpass123"})
        assert resp.status_code == 200
        data = resp.json()
        assert "token" in data
        assert data["username"] == "admin"

    def test_login_wrong_password(self, test_client):
        resp = test_client.post("/api/auth/login", json={"username": "admin", "password": "falsch"})
        assert resp.status_code == 401

    def test_login_wrong_username(self, test_client):
        resp = test_client.post("/api/auth/login", json={"username": "ghost", "password": "testpass123"})
        assert resp.status_code == 401

    def test_login_empty(self, test_client):
        resp = test_client.post("/api/auth/login", json={"username": "", "password": ""})
        assert resp.status_code == 401


class TestJWT:
    def test_verify_valid_token(self, auth_client):
        resp = auth_client.get("/api/auth/verify")
        assert resp.status_code == 200
        assert resp.json()["valid"] is True
        assert resp.json()["username"] == "admin"

    def test_verify_no_token(self, test_client):
        resp = test_client.get("/api/auth/verify")
        assert resp.status_code == 401

    def test_verify_invalid_token(self, test_client):
        test_client.headers["Authorization"] = "Bearer invalid-token"
        resp = test_client.get("/api/auth/verify")
        assert resp.status_code == 401
        del test_client.headers["Authorization"]


class TestUserManagement:
    def test_list_users(self, auth_client):
        resp = auth_client.get("/api/auth/users")
        assert resp.status_code == 200
        users = resp.json()["users"]
        assert len(users) >= 1
        assert any(u["username"] == "admin" for u in users)

    def test_create_user(self, auth_client):
        resp = auth_client.post("/api/auth/users", json={
            "username": "testuser", "password": "Test1234!", "display_name": "Tester"
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "created"

    def test_create_user_short_password(self, auth_client):
        resp = auth_client.post("/api/auth/users", json={
            "username": "weak", "password": "123", "display_name": ""
        })
        assert resp.status_code == 400

    def test_create_user_weak_password(self, auth_client):
        resp = auth_client.post("/api/auth/users", json={
            "username": "weak2", "password": "12345678", "display_name": ""
        })
        assert resp.status_code == 400  # Nur Zahlen

    def test_create_duplicate_user(self, auth_client):
        resp = auth_client.post("/api/auth/users", json={
            "username": "admin", "password": "Test1234!", "display_name": ""
        })
        assert resp.status_code == 400

    def test_delete_self(self, auth_client):
        # Admin kann sich selbst nicht löschen
        resp = auth_client.get("/api/auth/users")
        admin_id = [u for u in resp.json()["users"] if u["username"] == "admin"][0]["id"]
        resp = auth_client.delete(f"/api/auth/users/{admin_id}")
        assert resp.status_code == 400


class Test2FA:
    def test_2fa_status_disabled(self, test_client):
        resp = test_client.get("/api/auth/2fa/status?username=admin")
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False

    def test_2fa_setup_requires_auth(self, test_client):
        resp = test_client.post("/api/auth/2fa/setup")
        assert resp.status_code == 401

    def test_2fa_setup_returns_secret(self, auth_client):
        resp = auth_client.post("/api/auth/2fa/setup")
        assert resp.status_code == 200
        data = resp.json()
        assert "secret" in data
        assert "provisioning_uri" in data
        assert "otpauth://" in data["provisioning_uri"]
