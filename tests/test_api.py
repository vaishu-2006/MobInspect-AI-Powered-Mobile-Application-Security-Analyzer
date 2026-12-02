import io
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import database
from backend.app import create_app
from backend.mobsf_service import MobSFClient
from backend.mobsf_service import MobSFError
from backend.report_service import build_pdf
from backend.scan_service import normalize_report


class MobInspectApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": root / "test.db",
                "UPLOAD_DIR": root / "uploads",
                "MAX_CONTENT_LENGTH": 1024,
                "MAX_UPLOAD_MB": 1,
                "MOBSF_URL": "",
                "MOBSF_API_KEY": "",
                "CORS_ORIGINS": "http://127.0.0.1:5000",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def upload(self, filename="sample.apk", content=b"test package"):
        return self.client.post(
            "/api/upload",
            data={"file": (io.BytesIO(content), filename)},
            content_type="multipart/form-data",
        )

    def test_upload_rejects_unsupported_and_empty_files(self):
        unsupported = self.upload("sample.zip")
        empty = self.upload("sample.ipa", b"")
        oversized = self.upload("large.apk", b"x" * 2048)
        self.assertEqual(unsupported.status_code, 415)
        self.assertIn("Unsupported", unsupported.get_json()["error"])
        self.assertEqual(empty.status_code, 400)
        self.assertEqual(oversized.status_code, 413)

    def test_upload_uses_random_storage_name_and_records_history(self):
        response = self.upload("my app.apk")
        self.assertEqual(response.status_code, 201)
        payload = response.get_json()
        record = database.get_scan(self.app.config["DATABASE_PATH"], payload["scan_id"])
        self.assertEqual(record["status"], "uploaded")
        self.assertNotIn("my", Path(record["stored_path"]).name)

    def test_scan_requires_mobsf_configuration(self):
        upload = self.upload().get_json()
        response = self.client.post("/api/scan", json={"scan_id": upload["scan_id"]})
        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.get_json()["error"])

    def test_results_and_report_are_available_after_real_report_normalization(self):
        upload = self.upload("sample.apk").get_json()
        scan_id = upload["scan_id"]
        record = database.get_scan(self.app.config["DATABASE_PATH"], scan_id)
        result = normalize_report(
            {
                "app_name": "Sample app",
                "package_name": "org.example.sample",
                "version_name": "1.2",
                "manifest_analysis": {
                    "debuggable": {
                        "severity": "high",
                        "description": "Debug mode is enabled.",
                        "file_path": "AndroidManifest.xml",
                        "recommendation": "Disable debuggable in release builds.",
                    },
                    "not_a_finding": {"severity": "secure", "description": "Nothing to report"},
                },
            },
            record["original_name"],
            record["platform"],
            record["created_at"],
        )
        database.update_scan(
            self.app.config["DATABASE_PATH"],
            scan_id,
            status="completed",
            result_json=json.dumps(result),
            mobsf_hash="mob-sf-hash",
        )
        response = self.client.get("/api/results/" + scan_id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["total_findings"], 1)
        self.assertEqual(response.get_json()["findings"][0]["severity"], "High")
        pdf = self.client.get("/api/report/" + scan_id)
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.mimetype, "application/pdf")
        self.assertTrue(pdf.data.startswith(b"%PDF"))
        history = self.client.get("/api/history").get_json()["scans"]
        self.assertEqual(history[0]["total_findings"], 1)
        dashboard = self.client.get("/api/dashboard").get_json()
        self.assertEqual(dashboard["applications_scanned"], 1)
        self.assertEqual(dashboard["average_security_score"], result["security_score"])
        self.assertEqual(dashboard["severity_counts"]["High"], 1)

    def test_scan_worker_completes_using_mobsf_report(self):
        self.app.config.update(MOBSF_URL="http://mobsf.local", MOBSF_API_KEY="test-key")
        upload = self.upload("sample.ipa").get_json()
        with patch.object(
            MobSFClient,
            "upload_and_scan",
            return_value=(
                "real-hash",
                {"app_name": "iOS Sample", "security_analysis": {"weak_crypto": {
                    "severity": "medium", "description": "Weak cryptography detected."
                }}},
            ),
        ):
            start = self.client.post("/api/scan", json={"scan_id": upload["scan_id"]})
            self.assertEqual(start.status_code, 202)
            for _ in range(50):
                status = self.client.get("/api/scan/" + upload["scan_id"]).get_json()
                if status["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.02)
        self.assertEqual(status["status"], "completed")
        self.assertEqual(self.client.get("/api/results/" + upload["scan_id"]).get_json()["counts"]["Medium"], 1)

    def test_health_never_reports_unconfigured_mobsf_as_connected(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["mobsf"], "not_configured")

    def test_mobsf_authentication_failure_is_safe_and_explicit(self):
        class UnauthorizedResponse:
            ok = False
            status_code = 401

        with patch("backend.mobsf_service.requests.request", return_value=UnauthorizedResponse()):
            client = MobSFClient("http://mobsf.local", "never-return-this-key")
            with self.assertRaisesRegex(MobSFError, "rejected the API key"):
                client.check_health()

    def test_failed_mobsf_scan_is_not_returned_as_successful_results(self):
        self.app.config.update(MOBSF_URL="http://mobsf.local", MOBSF_API_KEY="test-key")
        upload = self.upload("failed.apk").get_json()
        with patch.object(MobSFClient, "upload_and_scan", side_effect=MobSFError("MobSF timed out.")):
            self.client.post("/api/scan", json={"scan_id": upload["scan_id"]})
            for _ in range(50):
                status = self.client.get("/api/scan/" + upload["scan_id"]).get_json()
                if status["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.02)
        self.assertEqual(status["status"], "failed")
        results = self.client.get("/api/results/" + upload["scan_id"])
        self.assertEqual(results.status_code, 502)
        self.assertEqual(results.get_json()["error"], "MobSF timed out.")


if __name__ == "__main__":
    unittest.main()
