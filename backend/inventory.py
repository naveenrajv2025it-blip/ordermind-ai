"""Ledger-based stock and one production issue per confirmed order."""
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from database import database

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])

STOCK = """
    select i.id, i.name, i.unit, i.low_threshold,
           coalesce(sum(m.quantity_delta), 0) as available
    from bakery.ingredients i
    left join bakery.inventory_movements m on m.ingredient_id = i.id
    group by i.id order by i.name
"""
LINES = """
    select l.product_id, p.name, l.quantity, l.unit, l.order_id
    from bakery.order_items l join bakery.products p on p.id = l.product_id
"""
PRODUCED = """
    exists (select 1 from bakery.inventory_movements m
            where m.order_id = l.order_id and m.action = 'production')
"""


def requirements(db, lines):
    recipes = {}
    for row in db.execute("""
        select r.*, p.unit as sales_unit from bakery.recipes r
        join bakery.products p on p.id = r.product_id
        where r.product_id = any(%s)
    """, ([line["product_id"] for line in lines],)):
        recipes.setdefault(row["product_id"], []).append(row)

    stock = {row["id"]: row for row in db.execute(STOCK)}
    for line in lines:
        recipe = recipes.get(line["product_id"])
        if not recipe:
            raise HTTPException(422, f"Missing recipe for {line['name']}.")
        for component in recipe:
            row = stock[component["ingredient_id"]]
            if component["unit"] != row["unit"] or line["unit"] != component["sales_unit"]:
                raise HTTPException(422, f"Incompatible recipe units for {line['name']}.")
            quantity = Decimal(str(line["quantity"]))
            amount = quantity * component["quantity"]
            if row["unit"] == "piece" and amount % 1:
                raise HTTPException(422, f"Recipe requires a fractional piece of {row['name']}.")
            row.setdefault("calculations", []).append({
                "product": line["name"], "quantity": quantity, "sales_unit": line["unit"],
                "per_unit": component["quantity"], "amount": amount,
                "order_id": line.get("order_id"),
            })
    result = []
    for row in stock.values():
        if "calculations" not in row:
            continue
        row["required"] = sum(term["amount"] for term in row["calculations"])
        remaining = row["available"] - row["required"]
        row["shortage"] = max(0, -remaining)
        row["low_stock"] = row["available"] <= row["low_threshold"]
        row["low_after_use"] = remaining <= row["low_threshold"]
        result.append(row)
    return result


@router.get("/stock")
def stock():
    with database() as db:
        return [row | {"low_stock": row["available"] <= row["low_threshold"]}
                for row in db.execute(STOCK)]


@router.get("/requirements")
def pending_requirements():
    with database(snapshot=True) as db:
        lines = db.execute(LINES + " where not " + PRODUCED + " order by l.order_id, l.line_no").fetchall()
        return requirements(db, lines)


@router.get("/shortages")
def shortages():
    return [row for row in pending_requirements() if row["shortage"] > 0]


@router.get("/movements")
def history(limit: int = Query(50, ge=1, le=200), ingredient_id: UUID | None = None,
            order_id: UUID | None = None, offset: int = Query(0, ge=0)):
    with database() as db:
        return db.execute("""
            select m.*, i.name from bakery.inventory_movements m
            join bakery.ingredients i on i.id = m.ingredient_id
            where (%s::uuid is null or m.ingredient_id = %s)
              and (%s::uuid is null or m.order_id = %s)
            order by m.created_at desc, m.id desc limit %s offset %s
        """, (ingredient_id, ingredient_id, order_id, order_id, limit, offset)).fetchall()


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    confirmed: StrictBool
    reason: str = Field(min_length=1, max_length=250)


class Receipt(Action):
    request_id: UUID
    ingredient_id: UUID
    quantity: Decimal = Field(gt=0, max_digits=15, decimal_places=6)
    unit: str


@router.post("/receive")
def receive(request: Receipt):
    if not request.confirmed:
        raise HTTPException(422, "Confirm receipt before recording stock.")
    with database() as db:
        ingredient = db.execute("select unit from bakery.ingredients where id = %s for update",
                                (request.ingredient_id,)).fetchone()
        if not ingredient:
            raise HTTPException(404, "Ingredient not found.")
        if ingredient["unit"] != request.unit:
            raise HTTPException(422, f"Record this ingredient in {ingredient['unit']}.")
        if request.unit == "piece" and request.quantity % 1:
            raise HTTPException(422, "Receive whole pieces only.")
        movement = db.execute("""
            insert into bakery.inventory_movements
                (id, ingredient_id, quantity_delta, unit, reason, action)
            values (%s,%s,%s,%s,%s,'receive') on conflict (id) do nothing returning *
        """, (request.request_id, request.ingredient_id, request.quantity,
              request.unit, request.reason)).fetchone()
        if movement:
            return movement
        prior = db.execute("select * from bakery.inventory_movements where id = %s",
                           (request.request_id,)).fetchone()
        if (prior["action"] != "receive" or prior["ingredient_id"] != request.ingredient_id
                or prior["quantity_delta"] != request.quantity or prior["reason"] != request.reason):
            raise HTTPException(409, "Receipt ID already used with different details.")
        return prior


def order_lines(db, order_id):
    lines = db.execute(LINES + " where l.order_id = %s order by l.line_no", (order_id,)).fetchall()
    if not lines:
        raise HTTPException(404, "Confirmed order with items not found.")
    return lines


@router.get("/orders/{order_id}/requirements")
def order_requirements(order_id: UUID):
    with database(snapshot=True) as db:
        lines = order_lines(db, order_id)
        issued = db.execute("""
            select * from bakery.inventory_movements where order_id = %s and action = 'production'
        """, (order_id,)).fetchall()
        return {"issued": issued, "requirements": [] if issued else requirements(db, lines)}


@router.post("/orders/{order_id}/produce")
def produce(order_id: UUID, request: Action):
    if not request.confirmed:
        raise HTTPException(422, "Confirm production before using ingredients.")
    with database() as db:
        # Serialize this order first, then all ingredient writers in a consistent order.
        db.execute("select id from bakery.orders where id = %s for update", (order_id,))
        lines = order_lines(db, order_id)
        prior = db.execute("""
            select * from bakery.inventory_movements where order_id = %s and action = 'production'
            order by ingredient_id
        """, (order_id,)).fetchall()
        if prior:
            return {"already_produced": True, "movements": prior}
        db.execute("select id from bakery.ingredients order by id for update").fetchall()
        # Separate statement after locking sees any stock committed while we waited.
        plan = requirements(db, lines)
        missing = [row["name"] for row in plan if row["shortage"]]
        if missing:
            raise HTTPException(409, "Insufficient stock: " + ", ".join(missing))
        movements = db.execute("""
            insert into bakery.inventory_movements
                (order_id, ingredient_id, quantity_delta, unit, reason, action)
            select %s, id, -amount, unit, %s, 'production'
            from unnest(%s::uuid[], %s::numeric[], %s::text[]) as usage(id, amount, unit)
            returning *
        """, (order_id, request.reason, [r["id"] for r in plan],
              [r["required"] for r in plan], [r["unit"] for r in plan])).fetchall()
        return {"already_produced": False, "movements": movements}
