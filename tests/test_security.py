"""
Sicherheitstests für das Gartenpflege-System
=============================================
Testet Path-Traversal, Upload-Validation, XSS, SQL-Injection, CORS
"""
import pytest
import io


class TestPathTraversal:
    """Path-Traversal Angriffe auf verschiedene Endpoints."""

    def test_photo_path_traversal(self, test_client):
        """Kein Zugriff auf Dateien außerhalb des Upload-Ordners."""
        attacks = [
            "../../../etc/passwd",
            "..\\..\\..\\windows\\system32\\config\\sam",
            "....//....//etc/passwd",
            "%2e%2e%2f%2e%2e%2f",
        ]
        for attack in attacks:
            resp = test_client.get(f"/uploads/fotos/{attack}")
            assert resp.status_code in [400, 404], f"Path-Traversal nicht blockiert: {attack}"

    def test_backup_verify_path_traversal(self, test_client):
        attacks = ["../../data/Master.db", "..\\..\\data\\Master.db"]
        for attack in attacks:
            resp = test_client.get(f"/api/backup/verify/{attack}")
            assert resp.status_code in [400, 404], f"Backup Path-Traversal nicht blockiert: {attack}"

    def test_backup_delete_path_traversal(self, test_client):
        attacks = ["../../data/Master.db", "..\\..\\backend\\main.py"]
        for attack in attacks:
            resp = test_client.delete(f"/api/backup/{attack}")
            assert resp.status_code in [400, 404], f"Backup-Delete Path-Traversal nicht blockiert: {attack}"


class TestUploadValidation:
    """Datei-Upload Sicherheit."""

    def test_reject_exe_upload(self, test_client):
        files = {"file": ("evil.exe", io.BytesIO(b"MZ\x90\x00"), "application/x-msdownload")}
        resp = test_client.post("/api/upload_photo?property_id=1&mitarbeiter=test", files=files)
        assert resp.status_code in [400, 415, 422]

    def test_reject_php_upload(self, test_client):
        files = {"file": ("shell.php", io.BytesIO(b"<?php system($_GET['cmd']); ?>"), "text/php")}
        resp = test_client.post("/api/upload_photo?property_id=1&mitarbeiter=test", files=files)
        assert resp.status_code in [400, 415, 422]

    def test_reject_bat_upload(self, test_client):
        files = {"file": ("virus.bat", io.BytesIO(b"del /s /q C:\\*"), "application/x-bat")}
        resp = test_client.post("/api/upload_photo?property_id=1&mitarbeiter=test", files=files)
        assert resp.status_code in [400, 415, 422]

    def test_accept_jpg_upload(self, test_client):
        # Minimales JPEG (JFIF header)
        jpg_header = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9'
        files = {"file": ("photo.jpg", io.BytesIO(jpg_header), "image/jpeg")}
        resp = test_client.post("/api/upload_photo?property_id=1&mitarbeiter=test", files=files)
        assert resp.status_code == 200

    def test_accept_png_upload(self, test_client):
        # Minimaler PNG header
        png_header = b'\x89PNG\r\n\x1a\n' + b'\x00' * 100
        files = {"file": ("photo.png", io.BytesIO(png_header), "image/png")}
        resp = test_client.post("/api/upload_photo?property_id=1&mitarbeiter=test", files=files)
        assert resp.status_code == 200

    def test_double_extension_blocked(self, test_client):
        """Doppelte Extension wie .jpg.exe muss blockiert werden."""
        files = {"file": ("photo.jpg.exe", io.BytesIO(b"MZ"), "image/jpeg")}
        resp = test_client.post("/api/upload_photo?property_id=1&mitarbeiter=test", files=files)
        assert resp.status_code in [400, 415, 422]


class TestSMTPPasswordMasking:
    """SMTP-Passwort darf nie im Klartext zurückgegeben werden."""

    def test_password_masked_in_config(self, test_client):
        resp = test_client.get("/api/mail/config")
        assert resp.status_code == 200
        config = resp.json()
        smtp_pass = config.get("smtp_pass", "")
        # Passwort muss maskiert oder leer sein
        if smtp_pass:
            assert "***" in smtp_pass or len(smtp_pass) <= 3, \
                "SMTP-Passwort wird im Klartext zurückgegeben!"


class TestSQLInjection:
    """SQL-Injection über verschiedene Eingabe-Vektoren."""

    def test_customer_id_injection(self, test_client):
        """Integer-Felder sollten SQL-Injection automatisch verhindern."""
        resp = test_client.get("/api/properties/1 OR 1=1")
        assert resp.status_code == 422  # FastAPI validiert Integer

    def test_raw_table_injection(self, test_client):
        """Tabellennamen dürfen kein SQL enthalten."""
        resp = test_client.get("/api/raw_table/kunden; DROP TABLE kunden")
        assert resp.status_code == 400

    def test_mail_send_xss_in_subject(self, test_client):
        """Mail-Preview mit XSS im Betreff."""
        resp = test_client.post("/api/send_mail", json={
            "empfaenger": ["test@test.de"],
            "betreff": '<script>alert("xss")</script>',
            "text": "Test",
            "preview": True
        })
        # Sollte funktionieren (Preview), aber XSS darf nicht ausgeführt werden
        assert resp.status_code in [200, 422]


class TestErrorDisclosure:
    """System darf keine internen Details in Fehlermeldungen preisgeben."""

    def test_no_stack_trace_in_404(self, test_client):
        resp = test_client.get("/api/nonexistent")
        assert resp.status_code == 404
        body = resp.text
        assert "Traceback" not in body
        assert "File \"" not in body

    def test_no_db_path_in_errors(self, test_client):
        resp = test_client.get("/api/raw_table/nonexistent")
        body = resp.text
        assert "Master.db" not in body
        assert "C:\\" not in body
        assert "/home/" not in body
