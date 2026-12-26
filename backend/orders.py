"""Single-bakery catalog and explicit order confirmation."""
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from database import database
from inventory import requirements
from languages import PRODUCT_NAMES, UNIT_NAMES, normalize
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, StrictBool

from schemas import ParsedOrder

router = APIRouter(prefix="/api", tags=["Bakery"])
CATALOG = """
    select id, name, aliases, unit from bakery.products
    where active order by name
"""
UNITS = {**UNIT_NAMES, "pieces": "piece", "pcs": "piece", "pc": "piece",
         "kilogram": "kg", "kilograms": "kg", "kgs": "kg"}


def resolve(draft, products):
    if draft.needs_clarification:
        raise HTTPException(422, "Resolve the draft first. " + " ".join(draft.clarification_questions))
    matches = {}
    for product in products:
        translated = PRODUCT_NAMES.get(product["name"], ())
        for name in [product["name"], *product["aliases"], *translated]:
            matches.setdefault(normalize(name), {})[product["id"]] = product

    lines = []
    for item in draft.items:
        options = matches.get(normalize(item.product_name), {})
        if len(options) != 1:
            raise HTTPException(422, f"Unknown or ambiguous product: {item.product_name}. Check the catalog.")
        product = next(iter(options.values()))
        unit = normalize(item.unit or "piece")
        if UNITS.get(unit, unit) != product["unit"]:
            raise HTTPException(422, f"Specify {product['name']} in {product['unit']}.")
        quantity = Decimal(str(item.quantity))
        if quantity > 999999999 or quantity.normalize().as_tuple().exponent < -3:
            raise HTTPException(422, "Use a positive quantity up to 999999999 with at most three decimals.")
        if product["unit"] == "piece" and quantity % 1:
            raise HTTPException(422, f"{product['name']} requires a whole number of pieces.")
        lines.append({"product_id": product["id"], "name": product["name"],
                      "quantity": item.quantity, "unit": product["unit"]})
    return lines


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: StrictBool
    request_id: UUID
    draft: ParsedOrder
    product_ids: list[UUID]


@router.get("/products")
def products():
    with database() as db:
        return db.execute(CATALOG).fetchall()


@router.post("/orders/review")
def review(draft: ParsedOrder):
    with database(snapshot=True) as db:
        lines = resolve(draft, db.execute(CATALOG).fetchall())
        plan = requirements(db, lines)
    return {"request_id": uuid4(), "draft": draft, "lines": lines, "inventory": plan}


@router.post("/orders")
def save(request: Confirmation):
    if not request.confirmed:
        raise HTTPException(422, "Explicit confirmation is required.")
    draft = request.draft
    snapshot = draft.model_dump(mode="json")
    with database() as db:
        # Serialize retries of the same confirmation, including simultaneous clicks.
        db.execute("select pg_advisory_xact_lock(%s)", (request.request_id.int >> 65,))
        existing = db.execute("""
            select id, created_at, draft, product_ids from bakery.orders where id = %s
        """, (request.request_id,)).fetchone()
        if existing:
            if existing["draft"] != snapshot or existing["product_ids"] != request.product_ids:
                raise HTTPException(409, "Confirmation ID already used for another order.")
            return existing

        lines = resolve(draft, db.execute(CATALOG + " for share").fetchall())
        if [line["product_id"] for line in lines] != request.product_ids:
            raise HTTPException(409, "Catalog selection changed. Review the draft again.")
        requirements(db, lines)
        customer_id = None
        customer = draft.customer
        if customer.name or customer.email or customer.phone:
            customer_id = db.execute("""
                insert into bakery.customers (name, phone, email) values (%s,%s,%s) returning id
            """, (customer.name, customer.phone, customer.email)).fetchone()["id"]
        order = db.execute("""
            insert into bakery.orders (id, customer_id, draft, product_ids)
            values (%s,%s,%s,%s) returning id, created_at, draft, product_ids
        """, (request.request_id, customer_id, Jsonb(snapshot), request.product_ids)).fetchone()
        with db.cursor() as cursor:
            cursor.executemany("""
                insert into bakery.order_items (order_id, line_no, product_id, quantity, unit, instructions)
                values (%s,%s,%s,%s,%s,%s)
            """, [(order["id"], index, line["product_id"], Decimal(str(line["quantity"])),
                   line["unit"], draft.items[index - 1].instructions)
                  for index, line in enumerate(lines, 1)])
        return order


@router.get("/orders")
def list_orders(limit: int = Query(25, ge=1, le=100)):
    with database() as db:
        return db.execute("""
            select id, created_at, draft, product_ids from bakery.orders
            order by created_at desc, id desc limit %s
        """, (limit,)).fetchall()


@router.get("/orders/{order_id}")
def get_order(order_id: UUID):
    with database() as db:
        order = db.execute("""
            select id, created_at, draft, product_ids from bakery.orders where id = %s
        """, (order_id,)).fetchone()
        if not order:
            raise HTTPException(404, "Order not found.")
        return order
