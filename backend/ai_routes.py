from io import BytesIO
from pathlib import Path
from typing import Annotated

import av
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from languages import LANGUAGES, LanguageCode
from fastapi.responses import Response

from sarvam_service import SarvamService, get_service
from schemas import ParseOrderRequest, ParsedOrder, SpeakRequest, Transcription


router = APIRouter(prefix="/api/ai", tags=["AI"])
MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_AUDIO_SECONDS = 30
CODECS = {
    ".wav": "wav", ".mp3": "mp3", ".webm": "webm", ".ogg": "ogg",
    ".opus": "opus", ".m4a": "x-m4a", ".mp4": "mp4", ".aac": "aac",
    ".flac": "flac", ".aiff": "aiff", ".amr": "amr", ".wma": "x-ms-wma",
}


def validate_audio(audio: bytes, filename: str, *, announcement=False) -> str:
    codec = CODECS.get(Path(filename).suffix.lower())
    if announcement and codec not in {"wav", "mp3", "x-m4a"}:
        raise HTTPException(415, "Use WAV, MP3 or M4A for announcements.")
    if not codec:
        raise HTTPException(415, "Unsupported audio format.")
    if not audio:
        raise HTTPException(422, "Audio file is empty.")
    try:
        with av.open(BytesIO(audio), mode="r", options={"protocol_whitelist": "pipe"}) as container:
            if not container.streams.audio:
                raise HTTPException(422, "The file does not contain audio.")
            if container.duration and container.duration / av.time_base > MAX_AUDIO_SECONDS + 0.05:
                raise HTTPException(422, "Audio must be 30 seconds or shorter.")
            duration = 0.0
            for frame in container.decode(audio=0):
                duration += frame.samples / frame.sample_rate
                if duration > MAX_AUDIO_SECONDS + 0.05:
                    raise HTTPException(422, "Audio must be 30 seconds or shorter.")
            if announcement and not 1 <= duration <= 10:
                raise HTTPException(422, "Announcements must be 1 to 10 seconds long.")
            if duration <= 0:
                raise HTTPException(422, "Audio file has no playable samples.")
    except (av.error.FFmpegError, ValueError, ZeroDivisionError):
        raise HTTPException(422, "Invalid or unreadable audio file.") from None
    return codec


@router.get("/languages")
def languages():
    return LANGUAGES


def read_audio(file: UploadFile, *, announcement=False):
    if file.size is not None and file.size > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio must be 10 MiB or smaller.")
    audio = file.file.read(MAX_AUDIO_BYTES + 1)
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio must be 10 MiB or smaller.")
    filename = "clip" + Path(file.filename or "").suffix.lower()
    codec = validate_audio(audio, filename, announcement=announcement)
    return audio, filename, codec


@router.post("/transcribe", response_model=Transcription)
def transcribe(
    file: Annotated[UploadFile, File(description="Audio up to 10 MiB and 30 seconds")],
    service: Annotated[SarvamService, Depends(get_service)],
    language_code: Annotated[LanguageCode | None, Form()] = None,
):
    audio, filename, codec = read_audio(file)
    return service.transcribe(audio, filename, codec, language_code)


@router.post("/parse-order", response_model=ParsedOrder)
def parse_order(request: ParseOrderRequest, service: Annotated[SarvamService, Depends(get_service)]):
    return service.parse_order(request.text, request.language_code)


@router.post("/speak", response_class=Response, responses={200: {"content": {"audio/wav": {}}}})
def speak(request: SpeakRequest, service: Annotated[SarvamService, Depends(get_service)]):
    return Response(service.speak(request.text, request.language_code), media_type="audio/wav", headers={"Cache-Control": "no-store"})
