"""
Tests fuer das Mail-System: SMTP-Config, Vorlagen, Kontakte, Mitarbeiter, Historie.
Prueft alle CRUD-Operationen und das Template-System.
"""
import pytest


class TestMailConfig:
    """GET/PUT /api/mail/config"""

    def test_get_mail_config(self, test_client):
        resp = test_client.get("/api/mail/config")
        assert resp.status_code == 200
        cfg = resp.json()
        assert cfg["smtp_host"] == "smtp.test.de"
        assert cfg["smtp_port"] == 587

    def test_config_password_masked(self, test_client):
        cfg = test_client.get("/api/mail/config").json()
        assert "smtp_pass" not in cfg
        assert cfg["smtp_pass_set"] is True
        assert cfg["smtp_pass_masked"] == "********"

    def test_config_firmen_info(self, test_client):
        cfg = test_client.get("/api/mail/config").json()
        assert cfg["firmenname"] == "TestFirma"
        assert cfg["firmen_telefon"] == "040-12345"

    def test_update_mail_config(self, test_client):
        resp = test_client.put("/api/mail/config", json={
            "smtp_host": "smtp.neu.de",
            "smtp_port": 465,
            "smtp_user": "neu@test.de",
            "smtp_pass": "neuespasswort",
            "smtp_from": "neu@test.de",
            "smtp_tls": 1,
            "absender_name": "Neues Team",
            "signatur": "Neue Signatur"
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "saved"

        # Verify update
        cfg = test_client.get("/api/mail/config").json()
        assert cfg["smtp_host"] == "smtp.neu.de"
        assert cfg["absender_name"] == "Neues Team"

    def test_update_config_keeps_old_password_if_empty(self, test_client):
        # First set a password
        test_client.put("/api/mail/config", json={
            "smtp_host": "smtp.test.de",
            "smtp_port": 587,
            "smtp_pass": "geheim123"
        })
        # Update without password
        test_client.put("/api/mail/config", json={
            "smtp_host": "smtp.test.de",
            "smtp_port": 587,
            "smtp_pass": ""
        })
        cfg = test_client.get("/api/mail/config").json()
        assert cfg["smtp_pass_set"] is True  # Old password kept


class TestMailProviders:
    """GET /api/mail/providers, POST /api/mail/provider/{key}"""

    def test_get_providers(self, test_client):
        resp = test_client.get("/api/mail/providers")
        assert resp.status_code == 200
        providers = resp.json()
        assert "microsoft365" in providers
        assert "gmail" in providers
        assert "gmx" in providers

    def test_provider_has_required_fields(self, test_client):
        providers = test_client.get("/api/mail/providers").json()
        for key, provider in providers.items():
            assert "name" in provider
            assert "smtp_host" in provider
            assert "smtp_port" in provider

    def test_apply_provider_preset(self, test_client):
        resp = test_client.post("/api/mail/provider/gmail")
        assert resp.status_code == 200
        assert "gmail" in resp.json()["message"].lower() or "smtp.gmail.com" in resp.json()["message"]

        cfg = test_client.get("/api/mail/config").json()
        assert cfg["smtp_host"] == "smtp.gmail.com"
        assert cfg["smtp_port"] == 587

    def test_apply_unknown_provider_404(self, test_client):
        resp = test_client.post("/api/mail/provider/nonexistent")
        assert resp.status_code == 404


class TestMailVorlagen:
    """CRUD for /api/mail/vorlagen"""

    def test_get_vorlagen(self, test_client):
        resp = test_client.get("/api/mail/vorlagen")
        assert resp.status_code == 200
        vorlagen = resp.json()
        assert len(vorlagen) >= 2

    def test_vorlagen_standard_first(self, test_client):
        vorlagen = test_client.get("/api/mail/vorlagen").json()
        # Standard vorlage should be first
        assert vorlagen[0]["ist_standard"] == 1

    def test_get_single_vorlage(self, test_client):
        resp = test_client.get("/api/mail/vorlagen/1")
        assert resp.status_code == 200
        v = resp.json()
        assert v["name"] == "Arbeitsankuendigung"
        assert "{belegenheit}" in v["betreff"]

    def test_get_nonexistent_vorlage_404(self, test_client):
        resp = test_client.get("/api/mail/vorlagen/999")
        assert resp.status_code == 404

    def test_create_vorlage(self, test_client):
        resp = test_client.post("/api/mail/vorlagen", json={
            "name": "Test-Vorlage",
            "betreff": "Test: {belegenheit}",
            "text_body": "Hallo {empfaenger_name}",
            "kategorie": "Test",
            "ist_standard": 0
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "created"
        new_id = resp.json()["id"]

        # Verify
        v = test_client.get(f"/api/mail/vorlagen/{new_id}").json()
        assert v["name"] == "Test-Vorlage"

    def test_update_vorlage(self, test_client):
        resp = test_client.put("/api/mail/vorlagen/2", json={
            "name": "Updated Fertigmeldung",
            "betreff": "Fertig - {belegenheit}",
            "text_body": "Alles erledigt.",
            "kategorie": "Abschluss",
            "ist_standard": 0
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "updated"

    def test_delete_vorlage(self, test_client):
        # Create one to delete
        create = test_client.post("/api/mail/vorlagen", json={
            "name": "Zum Loeschen",
            "betreff": "X",
            "text_body": "X"
        })
        del_id = create.json()["id"]
        resp = test_client.delete(f"/api/mail/vorlagen/{del_id}")
        assert resp.status_code == 200
        assert resp.json()["status"] == "deleted"

        # Verify deleted
        resp = test_client.get(f"/api/mail/vorlagen/{del_id}")
        assert resp.status_code == 404

    def test_delete_nonexistent_404(self, test_client):
        resp = test_client.delete("/api/mail/vorlagen/999")
        assert resp.status_code == 404


class TestContacts:
    """GET /api/contacts/{kunde_id}"""

    def test_get_contacts(self, test_client):
        resp = test_client.get("/api/contacts/1")
        assert resp.status_code == 200
        contacts = resp.json()
        assert len(contacts) >= 2
        emails = [c["email"] for c in contacts]
        assert "mueller@test.de" in emails
        assert "schmidt@test.de" in emails

    def test_contacts_with_liegenschaft_filter(self, test_client):
        resp = test_client.get("/api/contacts/1?liegenschaft_id=1")
        assert resp.status_code == 200
        contacts = resp.json()
        # Should include liegenschaft-specific + global contacts
        assert len(contacts) >= 1

    def test_empty_contacts(self, test_client):
        resp = test_client.get("/api/contacts/999")
        assert resp.status_code == 200
        assert resp.json() == []


class TestMitarbeiter:
    """CRUD for /api/mitarbeiter"""

    def test_get_active_mitarbeiter(self, test_client):
        resp = test_client.get("/api/mitarbeiter")
        assert resp.status_code == 200
        workers = resp.json()
        # Only active workers
        for w in workers:
            assert w["ist_aktiv"] == 1
        names = [w["name"] for w in workers]
        assert "Aleksandar" in names
        assert "Max" in names
        assert "Inaktiv" not in names

    def test_get_all_mitarbeiter(self, test_client):
        resp = test_client.get("/api/mitarbeiter/all")
        assert resp.status_code == 200
        workers = resp.json()
        names = [w["name"] for w in workers]
        assert "Inaktiv" in names  # Includes inactive

    def test_create_mitarbeiter(self, test_client):
        resp = test_client.post("/api/mitarbeiter", json={
            "name": "Neuer Arbeiter",
            "email": "neu@test.de",
            "telefon": "0171-999",
            "signatur": "Gruss Neuer"
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "created"

    def test_create_duplicate_mitarbeiter_fails(self, test_client):
        resp = test_client.post("/api/mitarbeiter", json={
            "name": "Aleksandar",
            "email": "dupe@test.de"
        })
        assert resp.status_code == 400

    def test_update_mitarbeiter(self, test_client):
        resp = test_client.put("/api/mitarbeiter/1", json={
            "name": "Aleksandar",
            "email": "aleks-neu@test.de",
            "telefon": "0170-9999",
            "signatur": "Neue Signatur",
            "ist_aktiv": 1
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "updated"

    def test_delete_mitarbeiter(self, test_client):
        # Delete inactive worker
        resp = test_client.delete("/api/mitarbeiter/3")
        assert resp.status_code == 200
        assert resp.json()["status"] == "deleted"


class TestMailHistorie:
    """GET /api/mail/historie"""

    def test_get_empty_historie(self, test_client):
        resp = test_client.get("/api/mail/historie")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestSendMail:
    """POST /api/send_mail - Template-Rendering und Preview"""

    def test_send_mail_preview_mode(self, test_client):
        """Without valid SMTP, should return preview/mailto."""
        # Reset config to have no password
        test_client.put("/api/mail/config", json={
            "smtp_host": "smtp.test.de",
            "smtp_port": 587,
            "smtp_user": "",
            "smtp_pass": "",
            "smtp_from": ""
        })

        resp = test_client.post("/api/send_mail", json={
            "kunde_name": "Kaifu",
            "belegenheit": "Musterstrasse 10",
            "stadtteil": "Eimsbuettel",
            "empfaenger_email": "test@example.com",
            "empfaenger_name": "Herr Test",
            "arbeiten": ["Rasenmaehen", "Heckenschnitt"],
            "mitarbeiter": "Aleksandar",
            "vorlage_id": 1
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "preview"
        assert "mailto" in data
        assert "test@example.com" in data["to"]

    def test_send_mail_template_placeholders(self, test_client):
        """Verify placeholders are replaced in email body."""
        test_client.put("/api/mail/config", json={
            "smtp_host": "smtp.test.de",
            "smtp_port": 587,
            "smtp_user": "",
            "smtp_pass": ""
        })

        resp = test_client.post("/api/send_mail", json={
            "kunde_name": "Kaifu",
            "belegenheit": "Testweg 5",
            "empfaenger_email": "test@example.com",
            "empfaenger_name": "Herr Mueller",
            "arbeiten": ["Rasenmaehen"],
            "vorlage_id": 1
        })
        data = resp.json()
        body = data.get("email_body", "")
        # Placeholders should be replaced
        assert "{empfaenger_name}" not in body
        assert "{arbeiten_liste}" not in body
        assert "Herr Mueller" in body
        assert "Rasenmaehen" in body

    def test_send_mail_with_cc_bcc(self, test_client):
        test_client.put("/api/mail/config", json={
            "smtp_host": "x", "smtp_port": 587,
            "smtp_user": "", "smtp_pass": "",
            "default_cc": "default-cc@test.de"
        })

        resp = test_client.post("/api/send_mail", json={
            "kunde_name": "K",
            "belegenheit": "B",
            "empfaenger_email": "to@test.de",
            "arbeiten": ["A"],
            "cc": "extra-cc@test.de",
            "bcc": "secret@test.de"
        })
        data = resp.json()
        # CC should merge request + default
        assert "default-cc@test.de" in data.get("cc", "")
        assert "extra-cc@test.de" in data.get("cc", "")
        assert "secret@test.de" in data.get("bcc", "")

    def test_send_mail_nonexistent_vorlage_404(self, test_client):
        resp = test_client.post("/api/send_mail", json={
            "kunde_name": "K",
            "belegenheit": "B",
            "empfaenger_email": "to@test.de",
            "arbeiten": ["A"],
            "vorlage_id": 9999
        })
        assert resp.status_code == 404

    def test_send_mail_saves_to_historie(self, test_client):
        test_client.put("/api/mail/config", json={
            "smtp_host": "x", "smtp_port": 587,
            "smtp_user": "", "smtp_pass": ""
        })

        test_client.post("/api/send_mail", json={
            "kunde_name": "Altoba",
            "belegenheit": "Beispielplatz 1",
            "empfaenger_email": "hist@test.de",
            "arbeiten": ["Baumschnitt"]
        })

        hist = test_client.get("/api/mail/historie").json()
        assert len(hist) >= 1
        # Find our specific entry (may not be first due to test order)
        found = any(h["empfaenger"] == "hist@test.de" and h["status"] == "vorschau" for h in hist)
        assert found, "Mail an hist@test.de nicht in Historie gefunden"


class TestOAuthStatus:
    """GET /api/mail/oauth/status"""

    def test_oauth_not_connected(self, test_client):
        resp = test_client.get("/api/mail/oauth/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["connected"] is False

    def test_oauth_disconnect(self, test_client):
        resp = test_client.post("/api/mail/oauth/disconnect")
        assert resp.status_code == 200
        assert resp.json()["status"] == "disconnected"
