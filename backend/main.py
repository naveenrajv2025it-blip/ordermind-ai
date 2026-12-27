import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_routes import MAX_AUDIO_BYTES, router
from owner_auth import require_owner, settings
from agents import router as agents_router
from dubbing import router as dub_router
from orders import router as orders_router
from inventory import router as inventory_router
from owner_tools import router as owner_router
from sarvam_service import SarvamServiceError

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(title="OrderMind AI", version="0.6.0")

frontend_origins = os.getenv(
    "FRONTEND_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173"
)

class UploadLimit:
    """Bound multipart input before FastAPI spools uploads, including chunked bodies."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].rstrip("/") not in {
            "/api/ai/transcribe", "/api/ai/dictate", "/api/ai/invoice", "/api/ai/dubs"
        }:
            return await self.app(scope, receive, send)
        remaining = MAX_AUDIO_BYTES + 65536

        async def limited_receive():
            nonlocal remaining
            message = await receive()
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413, "Upload must be 10 MiB or smaller.")
            return message

        await self.app(scope, limited_receive, send)


app.add_middleware(UploadLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in frontend_origins.split(",") if origin.strip()],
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
    app.include_router(protected, dependencies=[Depends(require_owner)])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "OrderMind AI"}
