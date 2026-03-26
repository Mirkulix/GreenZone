"""
Tests fuer Photo Upload und Verwaltung.
"""
import io
import pytest


class TestPhotoUpload:
    """POST /api/upload_photo, POST /api/upload_photos_batch"""

    def test_upload_single_photo(self, test_client):
        fake_image = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        resp = test_client.post(
            "/api/upload_photo",
            files={"file": ("test.png", fake_image, "image/png")},
            data={"liegenschaft_id": "1", "mitarbeiter": "Test", "beschreibung": "Testrasen"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "id" in data
        assert "filename" in data
        assert data["original_name"] == "test.png"

    def test_upload_batch_photos(self, test_client):
        files = [
            ("files", ("photo1.jpg", io.BytesIO(b"\xff\xd8\xff" + b"\x00" * 50), "image/jpeg")),
            ("files", ("photo2.jpg", io.BytesIO(b"\xff\xd8\xff" + b"\x00" * 50), "image/jpeg")),
        ]
        resp = test_client.post(
            "/api/upload_photos_batch",
            files=files,
            data={"liegenschaft_id": "1", "mitarbeiter": "Test"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["uploaded"] == 2
        assert len(data["photos"]) == 2

    def test_get_photos_for_property(self, test_client):
        # Upload first
        fake_image = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
        test_client.post(
            "/api/upload_photo",
            files={"file": ("get_test.png", fake_image, "image/png")},
            data={"liegenschaft_id": "2", "mitarbeiter": "A"}
        )

        resp = test_client.get("/api/photos/2")
        assert resp.status_code == 200
        photos = resp.json()
        assert len(photos) >= 1
        for p in photos:
            assert "id" in p
            assert "filename" in p
            assert "url" in p

    def test_get_photos_empty_property(self, test_client):
        resp = test_client.get("/api/photos/999")
        assert resp.status_code == 200
        assert resp.json() == []


class TestPhotoLinking:
    """POST /api/link_photos_to_protokoll"""

    def test_link_photos(self, test_client):
        resp = test_client.post("/api/link_photos_to_protokoll", json={
            "photo_ids": [1, 2],
            "protokoll_id": 1
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "linked"

    def test_link_photos_skipped_when_empty(self, test_client):
        resp = test_client.post("/api/link_photos_to_protokoll", json={
            "photo_ids": [],
            "protokoll_id": 1
        })
        assert resp.json()["status"] == "skipped"
