"""Opt-in tests using real Sarvam credits, with synthetic customer-free data."""

import argparse
from getpass import getpass
from io import BytesIO
import json
import wave

from fastapi.testclient import TestClient

from main import app


CASES = {
    "English": ("Two chocolate cakes. Pickup tomorrow at 5 PM.", "en-IN", "Please confirm two chocolate cakes."),
    "Tamil": ("மூன்று வெண்ணிலா கேக்குகள் வேண்டும். முட்டை வேண்டாம்.", "ta-IN", "மூன்று வெண்ணிலா கேக்குகள், சரியா?"),
    "Tanglish": ("Enakku rendu chocolate cake venum, innum konjam buns.", "ta-IN", "எனக்கு two chocolate cakes வேண்டும்."),
}


def check(response):
    if response.status_code != 200:
        print(f"HTTP {response.status_code}: {response.json().get('detail', 'Request failed')}", flush=True)
        return False
    return True


def run_case(client, name):
    text, language, speech = CASES[name]
    print(f"\n{name} (LIVE)", flush=True)
    parsed = client.post("/api/ai/parse-order", json={"text": text})
    parsed_ok = check(parsed)
    if parsed_ok:
        print("LLM:", json.dumps(parsed.json(), ensure_ascii=False), flush=True)
    # Use the short Bulbul clip as the input for Saaras, avoiding another paid call.
    spoken = client.post("/api/ai/speak", json={"text": speech, "language_code": language})
    spoken_ok = check(spoken)
    if not spoken_ok:
        return False
    with wave.open(BytesIO(spoken.content)) as audio:
        duration = audio.getnframes() / audio.getframerate()
        print(f"Bulbul: {spoken.headers['content-type']}, {len(spoken.content)} bytes, {duration:.2f}s", flush=True)
    transcribed = client.post("/api/ai/transcribe", files={"file": ("sample.wav", spoken.content, "audio/wav")})
    transcribed_ok = check(transcribed)
    if transcribed_ok:
        print("Saaras:", json.dumps(transcribed.json(), ensure_ascii=False), flush=True)
    return parsed_ok and spoken_ok and transcribed_ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True, help="Authorize real Sarvam API usage")
    parser.add_argument("--case", choices=CASES, action="append", help="Restrict test to selected languages")
    args = parser.parse_args()
    token = getpass("Owner access token: ")
    with TestClient(app, headers={"Authorization": "Bearer " + token}) as client:
        if not check(client.get("/api/auth/owner")):
            raise SystemExit(1)
        results = [run_case(client, name) for name in args.case or CASES]
    raise SystemExit(0 if all(results) else 1)
