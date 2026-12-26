import os
from contextlib import contextmanager

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row


@contextmanager
def database(*, snapshot=False):
    url = os.getenv("SUPABASE_DB_URL", "").strip()
    if not url:
        raise HTTPException(503, "Set SUPABASE_DB_URL on the backend and restart FastAPI.")
    try:
        with psycopg.connect(url, connect_timeout=6, row_factory=dict_row) as db:
            if snapshot:
                db.execute("set transaction isolation level repeatable read, read only")
            db.execute("set local statement_timeout = '10s'")
            yield db
    except (psycopg.errors.UndefinedTable, psycopg.errors.InvalidSchemaName, psycopg.errors.UndefinedColumn):
        raise HTTPException(503, "Apply the bakery database migration first.") from None
    except psycopg.IntegrityError:
        raise HTTPException(409, "Database constraint failed. Check the request against current data.") from None
    except (psycopg.Error, ValueError):
        raise HTTPException(503, "Database unavailable. Check the connection and retry.") from None
