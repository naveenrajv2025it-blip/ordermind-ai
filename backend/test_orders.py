"""Offline tests. PostgreSQL integration runs only against a fresh temporary cluster."""
import os
import json
import secrets
import shutil
import socket
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

import psycopg
from fastapi import HTTPException
from fastapi.testclient import TestClient

from main import app
from operations import protect
from orders import resolve
from sarvam_service import get_service, SarvamService
from test_ai import wav
from schemas import ParsedOrder

SQL = Path(__file__).resolve().parents[1] / "supabase"


def example():
    return {
        "items": [
            dict(product_name="வெண்ணிலா கேக்", quantity=2, unit=None, instructions="Eggless"),
            dict(product_name="Butter Biscuits", quantity=0.5, unit="kg", instructions=None),
        ],
        "customer": dict(name="Maya", email=None, phone=None),
        "delivery": dict(method="pickup", date="tomorrow", time=None, address=None, instructions=None),
        "special_instructions": [], "needs_clarification": False, "clarification_questions": [],
    }


class OrderRules(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[protect] = lambda: None
        self.addCleanup(app.dependency_overrides.pop, protect)

    def test_unavailable(self):
        with patch.dict(os.environ, SUPABASE_DB_URL=""), TestClient(app) as client:
            self.assertEqual(client.get("/api/products").status_code, 503)
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.post("/api/orders", json={}).status_code, 422)

    def test_invalid_items(self):
        products = [dict(id=uuid4(), name="Vanilla Cake", aliases=["வெண்ணிலா கேக்"], unit="piece")]
        for change in [dict(product_name="unknown"), dict(quantity=1.5), dict(quantity=None),
                       dict(unit="kg"), dict(quantity=1000000000)]:
            draft = example()
            draft["items"] = [draft["items"][0] | change]
            with self.assertRaises(HTTPException) as caught:
                resolve(ParsedOrder.model_validate(draft), products)
            self.assertEqual(caught.exception.status_code, 422)

    def test_invalid_quantity(self):
        with TestClient(app) as client:
            for quantity in [0, -1, "2", True]:
                draft = example()
                draft["items"][0]["quantity"] = quantity
                self.assertEqual(client.post("/api/orders/review", json=draft).status_code, 422)


