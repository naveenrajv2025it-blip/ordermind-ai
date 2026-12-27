import os
from uuid import UUID
from urllib.parse import urlsplit

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def settings():
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    try:
        owner = UUID(os.getenv("SUPABASE_OWNER_ID", ""))
        parsed = urlsplit(url)
        if (not key.startswith("sb_publishable_") or not parsed.hostname
                or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
                or (parsed.scheme != "https" and not (
                    parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}))):
            raise ValueError
    except ValueError:
        raise HTTPException(503, "Configure Supabase Auth and the bakery owner in the backend .env.")
    return url, key, owner


async def require_owner(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    denied = HTTPException(401, "Sign in again with a valid session.", headers={"WWW-Authenticate": "Bearer"})
    if not credentials or not credentials.credentials.isascii() or not credentials.credentials.isprintable():
        raise denied
    url, key, owner = settings()
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            result = await client.get(url + "/auth/v1/user", headers={
                "apikey": key, "Authorization": "Bearer " + credentials.credentials,
            })
        if result.status_code in (401, 403):
            raise denied
        result.raise_for_status()
        user = result.json()
        if user.get("is_anonymous") or UUID(user["id"]) != owner:
            raise HTTPException(403, "This account is not the designated bakery owner.")
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
        raise HTTPException(503, "Owner verification unavailable. Please retry.")
    return owner
