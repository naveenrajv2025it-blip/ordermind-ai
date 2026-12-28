import json
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter
from sarvamai.core.api_error import ApiError

from main import app
from operations import protect
from sarvam_service import SarvamService, get_service
from test_ai import wav


class OwnerTests(TestCase):
    def setUp(self):
        from fastapi import HTTPException
        refs = {}

        def lookup(ticket, kind):
            if (ticket, kind) not in refs:
                raise HTTPException(404)
            return refs[ticket, kind]

        self.enterContext(patch("owner_tools.lookup", lookup))
        self.enterContext(patch("owner_tools.remember", lambda t, k, j, target=None: refs.update({(t, k): (j, target)})))
        app.dependency_overrides[protect] = lambda: None
        self.addCleanup(app.dependency_overrides.pop, protect)
        self.sdk = Mock()
        self.service = SarvamService(self.sdk)
        app.dependency_overrides[get_service] = lambda: self.service
        self.addCleanup(app.dependency_overrides.pop, get_service)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_translation(self):
        self.sdk.text.translate.return_value = SimpleNamespace(translated_text="Two cakes", source_language_code="ta-IN")
        body = {"text": "இரண்டு கேக்குகள்", "target": "en-IN"}
        for change in ({"target": "zz"}, {"text": " "}, {"source": "en-IN"}):
            self.assertEqual(self.client.post("/api/ai/translate", json=body | change).status_code, 422)
        self.sdk.text.translate.assert_not_called()
        self.assertEqual(self.client.post("/api/ai/translate", json=body).json()["translation"], "Two cakes")
        self.assertEqual(self.sdk.text.translate.call_args.kwargs["model"], "sarvam-translate:v1")

        self.assertEqual(self.sdk.text.translate.call_args.kwargs["source_language_code"], "ta-IN")

    def test_ambiguous_translation_source_never_billed(self):
        for text in ("two milk buns", "\u0926\u094b", "\u0ba4\u0c15"):
            result = self.client.post("/api/ai/translate", json={"text": text, "target": "en-IN"})
            self.assertEqual(result.status_code, 422)
        self.sdk.text.translate.assert_not_called()

    def test_dictate(self):
        for data in [b"junk", wav(31)]:
            self.assertEqual(self.client.post("/api/ai/dictate", files={"file": ("x.wav", data)}).status_code, 422)
        self.sdk.dictate.transcribe.assert_not_called()
        for degraded in [None, "timeout"]:
            self.sdk.dictate.transcribe.return_value = SimpleNamespace(text="Check flour.", degraded=degraded)
            result = self.client.post("/api/ai/dictate", files={"file": ("x.wav", wav(1))},
                                      data={"language_code": "od-IN"})
            self.assertEqual(result.json(), {"text": "Check flour.", "raw": bool(degraded)})
            self.assertEqual(self.sdk.dictate.transcribe.call_args.kwargs["language_code"], "or-IN")

    def test_invoice_limits(self):
        writer = PdfWriter()
        for _ in range(2):
            writer.add_blank_page(width=200, height=200)
        pdf = BytesIO()
        writer.write(pdf)
        for data, code in [(pdf.getvalue(), 422), (b"bad", 422), (bytes(5242881), 413)]:
            response = self.client.post("/api/ai/invoice", files={"file": ("test.pdf", data)})
            self.assertEqual(response.status_code, code)
        self.assertFalse(self.sdk.mock_calls)

    def test_invoice_review(self):
        buf = BytesIO()
        Image.new("RGB", (50, 50)).save(buf, "PNG")
        doc = self.sdk.doc_ai
        doc.extract.return_value.job_id = "private-id"
        response = self.client.post("/api/ai/invoice", files={"file": ("test.png", buf.getvalue())})
        self.assertEqual(response.status_code, 202)
        self.assertNotIn("private-id", response.text)
        self.assertEqual(self.client.get(f"/api/ai/invoice/{uuid4()}").status_code, 404)
        path = "/api/ai/invoice/" + response.json()["ticket"]
        doc.get_status.return_value.status = "processing"
        self.assertEqual(self.client.get(path).json(), {"status": "pending"})
        doc.get_status.return_value.status = "partially_completed"
        self.assertEqual(self.client.get(path).status_code, 502)
        doc.get_status.return_value.status = "completed"
        doc.get_results.return_value.result = {"items": [{"name": "Flour", "unit": "kg"}]}
        result = self.client.get(path).json()
        self.assertEqual(result["status"], "draft")
        self.assertIsNone(result["items"][0]["quantity"])
        doc.get_results.return_value.result = {"items": [{"quantity": -1}]}
        self.assertEqual(self.client.get(path).status_code, 502)
        doc.extract.assert_called_once()

    def test_advice_only(self):
        body = {"text": "Please cancel this order"}
        answer = SimpleNamespace(choice="urgent", probabilities={"urgent": 0.8})
        self.sdk.decisions.create.return_value.answers = {"priority": answer}
        result = self.client.post("/api/ai/priority", json=body)
        self.assertEqual(result.json(), {"advice": "urgent", "probability": 0.8})
        answer.choice = "cancel"
        self.assertEqual(self.client.post("/api/ai/priority", json=body).status_code, 502)
        self.sdk.decisions.create.side_effect = ApiError(status_code=403, body="private")
        result = self.client.post("/api/ai/priority", json=body)
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private", result.text)

    @patch("owner_tools.shortages")
    @patch("owner_tools.get_service")
    def test_constrained_purchase(self, service, shortages):
        service.return_value = self.service
        shortages.return_value = []
        path = "/api/ai/purchase-list"
        self.assertEqual(self.client.post(path).json(), {"items": []})
        service.assert_not_called()
        shortages.return_value = [dict(name="Milk", shortage=Decimal("12.345678"), unit="ml")]
        choice = Mock(finish_reason="stop")
        self.sdk.chat.completions_v2.return_value.choices = [choice]
        line = dict(index=0, section="Dairy")
        for lines in [[], [line, line], [line | {"quantity": 500}], [line | {"index": -1}],
                      [line | {"section": "Produce"}]]:
            choice.message.content = json.dumps({"lines": lines})
            self.assertEqual(self.client.post(path).status_code, 502)
        choice.message.content = json.dumps({"lines": [line]})
        result = self.client.post(path)
        self.assertEqual(result.json()["items"][0]["quantity"], "12.345678")
        self.assertEqual(self.sdk.chat.completions_v2.call_args.kwargs["model"], "gemma4")
