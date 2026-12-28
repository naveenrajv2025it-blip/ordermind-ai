"""Offline route and service checks. No Sarvam credentials or credits needed."""
import base64
import json
import unittest
import wave
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from fastapi.testclient import TestClient
from sarvamai.core.api_error import ApiError

from main import app
from operations import protect
from languages import LANGUAGES
from sarvamai import SarvamAI
from sarvam_service import SarvamService, get_service


def wav(seconds):
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(b"\x10\x00" * 16000 * seconds)
    return buffer.getvalue()


class OfflineTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[protect] = lambda: None
        self.addCleanup(app.dependency_overrides.pop, protect)
        self.sdk = Mock()
        app.dependency_overrides[get_service] = lambda: SarvamService(self.sdk)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(app.dependency_overrides.pop, get_service, None)

    def test_health_and_cors(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        origin = "http://127.0.0.1:5173"
        response = self.client.options("/api/ai/speak", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertEqual(response.headers["access-control-allow-origin"], origin)

    def test_validation_before_billing(self):
        for text in ["   ", "a" * 2001]:
            self.assertEqual(self.client.post("/api/ai/parse-order", json={"text": text}).status_code, 422)
        for text, code in [("cake", "xx-IN"), (" ", "ta-IN"), ("x" * 1001, "en-IN")]:
            response = self.client.post("/api/ai/speak", json={"text": text, "language_code": code})
            self.assertEqual(response.status_code, 422)
        for name, data, status in [
            ("x.exe", wav(1), 415), ("x.wav", b"", 422), ("x.wav", b"junk", 422),
            ("x.wav", wav(31), 422), ("x.wav", bytes(10485761), 413),
            ("x.wav", bytes(11000000), 413),
        ]:
            result = self.client.post("/api/ai/transcribe", files={"file": (name, data)})
            self.assertEqual(result.status_code, status)
        self.assertFalse(self.sdk.mock_calls)

    def test_speech(self):
        clip = wav(1)
        self.sdk.text_to_speech.convert.return_value.audios = [base64.b64encode(clip)]
        self.sdk.speech_to_text.transcribe.return_value = SimpleNamespace(
            transcript="இரண்டு cakes", language_code="ta-IN")
        response = self.client.post("/api/ai/speak", json={"text": "இரண்டு cakes", "language_code": "ta-IN"})
        self.assertEqual(response.content, clip)
        result = self.client.post("/api/ai/transcribe", files={"file": ("clip.wav", clip)})
        self.assertEqual(self.sdk.speech_to_text.transcribe.call_args.kwargs["file"],
                         ("clip.wav", clip, "audio/wav"))
        self.assertEqual(result.json(), {"transcript": "இரண்டு cakes", "language_code": "ta-IN"})

    def test_voice_requests_offline(self):
        clip = wav(1)

        def reply(request):
            body = json.loads(request.content)
            self.assertEqual(body["speaker"], LANGUAGES[code]["speaker"])
            self.assertEqual(body["language_code"], code)
            self.assertEqual(body["model"], "bulbul:v4-flash")
            return httpx.Response(200, json={"request_id": "offline", "audios": [base64.b64encode(clip).decode()]})

        with httpx.Client(transport=httpx.MockTransport(reply)) as transport:
            sdk = SarvamAI(api_subscription_key="offline", httpx_client=transport)
            app.dependency_overrides[get_service] = lambda: SarvamService(sdk)
            for code, locale in LANGUAGES.items():
                with self.subTest(code=code):
                    result = self.client.post("/api/ai/speak", json={"language_code": code, "text": locale["confirm"]})
                    self.assertEqual(result.status_code, 200, result.text[:80])
                    self.assertEqual(result.content, clip)

    def test_order_and_clarification(self):
        order = dict(items=[dict(product_name="buns", quantity=None, unit=None, instructions=None)],
                     customer=dict(name="Maya", phone="1234567890", email=None),
                     delivery=dict(method="delivery", address=None, date="tomorrow", time=None, instructions=None),
                     special_instructions=[], needs_clarification=False, clarification_questions=[])
        choice = Mock(finish_reason="stop")
        self.sdk.chat.completions_v2.return_value.choices = [choice]
        for text in ["Buns for Maya", "பன்கள் வேண்டும்", "Buns venum"]:
            choice.message.content = json.dumps(order)
            result = self.client.post("/api/ai/parse-order", json={"text": text}).json()
            self.assertTrue(result["needs_clarification"])
            self.assertEqual(len(result["clarification_questions"]), 2)
            self.assertIsNone(result["items"][0]["quantity"])
        order["items"][0]["quantity"] = -1
        for invalid in ["garbage", "{}", json.dumps(order)]:
            choice.message.content = invalid
            self.assertEqual(self.client.post("/api/ai/parse-order", json={"text": "Buns"}).status_code, 502)

    def test_upstream_failures(self):
        for error, status in [(httpx.ReadTimeout("private"), 504), (httpx.ConnectError("private"), 502),
                              (ApiError(status_code=429, body="private"), 429),
                              (ApiError(status_code=403, body="private"), 503)]:
            self.sdk.chat.completions_v2.side_effect = error
            response = self.client.post("/api/ai/parse-order", json={"text": "Two buns"})
            self.assertEqual(response.status_code, status)
            self.assertNotIn("private", response.text)
        self.sdk.text_to_speech.convert.return_value.audios = ["invalid"]
        self.assertEqual(self.client.post("/api/ai/speak", json={"text": "Buns", "language_code": "en-IN"}).status_code, 502)

    @patch.dict("os.environ", SARVAM_API_KEY="")
    def test_missing_key(self):
        app.dependency_overrides.pop(get_service)
        get_service.cache_clear()
        self.assertEqual(self.client.post("/api/ai/parse-order", json={"text": "Two buns"}).status_code, 503)
