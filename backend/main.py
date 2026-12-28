import os
from collections import deque
from time import monotonic
from urllib.parse import urlsplit
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_routes import router
from operations import protect
from owner_auth import require_owner, settings
from agents import router as agents_router
from dubbing import router as dub_router
from orders import router as orders_router
from inventory import router as inventory_router
from owner_tools import router as owner_router
from sarvam_service import SarvamServiceError

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

production = os.getenv("APP_ENV") == "production" or bool(os.getenv("RAILWAY_ENVIRONMENT"))
app = FastAPI(title="OrderMind AI", version="0.7.0", openapi_url=None if production else "/openapi.json")
frontend_origins = [s.strip() for s in os.getenv(
    "FRONTEND_ORIGINS", "" if production else "http://127.0.0.1:5173,http://localhost:5173"
).split(",") if s.strip()]


def validate_production(origins):
    for origin in origins:
        u = urlsplit(origin)
        if not u.hostname or "*" in origin or origin != f"https://{u.hostname}":
            raise RuntimeError("Production requires exact HTTPS frontend origins.")
    url, _, _ = settings()
    if not origins or not url.startswith("https://") or not os.getenv("SARVAM_API_KEY"):
        raise RuntimeError("Production settings are incomplete.")
    from psycopg.conninfo import conninfo_to_dict
    try:
        ssl = conninfo_to_dict(os.getenv("SUPABASE_DB_URL", "")).get("sslmode")
    except Exception:
        raise RuntimeError("Check database configuration.") from None
    if ssl not in ("require", "verify-ca", "verify-full"):
        raise RuntimeError("Require TLS in the production database URI.")


if production:
    validate_production(frontend_origins)


class RequestLimits:
    """Bound bodies (including chunked uploads) and pre-auth work on one ASGI worker."""

    def __init__(self, app):
        self.app = app
        self.requests = deque()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] == "/health":
            return await self.app(scope, receive, send)

        async def reject(status, detail):
            headers = {"Retry-After": "60"} if status == 429 else {}
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(scope, receive, send)

        now = monotonic()
        while self.requests and self.requests[0] <= now - 60:
            self.requests.popleft()
        if len(self.requests) >= 300:
            return await reject(429, "Busy. Retry in one minute.")
        self.requests.append(now)
        path = scope["path"].rstrip("/")
        if production and path.startswith("/api/") and path != "/api/auth/config":
            if not dict(scope["headers"]).get(b"authorization", b"").lower().startswith(b"bearer "):
                return await reject(401, "Owner sign-in required.")
        uploads = {"/api/ai/transcribe": 10, "/api/ai/dictate": 10,
                   "/api/ai/invoice": 5, "/api/ai/dubs": 10}
        remaining = uploads[path] * 1024 * 1024 + 65536 if path in uploads else 256 * 1024
        length = dict(scope["headers"]).get(b"content-length", b"0")
        if not length.isdigit() or len(length) > 12 or int(length) > remaining:
            return await reject(413, "Request exceeds upload limit.")

        async def limited_receive():
            nonlocal remaining
            message = await receive()
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413, "Request exceeds upload limit.")
            return message

        async def private_send(message):
            if message["type"] == "http.response.start":
                headers = message["headers"]
                headers.append((b"cache-control", b"no-store"))
                headers.append((b"x-content-type-options", b"nosniff"))
            await send(message)

        await self.app(scope, limited_receive, private_send)


app.add_middleware(RequestLimits)
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["X-API-Key", "Authorization", "Accept", "Content-Type"],
)


@app.exception_handler(SarvamServiceError)
async def handle_sarvam_error(request: Request, error: SarvamServiceError):
    return JSONResponse(status_code=error.status, content={"detail": error.message})


@app.get("/api/auth/config")
def auth_config():
    url, key, _ = settings()
    return {"url": url, "publishableKey": key}


@app.get("/api/auth/owner")
def verify_owner(owner=Depends(require_owner)):
    return {"id": owner}


for protected in (router, orders_router, inventory_router, owner_router, dub_router, agents_router):
    app.include_router(protected, dependencies=[Depends(protect)])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "OrderMind AI"}
