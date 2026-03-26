"""
Tests für das Backup-System
============================
Testet alle Backup-Endpoints: list, create, verify, delete, db-stats
"""
import pytest
import os


class TestBackupList:
    """GET /api/backup/list"""

    def test_list_returns_200(self, test_client):
        resp = test_client.get("/api/backup/list")
        assert resp.status_code == 200

    def test_list_returns_array(self, test_client):
        resp = test_client.get("/api/backup/list")
        data = resp.json()
        assert isinstance(data, list)


class TestBackupCreate:
    """POST /api/backup/create"""

    def test_create_backup_without_photos(self, test_client):
        resp = test_client.post("/api/backup/create?include_photos=false&note=pytest")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert "backup" in data
        assert "filename" in data["backup"]

    def test_create_backup_has_timestamp(self, test_client):
        resp = test_client.post("/api/backup/create?include_photos=false&note=timestamp_test")
        data = resp.json()
        filename = data["backup"]["filename"]
        # Filename sollte ein Datum enthalten
        assert "202" in filename  # 2024, 2025, 2026, ...


class TestBackupVerify:
    """GET /api/backup/verify/{filename}"""

    def test_verify_nonexistent_backup(self, test_client):
        resp = test_client.get("/api/backup/verify/does_not_exist.zip")
        assert resp.status_code == 404

    def test_verify_path_traversal(self, test_client):
        resp = test_client.get("/api/backup/verify/..%2F..%2Fdata%2FMaster.db")
        assert resp.status_code in [400, 404]


class TestBackupDelete:
    """DELETE /api/backup/{filename}"""

    def test_delete_nonexistent_backup(self, test_client):
        resp = test_client.delete("/api/backup/does_not_exist.zip")
        assert resp.status_code == 404

    def test_delete_path_traversal(self, test_client):
        resp = test_client.delete("/api/backup/..%2F..%2Fdata%2FMaster.db")
        assert resp.status_code in [400, 404]


class TestBackupDbStats:
    """GET /api/backup/db-stats"""

    def test_db_stats_returns_200(self, test_client):
        resp = test_client.get("/api/backup/db-stats")
        assert resp.status_code == 200

    def test_db_stats_has_tables(self, test_client):
        resp = test_client.get("/api/backup/db-stats")
        data = resp.json()
        assert "tables" in data or "db_size_mb" in data
