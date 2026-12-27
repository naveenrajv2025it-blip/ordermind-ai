"""Owner-only Content Studio audio jobs. Keep storage grants server-side."""
import os
import re
from collections import OrderedDict
from threading import Lock
from time import monotonic
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Form, HTTPException, Response, UploadFile

from ai_routes import read_audio
from languages import LanguageCode

router = APIRouter(prefix="/api/ai", tags=["Content Studio"])
ROOT = "https://api.sarvam.ai/dubbing/jobs"
jobs = OrderedDict()
lock = Lock()


def failure():
    return HTTPException(502, "Unexpected dubbing response. Check the job before resubmitting.")


def provider(method, path="", **options):
    key = os.getenv("SARVAM_API_KEY")
    if not key:
        raise HTTPException(503, "Configure Sarvam on the backend.")
    try:
        response = httpx.request(method, ROOT + path, timeout=15,
                                 headers={"api-subscription-key": key}, **options)
        if response.status_code in (401, 402, 403):
            raise HTTPException(503, f"Dubbing access or credits unavailable (HTTP {response.status_code}).")
        if response.status_code == 429:
            raise HTTPException(429, "Dubbing rate limit reached.")
        if response.status_code in (400, 422):
            raise HTTPException(422, "Sarvam rejected the clip or language settings.")
        response.raise_for_status()
        data = response.json()["data"]
        if not isinstance(data, dict):
            raise failure()
        return data
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        raise failure() from None


def storage_url(value):
    try:
        parsed = urlsplit(value)
        if (parsed.scheme == "https" and parsed.hostname and not parsed.username
                and (parsed.hostname.endswith((".blob.core.windows.net", ".sarvam.ai"))
                     or re.fullmatch(r"saas-prod-studio-app\.s3(?:\.[a-z0-9-]+)?\.amazonaws\.com", parsed.hostname))):
            return value
    except (AttributeError, ValueError, TypeError):
        pass
    raise failure()


def language(code):
    return "or-IN" if code == "od-IN" else code


@router.post("/dubs", status_code=202)
def create_dub(file: UploadFile, source: Annotated[LanguageCode, Form()],
               target: Annotated[LanguageCode, Form()]):
    if source == target:
        raise HTTPException(422, "Choose a different target language.")
    audio, filename, _ = read_audio(file, announcement=True)
    mime = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"}
    target = language(target)
    result = provider("POST", json={
        "src_lang": language(source), "target_langs": [target], "editor_flow": False,
        "voice_cloning": False, "voice_id": "ishita", "num_speakers": 1, "export_options": ["audio"],
    })
    job = result.get("job_id")
    if not isinstance(job, str) or not re.fullmatch(r"[\w-]{1,150}", job):
        raise failure()
    try:
        httpx.put(storage_url(result.get("upload_url")), content=audio, timeout=25,
                  headers={"x-ms-blob-type": "BlockBlob", "Content-Type": mime[filename[4:]]}).raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(502, "Dubbing upload failed. Job not started.") from None
    provider("POST", f"/{job}/start")
    ticket = uuid4()
    with lock:
        jobs[ticket] = (job, target, monotonic() + 3600)
        if len(jobs) > 100:
            jobs.popitem(last=False)
    return {"ticket": ticket, "status": "submitted"}


@router.get("/dubs/{ticket}")
def dub_status(ticket: UUID):
    with lock:
        entry = jobs.get(ticket)
    if not entry or monotonic() >= entry[2]:
        raise HTTPException(404, "Dubbing ticket expired. Check Content Studio before resubmitting.")
    job, target, _ = entry
    result = provider("GET", f"/{job}/live-status")
    status = result.get("status")
    if status in ("failed", "partial_failure", "deleted"):
        raise HTTPException(502, "Dubbing failed. Check source speech and language.")
    if status in ("queued", "in_progress", "not_started"):
        progress = result.get("progress")
        return {"status": status, "progress": progress if isinstance(progress, int) else 0}
    if status != "completed":
        raise failure()
    exports = provider("GET", f"/{job}/export-status").get("exports")
    if not isinstance(exports, list):
        raise failure()
    for item in exports:
        if not isinstance(item, dict) or item.get("target_language") != target or item.get("export_type") != "audio":
            continue
        if item.get("status") == "failed":
            raise HTTPException(502, "Audio export failed.")
        if item.get("status") == "completed":
            return download(storage_url(item.get("download_url")))
    return {"status": "exporting"}


def download(url):
    try:
        data = bytearray()
        with httpx.stream("GET", url, timeout=20) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 12 * 1024 * 1024:
                    raise failure()
        if not (data.startswith(b"RIFF") and data[8:12] == b"WAVE" and len(data) > 44):
            raise failure()
        return Response(bytes(data), media_type="audio/wav", headers={"Cache-Control": "no-store"})
    except httpx.HTTPError:
        raise failure() from None
