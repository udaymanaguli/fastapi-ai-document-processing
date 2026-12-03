import unittest
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app import InvalidPDF, app, extract, summarize


class DocumentTests(unittest.TestCase):
    def test_non_pdf_rejected(self):
        with TestClient(app) as client:
            response = client.post("/documents", files={"file": ("sample.pdf", b"hello")})
        self.assertEqual(response.status_code, 415)

    def test_accepted_response_points_to_status(self):
        with patch("app.connect") as connect, patch("app.BUCKET", None):
            with TestClient(app) as client:
                response = client.post("/documents", files={"file": ("sample.pdf", b"%PDF-demo")})
            connect.return_value.__enter__.return_value.execute.assert_called_once()
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.headers["Location"], "/jobs/" + response.json()["id"])

    def test_missing_job(self):
        with patch("app.connect") as connect:
            connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = None
            with TestClient(app) as client:
                response = client.get(f"/jobs/{uuid4()}")
        self.assertEqual(response.status_code, 404)

    def test_textless_pdf_rejected(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        data = BytesIO()
        writer.write(data)
        with self.assertRaises(InvalidPDF):
            extract(data.getvalue())

    def test_demo_mode(self):
        with patch.dict("os.environ", {"SUMMARY_MODE": "demo"}):
            self.assertEqual(summarize("sample"), "Demo extract (no LLM): sample")
