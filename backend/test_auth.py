import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from main import app


class OwnerBoundary(unittest.TestCase):
    def setUp(self):
        self.owner = str(uuid4())
        self.enterContext(patch.dict(os.environ, SUPABASE_URL="https://example.test",
                                     SUPABASE_PUBLISHABLE_KEY="sb_publishable_test",
                                     SUPABASE_OWNER_ID=self.owner))
        self.client = self.enterContext(TestClient(app))
        self.get = self.enterContext(patch("owner_auth.httpx.AsyncClient.get"))
        self.headers = {"Authorization": "Bearer test-session"}

    def reply(self, status, body):
        self.get.return_value = httpx.Response(status, json=body,
            request=httpx.Request("GET", "https://example.test/auth/v1/user"))

    def test_all_private_routes(self):
        self.reply(200, {"id": str(uuid4()), "user_metadata": {"id": self.owner}})
        for path, methods in app.openapi()["paths"].items():
            if path in ("/health", "/api/auth/config"):
                continue
            for method in methods:
                with self.subTest(method=method, path=path):
                    self.assertEqual(self.client.request(method, path).status_code, 401)
                    self.assertEqual(self.client.request(method, path, headers=self.headers).status_code, 403)

    def test_token_verified_each_request(self):
        self.reply(200, {"id": self.owner})
        response = self.client.get("/api/auth/owner", headers=self.headers)
        self.assertEqual(response.json(), {"id": self.owner})
        self.get.assert_awaited_once_with("https://example.test/auth/v1/user",
            headers={"apikey": "sb_publishable_test", **self.headers})
        self.reply(401, {})
        self.assertEqual(self.client.get("/api/orders", headers=self.headers).status_code, 401)
        self.reply(200, {"id": self.owner, "is_anonymous": True})
        self.assertEqual(self.client.get("/api/orders", headers=self.headers).status_code, 403)
        self.reply(500, {"message": "private"})
        response = self.client.post("/api/inventory/receive", headers=self.headers)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)

    def test_config_fails_closed(self):
        self.assertEqual(set(self.client.get("/api/auth/config").json()), {"url", "publishableKey"})
        for field, value in [("SUPABASE_OWNER_ID", ""), ("SUPABASE_PUBLISHABLE_KEY", "sb_secret_test")]:
            with patch.dict(os.environ, {field: value}):
                self.assertEqual(self.client.get("/api/auth/config").status_code, 503)
                self.assertEqual(self.client.get("/api/orders", headers=self.headers).status_code, 503)
        self.get.assert_not_called()
