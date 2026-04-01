"""Tests für Map-Annotationen und Positions-Updates."""
import pytest
import json


class TestMapAnnotations:
    def test_get_empty_annotations(self, test_client):
        resp = test_client.get("/api/map_annotations/1")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_create_annotation(self, auth_client):
        resp = auth_client.post("/api/map_annotations", json={
            "liegenschaft_id": 1,
            "geojson": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [9.968, 53.574]}},
            "annotation_type": "Marker",
            "label": "Testpunkt",
            "style_json": {"color": "#ef4444"}
        })
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        assert "id" in resp.json()

    def test_annotation_persisted(self, auth_client):
        # Erstellen
        auth_client.post("/api/map_annotations", json={
            "liegenschaft_id": 1,
            "geojson": {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[9.96, 53.57], [9.97, 53.57], [9.97, 53.58], [9.96, 53.57]]]}},
            "annotation_type": "Polygon",
            "label": "Rasenflaeche",
            "style_json": {"color": "#10b981", "fillOpacity": 0.3}
        })
        # Lesen
        resp = auth_client.get("/api/map_annotations/1")
        data = resp.json()
        polygon = [a for a in data if a["annotation_type"] == "Polygon"]
        assert len(polygon) >= 1
        assert polygon[0]["label"] == "Rasenflaeche"
        assert polygon[0]["geojson"]["geometry"]["type"] == "Polygon"

    def test_update_annotation(self, auth_client):
        # Erstellen
        resp = auth_client.post("/api/map_annotations", json={
            "liegenschaft_id": 1,
            "geojson": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [9.9, 53.5]}},
            "annotation_type": "Marker", "label": "Alt"
        })
        ann_id = resp.json()["id"]
        # Updaten
        resp = auth_client.put(f"/api/map_annotations/{ann_id}", json={
            "label": "Neu", "style_json": {"color": "#3b82f6"}
        })
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    def test_delete_annotation(self, auth_client):
        resp = auth_client.post("/api/map_annotations", json={
            "liegenschaft_id": 1,
            "geojson": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [9.9, 53.5]}},
            "annotation_type": "Marker", "label": "Delete me"
        })
        ann_id = resp.json()["id"]
        resp = auth_client.delete(f"/api/map_annotations/{ann_id}")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        assert resp.json()["data"]["label"] == "Delete me"

    def test_delete_nonexistent(self, auth_client):
        resp = auth_client.delete("/api/map_annotations/99999")
        assert resp.status_code == 404

    def test_annotation_invalid_liegenschaft(self, auth_client):
        resp = auth_client.post("/api/map_annotations", json={
            "liegenschaft_id": 99999,
            "geojson": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]}},
            "annotation_type": "Marker"
        })
        assert resp.status_code == 404

    def test_bulk_annotations(self, test_client):
        resp = test_client.get("/api/map_annotations_bulk")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestPositionUpdate:
    def test_move_marker(self, auth_client):
        resp = auth_client.put("/api/map_property_position/1", json={
            "latitude": 53.575, "longitude": 9.969
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        assert data["new"]["latitude"] == 53.575
        assert "old" in data

    def test_move_outside_hamburg(self, auth_client):
        resp = auth_client.put("/api/map_property_position/1", json={
            "latitude": 48.0, "longitude": 11.0  # München
        })
        assert resp.status_code == 400

    def test_move_nonexistent(self, auth_client):
        resp = auth_client.put("/api/map_property_position/99999", json={
            "latitude": 53.55, "longitude": 9.99
        })
        assert resp.status_code == 404