@unittest.skipUnless(shutil.which("initdb") and shutil.which("pg_ctl"), "PostgreSQL tools missing")
class PostgresFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        data = str(root / "data")
        password = secrets.token_hex(20)
        pwfile = root / "password"
        pwfile.write_text(password + "\n", encoding="ascii")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        subprocess.run(["initdb", "-D", data, "-U", "postgres", "--no-locale", "-E", "UTF8",
                        "-A", "scram-sha-256", "--pwfile", str(pwfile)], check=True,
                       stdout=subprocess.DEVNULL)
        subprocess.run(["pg_ctl", "-D", data, "-l", str(root / "postgres.log"),
                        "-o", f"-h 127.0.0.1 -p {port}", "-w", "start"], check=True)
        cls.addClassCleanup(subprocess.run, ["pg_ctl", "-D", data, "-m", "fast", "-w", "stop"], check=True)
        url = f"postgresql://postgres:{password}@127.0.0.1:{port}/postgres"
        env = patch.dict(os.environ, SUPABASE_DB_URL=url)
        env.start()
        cls.addClassCleanup(env.stop)
        cls.db = psycopg.connect(url, autocommit=True)
        cls.addClassCleanup(cls.db.close)
        for migration in sorted((SQL / "migrations").glob("*.sql")):
            cls.db.execute(migration.read_text(encoding="utf-8-sig"))
        for _ in range(2):
            cls.db.execute((SQL / "seed.sql").read_text(encoding="utf-8-sig"))
        cls.client = TestClient(app)
        cls.addClassCleanup(cls.client.close)

    def setUp(self):
        app.dependency_overrides[protect] = lambda: None
        self.addCleanup(app.dependency_overrides.pop, protect)
        self.db.execute("truncate bakery.customers cascade")

    def test_durable_job_tickets(self):
        import operations
        import importlib
        with patch.dict(os.environ, SUPABASE_OWNER_ID=str(uuid4())):
            key = uuid4()
            operations.remember(key, "dub", "provider-test", "ta-IN")
            invoice = uuid4()
            operations.remember(invoice, "invoice", "invoice-test")
            importlib.reload(operations)
            self.assertEqual(operations.lookup(key, "dub"), ("provider-test", "ta-IN"))
            self.assertEqual(operations.lookup(invoice, "invoice"), ("invoice-test", None))
            with self.assertRaises(HTTPException):
                operations.lookup(key, "invoice")
            with patch.dict(os.environ, SUPABASE_OWNER_ID=str(uuid4())), self.assertRaises(HTTPException):
                operations.lookup(key, "dub")
            self.db.execute("update bakery.owner_jobs set expires_at=now() where ticket=%s", (key,))
            with self.assertRaises(HTTPException):
                operations.lookup(key, "dub")

    def test_atomic_limits(self):
        from operations import consume
        owner = uuid4()

        def attempt(_):
            try:
                consume(owner, "jobs", 4)
                return 200
            except HTTPException as exc:
                return exc.status_code

        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sorted(pool.map(attempt, range(6))), [200] * 4 + [429] * 2)

    def counts(self):
        return self.db.execute("""
            select (select count(*) from bakery.customers), (select count(*) from bakery.orders),
                   (select count(*) from bakery.order_items), (select count(*) from bakery.inventory_movements)
        """).fetchone()

    def reviewed(self):
        response = self.client.post("/api/orders/review", json=example())
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["lines"][0]["name"], "Vanilla Cake")
        return dict(draft=result["draft"], request_id=result["request_id"], confirmed=True,
                    product_ids=[line["product_id"] for line in result["lines"]])

    def save(self, payload):
        return self.client.post("/api/orders", json=payload)

    def plan(self):
        response = self.client.post("/api/orders/review", json=example())
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["inventory"]

    def receipt(self, row):
        return dict(request_id=str(uuid4()), ingredient_id=row["id"], quantity=row["required"],
                    unit=row["unit"], confirmed=True, reason="Test delivery")

    def supply(self):
        for row in self.plan():
            result = self.client.post("/api/inventory/receive", json=self.receipt(row))
            self.assertEqual(result.status_code, 200, result.text)

    def produce(self, order_id):
        return self.client.post(f"/api/inventory/orders/{order_id}/produce",
                                json=dict(confirmed=True, reason="Bake test batch"))

    def test_inventory_math_and_shortages(self):
        plan = {row["name"]: row for row in self.plan()}
        flour = plan["Flour"]
        self.assertEqual([t["amount"] for t in flour["calculations"]], [400, 265])
        self.assertEqual((flour["required"], flour["unit"], flour["shortage"]), (665, "g", 665))
        self.assertEqual((plan["Milk"]["required"], plan["Milk"]["unit"]), (400, "ml"))
        self.assertTrue(flour["low_stock"])
        for _ in range(2):
            self.assertEqual(self.save(self.reviewed()).status_code, 200)
        self.assertEqual(self.counts()[-1], 0)
        shortages = self.client.get("/api/inventory/shortages").json()
        self.assertEqual(next(r for r in shortages if r["name"] == "Flour")["shortage"], 1330)

    def test_missing_recipe_and_units(self):
        row = self.plan()[0]
        receipt = self.receipt(row)
        for change in [dict(unit="kg"), dict(quantity=0), dict(confirmed=False)]:
            self.assertEqual(self.client.post("/api/inventory/receive", json=receipt | change).status_code, 422)
        with self.db.transaction(force_rollback=True):
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                self.db.execute("update bakery.recipes set unit='ml' where unit='g'")
        self.db.execute("delete from bakery.recipes where product_id in (select id from bakery.products where name='Vanilla Cake')")
        self.addCleanup(self.db.execute, (SQL / "seed.sql").read_text(encoding="utf-8-sig"))
        response = self.client.post("/api/orders/review", json=example())
        self.assertEqual(response.status_code, 422)
        self.assertIn("Missing recipe", response.json()["detail"])

    def test_receipt_retry(self):
        receipt = self.receipt(next(row for row in self.plan() if row["name"] == "Flour"))
        for _ in range(2):
            self.assertEqual(self.client.post("/api/inventory/receive", json=receipt).status_code, 200)
        self.assertEqual(self.client.post("/api/inventory/receive", json=receipt | dict(quantity=2)).status_code, 409)
        self.assertEqual(self.counts()[-1], 1)
        flour = next(row for row in self.plan() if row["name"] == "Flour")
        self.assertFalse(flour["low_stock"])
        self.assertTrue(flour["low_after_use"])

    def test_production_once(self):
        order_id = self.save(self.reviewed()).json()["id"]
        self.assertEqual(self.produce(order_id).status_code, 409)
        self.assertEqual(self.counts()[-1], 0)
        self.supply()
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(self.produce, [order_id, order_id]))
        self.assertCountEqual([r.json()["already_produced"] for r in results], [False, True])
        self.assertEqual(self.client.get("/api/inventory/requirements").json(), [])
        history = self.client.get("/api/inventory/movements", params={"order_id": order_id}).json()
        self.assertEqual(len(history), 6)
        self.assertTrue(all(m["quantity_delta"] < 0 for m in history))
        issued = self.client.get(f"/api/inventory/orders/{order_id}/requirements").json()
        self.assertEqual(len(issued["issued"]), 6)

    def test_competing_orders(self):
        ids = [self.save(self.reviewed()).json()["id"] for _ in range(2)]
        self.supply()
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(self.produce, ids))
        self.assertCountEqual([r.status_code for r in results], [200, 409])
        balances = self.client.get("/api/inventory/stock").json()
        self.assertTrue(all(row["available"] == 0 for row in balances))

    def test_production_rollback(self):
        order_id = self.save(self.reviewed()).json()["id"]
        self.supply()
        self.db.execute("alter table bakery.inventory_movements add constraint reject_milk check (unit <> 'ml' or quantity_delta > 0)")
        self.addCleanup(self.db.execute, "alter table bakery.inventory_movements drop constraint reject_milk")
        before = self.client.get("/api/inventory/stock").json()
        self.assertEqual(self.produce(order_id).status_code, 409)
        self.assertEqual(self.client.get("/api/inventory/stock").json(), before)

    def test_parse_is_only_a_draft(self):
        service = Mock()
        service.parse_order.return_value = ParsedOrder.model_validate(example())
        app.dependency_overrides[get_service] = lambda: service
        self.addCleanup(app.dependency_overrides.pop, get_service)
        response = self.client.post("/api/ai/parse-order", json={"text": "Sample order"})
        self.assertEqual(response.json(), example())
        self.assertEqual(self.counts(), (0, 0, 0, 0))

    def test_language_flows(self):
        sdk = Mock()
        app.dependency_overrides[get_service] = lambda: SarvamService(sdk)
        self.addCleanup(app.dependency_overrides.pop, get_service)
        languages = self.client.get("/api/ai/languages").json()
        self.assertEqual(len(languages), 11)
        for code, language in languages.items():
            with self.subTest(code=code):
                text = language["example"]
                sdk.speech_to_text.transcribe.return_value = Mock(transcript=text, language_code=code)
                spoken = self.client.post("/api/ai/transcribe", data={"language_code": code},
                                          files={"file": ("test.wav", wav(1))})
                self.assertEqual(spoken.json()["transcript"], text)
                self.assertEqual(sdk.speech_to_text.transcribe.call_args.kwargs["language_code"], code)
                draft = example()
                draft["items"] = [dict(product_name=language["products"]["Chocolate Cake"],
                                       quantity=2, unit=language["piece"], instructions=text.split()[-1])]
                choice = Mock(finish_reason="stop")
                choice.message.content = json.dumps(draft)
                sdk.chat.completions_v2.return_value.choices = [choice]
                parsed = self.client.post("/api/ai/parse-order", json={"text": text, "language_code": code})
                self.assertEqual(parsed.json(), draft)
                review = self.client.post("/api/orders/review", json=parsed.json()).json()
                flour = next(row for row in review["inventory"] if row["name"] == "Flour")
                self.assertEqual(flour["required"], 360)
                saved = self.save(dict(draft=review["draft"], request_id=review["request_id"],
                                       confirmed=True, product_ids=[review["lines"][0]["product_id"]]))
                self.assertEqual(saved.status_code, 200)
                self.assertEqual(self.client.get("/api/orders/" + saved.json()["id"]).json()["draft"], draft)
        self.assertEqual(self.counts(), (11, 11, 11, 0))

    def test_confirm_retry_and_read(self):
        self.assertEqual(len(self.client.get("/api/products").json()), 4)
        self.assertEqual(self.db.execute("select count(*) from bakery.recipes").fetchone()[0], 20)
        payload = self.reviewed()
        for value in (False, 1, "true"):
            self.assertEqual(self.save(payload | {"confirmed": value}).status_code, 422)
        self.assertEqual(self.counts(), (0, 0, 0, 0))
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(self.save, [payload, payload]))
        self.assertEqual([r.status_code for r in results], [200, 200])
        self.assertEqual(self.counts(), (1, 1, 2, 0))
        order = self.client.get("/api/orders/" + payload["request_id"]).json()
        self.assertEqual(order["draft"], payload["draft"])
        self.assertEqual(self.client.get("/api/orders").json(), [order])
        self.assertEqual(self.client.get(f"/api/orders/{uuid4()}").status_code, 404)
        payload["draft"]["items"][0]["quantity"] = 3
        self.assertEqual(self.save(payload).status_code, 409)

    def test_blocked(self):
        for change in [{"quantity": None}, {"product_name": "Mystery cake"}, {"unit": "kg"}]:
            payload = self.reviewed()
            payload["draft"]["items"][0].update(change)
            self.assertEqual(self.save(payload).status_code, 422)
        payload = self.reviewed()
        payload["draft"]["needs_clarification"] = True
        self.assertEqual(self.save(payload).status_code, 422)
        payload = self.reviewed()
        payload["draft"]["delivery"]["method"] = "delivery"
        self.assertEqual(self.save(payload).status_code, 422)
        self.assertEqual(self.counts(), (0, 0, 0, 0))

    def test_catalog_changed_after_review(self):
        payload = self.reviewed()
        product_id = payload["product_ids"][0]
        self.db.execute("update bakery.products set active = false where id = %s", (product_id,))
        self.addCleanup(self.db.execute, "update bakery.products set active = true where id = %s", (product_id,))
        response = self.save(payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("Unknown or ambiguous product", response.json()["detail"])
        self.assertEqual(self.counts(), (0, 0, 0, 0))

    def test_mismatched_selection_and_open_questions(self):
        payload = self.reviewed()
        swapped = list(reversed(payload["product_ids"]))
        self.assertEqual(self.save(payload | {"product_ids": swapped}).status_code, 409)
        payload["draft"]["clarification_questions"] = ["Which date?"]
        self.assertEqual(self.save(payload).status_code, 422)
        self.assertEqual(self.counts(), (0, 0, 0, 0))

    def test_rollback(self):
        payload = self.reviewed()
        self.db.execute("alter table bakery.order_items add constraint fail_second check (line_no < 2)")
        self.addCleanup(self.db.execute, "alter table bakery.order_items drop constraint fail_second")
        self.assertEqual(self.save(payload).status_code, 409)
        self.assertEqual(self.counts(), (0, 0, 0, 0))
