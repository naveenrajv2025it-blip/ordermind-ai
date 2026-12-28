"""Durable provider references and atomic per-owner quotas."""
import os
from uuid import UUID

from fastapi import HTTPException, Request, Depends

from database import database
from owner_auth import require_owner


def remember(ticket, kind, provider_id, target=None):
    with database() as db:
        db.execute("delete from bakery.owner_jobs where expires_at <= now()")
        db.execute("""
            insert into bakery.owner_jobs (ticket, owner_id, kind, provider_id, target)
            values (%s, %s, %s, %s, %s)
        """, (ticket, UUID(os.environ["SUPABASE_OWNER_ID"]), kind, provider_id, target))


def lookup(ticket, kind):
    with database(snapshot=True) as db:
        row = db.execute("""
            select provider_id, target from bakery.owner_jobs
            where ticket=%s and owner_id=%s and kind=%s and expires_at > now()
        """, (ticket, UUID(os.environ["SUPABASE_OWNER_ID"]), kind)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown or expired ticket. Check Sarvam before resubmitting.")
    return row["provider_id"], row["target"]


def consume(owner, category, maximum):
    with database() as db:
        row = db.execute("""
            insert into bakery.owner_limits as quota (owner_id, category, window_start, calls)
            values (%s, %s, date_trunc('minute', now()), 1)
            on conflict (owner_id, category) do update
            set calls = case when excluded.window_start > quota.window_start then 1 else quota.calls + 1 end,
                window_start = greatest(excluded.window_start, quota.window_start)
            where excluded.window_start > quota.window_start or quota.calls < %s
            returning calls
        """, (owner, category, maximum)).fetchone()
        if not row:
            raise HTTPException(429, "Too many requests. Retry in one minute.", headers={"Retry-After": "60"})


def protect(request: Request, owner=Depends(require_owner)):
    # An authenticated request uses the matched route, never caller-controlled query text.
    path = request.scope["route"].path
    if request.method == "POST" or path.endswith("/url"):
        if path in ("/api/ai/invoice", "/api/ai/dubs", "/api/ai/cowork/tasks") or path.endswith("/url"):
            consume(owner, "jobs", 4)
        elif path.startswith("/api/ai/"):
            consume(owner, "ai", 15)
        else:
            consume(owner, "writes", 30)
    elif path.startswith("/api/ai/") and not path.endswith(("/languages", "/config")):
        consume(owner, "polls", 60)
