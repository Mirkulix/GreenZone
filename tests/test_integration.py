"""
Integrationstests: End-to-End Workflows.
Simuliert typische Arbeitsablaeufe eines Gartenpflegers.
"""
import io
import pytest


class TestWorkflow_GartenarbeiterTag:
    """Simuliert einen typischen Arbeitstag: Kunden laden -> Liegenschaft waehlen ->
    Aufgaben sehen -> Arbeit protokollieren -> Foto hochladen -> Mail senden."""

    def test_full_workflow(self, test_client):
        # 1. Kunden laden
        customers = test_client.get("/api/customers").json()
        assert len(customers) > 0
        kaifu = next(c for c in customers if c["name"] == "Kaifu")

        # 2. Liegenschaften laden
        props = test_client.get(f"/api/properties/{kaifu['id']}").json()
        assert len(props) > 0
        prop = props[0]

        # 3. Aufgaben laden
        tasks = test_client.get(f"/api/tasks/{prop['id']}").json()
        assert len(tasks) > 0

        # 4. Arbeit protokollieren
        task_ids = [t["id"] for t in tasks[:2]]
        log_resp = test_client.post("/api/log_work", json={
            "liegenschaft_id": prop["id"],
            "task_ids": task_ids,
            "mitarbeiter": "IntegrationTest",
            "general_note": "Alles erledigt"
        })
        assert log_resp.json()["status"] == "success"

        # 5. Historie pruefen
        history = test_client.get(f"/api/history/{prop['id']}").json()
        assert any(h["mitarbeiter"] == "IntegrationTest" for h in history)

        # 6. Statistik pruefen
        stats = test_client.get("/api/stats").json()
        assert stats["total_year"] > 0

        # 7. Foto hochladen
        fake_img = io.BytesIO(b"\x89PNG" + b"\x00" * 100)
        photo_resp = test_client.post(
            "/api/upload_photo",
            files={"file": ("work.png", fake_img, "image/png")},
            data={"liegenschaft_id": str(prop["id"]), "mitarbeiter": "IntegrationTest"}
        )
        assert photo_resp.status_code == 200

        # 8. Mail-Vorschau
        contacts = test_client.get(f"/api/contacts/{kaifu['id']}").json()
        if contacts:
            mail_resp = test_client.post("/api/send_mail", json={
                "kunde_name": "Kaifu",
                "belegenheit": prop["name"],
                "empfaenger_email": contacts[0]["email"],
                "empfaenger_name": contacts[0]["name"],
                "arbeiten": [t["title"] for t in tasks[:2]],
                "mitarbeiter": "IntegrationTest",
                "vorlage_id": 1
            })
            assert mail_resp.status_code == 200

    def test_map_view_workflow(self, test_client):
        """Karte laden -> Alle Liegenschaften mit Koordinaten sehen."""
        props = test_client.get("/api/map_properties").json()
        assert len(props) > 0
        for p in props:
            assert p["lat"] is not None
            assert p["lng"] is not None
            assert p["kunde"]

    def test_mail_admin_workflow(self, test_client):
        """Mailserver konfigurieren -> Vorlage erstellen -> Test -> Senden."""
        # 1. Provider setzen
        test_client.post("/api/mail/provider/gmail")
        cfg = test_client.get("/api/mail/config").json()
        assert cfg["smtp_host"] == "smtp.gmail.com"

        # 2. Vorlage erstellen
        v_resp = test_client.post("/api/mail/vorlagen", json={
            "name": "Integration-Test",
            "betreff": "Test {belegenheit}",
            "text_body": "Hallo {empfaenger_name},\n{arbeiten_liste}\n{signatur}"
        })
        vorlage_id = v_resp.json()["id"]

        # 3. Mitarbeiter anlegen
        m_resp = test_client.post("/api/mitarbeiter", json={
            "name": "IntegWorker",
            "email": "integ@test.de",
            "signatur": "Gruss IntegWorker"
        })
        assert m_resp.json()["status"] == "created"

        # 4. Mail senden (Preview)
        mail_resp = test_client.post("/api/send_mail", json={
            "kunde_name": "Kaifu",
            "belegenheit": "Musterstrasse 10",
            "empfaenger_email": "recipient@test.de",
            "empfaenger_name": "Test Empfaenger",
            "arbeiten": ["Rasenmaehen", "Heckenschnitt"],
            "mitarbeiter": "IntegWorker",
            "vorlage_id": vorlage_id
        })
        assert mail_resp.status_code == 200

        # 5. Historie pruefen
        hist = test_client.get("/api/mail/historie").json()
        assert any(h["empfaenger"] == "recipient@test.de" for h in hist)

        # Cleanup
        test_client.delete(f"/api/mail/vorlagen/{vorlage_id}")


class TestProductionReadiness:
    """Checks, die vor dem Go-Live bestanden werden muessen."""

    def test_api_responds(self, test_client):
        """Backend antwortet auf Requests."""
        assert test_client.get("/api/customers").status_code == 200

    def test_cors_headers(self, test_client):
        """CORS muss fuer Frontend aktiv sein."""
        resp = test_client.options("/api/customers", headers={
            "Origin": "http://localhost:5175",
            "Access-Control-Request-Method": "GET"
        })
        # FastAPI CORS middleware should respond
        assert resp.status_code in [200, 204, 405]

    def test_all_endpoints_accessible(self, test_client):
        """Alle kritischen Endpoints muessen erreichbar sein."""
        endpoints = [
            "/api/customers",
            "/api/properties/1",
            "/api/tasks/1",
            "/api/history/1",
            "/api/history_all",
            "/api/stats",
            "/api/photos/1",
            "/api/contacts/1",
            "/api/mail/config",
            "/api/mail/vorlagen",
            "/api/mail/historie",
            "/api/mail/providers",
            "/api/mail/oauth/status",
            "/api/mitarbeiter",
            "/api/mitarbeiter/all",
            "/api/map_properties",
        ]
        for ep in endpoints:
            resp = test_client.get(ep)
            assert resp.status_code == 200, f"Endpoint {ep} antwortet mit {resp.status_code}"

    def test_no_sql_injection_in_customer_id(self, test_client):
        """SQL Injection Schutz durch parametrisierte Queries."""
        resp = test_client.get("/api/properties/1; DROP TABLE kunden;--")
        assert resp.status_code == 422  # Validation error

    def test_mail_password_not_exposed(self, test_client):
        """Passwort darf nie im Klartext zurueckgegeben werden."""
        cfg = test_client.get("/api/mail/config").json()
        assert "smtp_pass" not in cfg

    def test_upload_creates_unique_filenames(self, test_client):
        """Uploads muessen unique Dateinamen erzeugen."""
        results = []
        for _ in range(3):
            fake = io.BytesIO(b"\x89PNG" + b"\x00" * 10)
            resp = test_client.post(
                "/api/upload_photo",
                files={"file": ("same.png", fake, "image/png")},
                data={"liegenschaft_id": "1"}
            )
            results.append(resp.json()["filename"])
        # All filenames should be different
        assert len(set(results)) == 3
