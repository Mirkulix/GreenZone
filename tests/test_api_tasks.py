"""
Tests fuer Tasks und Arbeitsprotokolle API Endpoints.
Prueft: Aufgaben laden, Arbeit protokollieren, Historie, Statistiken.
"""
import pytest


class TestTasksAPI:
    """GET /api/tasks/{property_id}"""

    def test_get_tasks_for_property(self, test_client):
        resp = test_client.get("/api/tasks/1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2  # Musterstrasse has 2 tasks

    def test_task_has_required_fields(self, test_client):
        resp = test_client.get("/api/tasks/1")
        for task in resp.json():
            assert "id" in task
            assert "kategorie" in task
            assert "title" in task
            assert "done_count" in task

    def test_task_done_count_tracks_completions(self, test_client):
        resp = test_client.get("/api/tasks/1")
        tasks = resp.json()
        # Task 1 (Rasenmaehen) has 1 protokoll entry in test data
        rasen = next(t for t in tasks if t["title"] == "Rasenmaehen")
        assert rasen["done_count"] >= 1

    def test_task_frequency_returned(self, test_client):
        resp = test_client.get("/api/tasks/1")
        tasks = resp.json()
        rasen = next(t for t in tasks if t["title"] == "Rasenmaehen")
        assert rasen["soll_frequenz"] == "14-taegig"

    def test_empty_property_returns_empty_list(self, test_client):
        resp = test_client.get("/api/tasks/999")
        assert resp.status_code == 200
        assert resp.json() == []


class TestLogWorkAPI:
    """POST /api/log_work"""

    def test_log_work_success(self, test_client):
        resp = test_client.post("/api/log_work", json={
            "liegenschaft_id": 1,
            "task_ids": [1],
            "mitarbeiter": "TestWorker",
            "general_note": "Test-Arbeit erledigt"
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert "1 Arbeiten" in data["message"]

    def test_log_multiple_tasks(self, test_client):
        resp = test_client.post("/api/log_work", json={
            "liegenschaft_id": 1,
            "task_ids": [1, 2],
            "mitarbeiter": "TestWorker",
            "general_note": ""
        })
        assert resp.status_code == 200
        assert "2 Arbeiten" in resp.json()["message"]

    def test_log_work_empty_tasks(self, test_client):
        resp = test_client.post("/api/log_work", json={
            "liegenschaft_id": 1,
            "task_ids": [],
            "mitarbeiter": "TestWorker"
        })
        assert resp.status_code == 200
        assert "0 Arbeiten" in resp.json()["message"]

    def test_log_work_default_mitarbeiter(self, test_client):
        resp = test_client.post("/api/log_work", json={
            "liegenschaft_id": 1,
            "task_ids": [1]
        })
        assert resp.status_code == 200


class TestHistoryAPI:
    """GET /api/history/{property_id} and /api/history_all"""

    def test_get_property_history(self, test_client):
        resp = test_client.get("/api/history/1")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 2  # At least our seed data

    def test_history_entry_fields(self, test_client):
        resp = test_client.get("/api/history/1")
        for entry in resp.json():
            assert "datum" in entry
            assert "mitarbeiter" in entry
            assert "aufgabe" in entry

    def test_history_limit(self, test_client):
        resp = test_client.get("/api/history/1?limit=1")
        assert resp.status_code == 200
        assert len(resp.json()) <= 1

    def test_history_all(self, test_client):
        resp = test_client.get("/api/history_all")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        for entry in data:
            assert "kunde" in entry
            assert "belegenheit" in entry

    def test_history_all_limit(self, test_client):
        resp = test_client.get("/api/history_all?limit=1")
        assert len(resp.json()) <= 1


class TestStatsAPI:
    """GET /api/stats"""

    def test_get_stats(self, test_client):
        resp = test_client.get("/api/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_year" in data
        assert "total_today" in data
        assert "per_customer" in data
        assert "per_worker" in data

    def test_stats_types(self, test_client):
        data = test_client.get("/api/stats").json()
        assert isinstance(data["total_year"], int)
        assert isinstance(data["total_today"], int)
        assert isinstance(data["per_customer"], list)
        assert isinstance(data["per_worker"], list)

    def test_stats_per_customer_structure(self, test_client):
        data = test_client.get("/api/stats").json()
        for entry in data["per_customer"]:
            assert "kunde" in entry
            assert "count" in entry
