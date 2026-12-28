"""Offline provider contracts. Authorization across all routes is tested in test_auth."""
import os
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from main import app
from operations import protect
from test_ai import wav


class PhaseSix(TestCase):
    def setUp(self):
        from fastapi import HTTPException
        refs = {}

        def lookup(ticket, kind):
            if (ticket, kind) not in refs:
                raise HTTPException(404)
            return refs[ticket, kind]

        self.enterContext(patch("dubbing.lookup", lookup))
        self.enterContext(patch("dubbing.remember", lambda t, k, j, target=None: refs.update({(t, k): (j, target)})))
        app.dependency_overrides[protect] = lambda: None
        self.addCleanup(app.dependency_overrides.pop, protect)
        self.client = self.enterContext(TestClient(app))
        self.enterContext(patch.dict(os.environ, SARVAM_API_KEY="test-only",
                                     SARVAM_COWORK_AGENT_ID="ag_test", SARVAM_VOICE_API_KEY="",
                                     SARVAM_VOICE_APP_ID="intake", SARVAM_VOICE_ORG_ID="org",
                                     SARVAM_VOICE_WORKSPACE_ID="workspace", SARVAM_VOICE_VERSION="3"))

    def dub(self, target="od-IN", seconds=2):
        return self.client.post("/api/ai/dubs", data={"source": "en-IN", "target": target},
                                files={"file": ("clip.wav", wav(seconds))})

    @patch("dubbing.provider")
    def test_validate_before_create(self, provider):
        self.assertEqual(self.dub("en-IN").status_code, 422)
        self.assertEqual(self.dub("invalid").status_code, 422)
        self.assertEqual(self.dub(seconds=11).status_code, 422)
        self.assertEqual(self.client.get(f"/api/ai/dubs/{uuid4()}").status_code, 404)
        provider.assert_not_called()

    @patch("dubbing.httpx.stream")
    @patch("dubbing.httpx.put")
    @patch("dubbing.provider")
    def test_dub_lifecycle(self, provider, put, stream):
        url = "https://saas-prod-studio-app.s3.amazonaws.com/media?private"
        provider.side_effect = [{"job_id": "dub_1", "upload_url": url}, {},
                                {"status": "queued"}, {"status": "completed"}, {"exports": []},
                                {"status": "completed"}, {"exports": [{"target_language": "or-IN",
                                "status": "completed", "export_type": "audio", "download_url": url}]}]
        response = self.dub()
        self.assertEqual(response.status_code, 202)
        self.assertNotIn("private", response.text)
        options = provider.call_args_list[0].kwargs["json"]
        self.assertEqual(options["target_langs"], ["or-IN"])
        self.assertFalse(options["voice_cloning"])
        self.assertNotIn("api-subscription-key", put.call_args.kwargs["headers"])
        path = "/api/ai/dubs/" + response.json()["ticket"]
        self.assertEqual(self.client.get(path).json()["status"], "queued")
        self.assertEqual(self.client.get(path).json()["status"], "exporting")
        stream.return_value.__enter__.return_value.iter_bytes.return_value = [wav(2)]
        self.assertEqual(self.client.get(path).content, wav(2))

    @patch("dubbing.httpx.put")
    @patch("dubbing.provider", return_value={"job_id": "dub", "upload_url": "https://example.test/private"})
    def test_reject_untrusted_storage(self, provider, put):
        self.assertEqual(self.dub().status_code, 502)
        put.assert_not_called()

    @patch("agents.call")
    def test_pinned_voice_session(self, call):
        call.return_value = {"url": "wss://example.test/session", "reference_id": "ref", "extra": "private"}
        path = "/api/ai/voice/orgs/bakery/workspaces/owner/apps/intake/url"
        result = self.client.get(path + "?version=5&interaction_type=chat")
        self.assertEqual(set(result.json()), {"url", "reference_id"})
        self.assertEqual(call.call_args.kwargs["params"], {"interaction_type": "call", "version": "3"})
        with patch.dict(os.environ, SARVAM_VOICE_APP_ID=""):
            self.assertEqual(self.client.get(path).status_code, 503)
        self.assertEqual(call.call_count, 1)

    @patch("agents.workload")
    @patch("agents.cowork")
    def test_no_visible_agent_or_orders(self, cowork, work):
        cowork.return_value = {"total": 0, "data": []}
        self.assertEqual(self.client.post("/api/ai/cowork/tasks").status_code, 503)
        work.assert_not_called()
        cowork.side_effect = [{"total": 1, "data": [{}]}, {"id": "ag_test"}]
        work.return_value = None
        self.assertEqual(self.client.post("/api/ai/cowork/tasks").json()["text"], "")
        self.assertTrue(all(c.args[0] == "GET" for c in cowork.call_args_list))

    @patch("agents.workload", return_value={"pending_orders": 1, "shortages": [["Flour", "45", "g"]]})
    @patch("agents.cowork")
    def test_task_draft(self, cowork, work):
        cowork.side_effect = [{"total": 1, "data": [{}]}, {"id": "ag_test"}, {"id": "session"},
                              {"responseId": "turn"}, {"status": "completed"},
                              {"output": [{"parts": [{"type": "text", "text": "Check 45 g flour"}]}]}]
        result = self.client.post("/api/ai/cowork/tasks")
        self.assertEqual(result.json()["text"], "Check 45 g flour")
        self.assertIn("Flour", str(cowork.call_args_list[3].kwargs))

    @patch("agents.httpx.request", return_value=httpx.Response(403, text="private"))
    def test_agent_error_is_redacted(self, request):
        result = self.client.get("/api/ai/cowork/access")
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private", result.text)
