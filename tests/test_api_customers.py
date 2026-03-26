"""
Tests fuer Kunden- und Liegenschaften-API Endpoints.
Prueft: Datenintegritaet, Relationen, Fehlerbehandlung.
"""
import pytest


class TestCustomersAPI:
    """GET /api/customers"""

    def test_get_all_customers(self, test_client):
        resp = test_client.get("/api/customers")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 3
        names = [c["name"] for c in data]
        assert "Kaifu" in names
        assert "Altoba" in names
        assert "DHU" in names

    def test_customers_have_id_and_name(self, test_client):
        resp = test_client.get("/api/customers")
        for customer in resp.json():
            assert "id" in customer
            assert "name" in customer
            assert isinstance(customer["id"], int)
            assert isinstance(customer["name"], str)

    def test_customers_sorted_by_name(self, test_client):
        resp = test_client.get("/api/customers")
        names = [c["name"] for c in resp.json()]
        assert names == sorted(names)


class TestPropertiesAPI:
    """GET /api/properties/{customer_id}"""

    def test_get_properties_for_customer(self, test_client):
        resp = test_client.get("/api/properties/1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2  # Kaifu has 2 properties

    def test_property_has_required_fields(self, test_client):
        resp = test_client.get("/api/properties/1")
        for prop in resp.json():
            assert "id" in prop
            assert "name" in prop
            assert "district" in prop

    def test_property_with_coordinates(self, test_client):
        resp = test_client.get("/api/properties/1")
        props = resp.json()
        muster = next(p for p in props if "Muster" in p["name"])
        assert muster["lat"] == pytest.approx(53.574, abs=0.01)
        assert muster["lng"] == pytest.approx(9.968, abs=0.01)

    def test_property_without_coordinates(self, test_client):
        resp = test_client.get("/api/properties/3")  # DHU
        props = resp.json()
        assert len(props) == 1
        assert props[0]["lat"] is None

    def test_empty_customer_returns_empty_list(self, test_client):
        resp = test_client.get("/api/properties/999")
        assert resp.status_code == 200
        assert resp.json() == []


class TestMapPropertiesAPI:
    """GET /api/map_properties"""

    def test_get_map_properties(self, test_client):
        resp = test_client.get("/api/map_properties")
        assert resp.status_code == 200
        data = resp.json()
        # Only properties with coordinates (3 out of 4)
        assert len(data) == 3

    def test_map_properties_exclude_null_coords(self, test_client):
        resp = test_client.get("/api/map_properties")
        for prop in resp.json():
            assert prop["lat"] is not None
            assert prop["lng"] is not None

    def test_map_properties_include_kunde(self, test_client):
        resp = test_client.get("/api/map_properties")
        for prop in resp.json():
            assert "kunde" in prop
            assert prop["kunde"] in ["Kaifu", "Altoba", "DHU"]

    def test_map_properties_include_task_count(self, test_client):
        resp = test_client.get("/api/map_properties")
        for prop in resp.json():
            assert "task_count" in prop
            assert isinstance(prop["task_count"], int)
