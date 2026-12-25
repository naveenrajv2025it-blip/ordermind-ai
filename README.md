# OrderMind AI

Sarvam Year-End Hackathon · Phase 2

OrderMind AI is a multilingual AI-powered bakery order and inventory management system for Tamil, English, and Tanglish (Tamil mixed with English).

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React + Vite |
| Backend | Python + FastAPI + Uvicorn |
| Database | Supabase PostgreSQL |
| Speech recognition | Sarvam Saaras (Speech-to-Text) |
| Language understanding | Sarvam LLM |
| Speech synthesis | Sarvam Bulbul (Text-to-Speech) |

Phase 2 adds a temporary voice and text testing page. Parsed orders are drafts for human review. The app does not persist orders, update inventory or submit confirmations.

## Project structure

```text
sarvam-hac/
├── backend/
│   ├── main.py
│   ├── ai_routes.py
│   ├── schemas.py
│   ├── sarvam_service.py
│   ├── test_ai.py
│   ├── live_smoke.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── .env.example
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
├── .env.example
├── .gitignore
└── README.md
```

## Local setup

Install Node.js 24 (with npm) and Python 3.14. These versions were used to initialize and test the project. Run the following commands from the project root in separate terminals.

### Backend (terminal 1)

Windows PowerShell:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

macOS or Linux:

```bash
cp -n .env.example .env
cd backend
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend (terminal 2)

```bash
cd frontend
npm ci
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). The starter page displays `Backend connected` when the API is reachable.

## Local endpoints

| Endpoint | Purpose |
| --- | --- |
| `http://127.0.0.1:5173` | React development page |
| `http://127.0.0.1:8000/health` | FastAPI health check |
| `http://127.0.0.1:8000/docs` | Interactive OpenAPI documentation |

The `GET /health` endpoint returns HTTP 200 with:

```json
{"status": "ok", "service": "OrderMind AI"}
```

## Environment configuration

Set `SARVAM_API_KEY` in the root `.env` and restart FastAPI. The health check runs without credentials. `FRONTEND_ORIGINS` lists allowed browser origins separated by commas. Supabase settings are reserved for later phases.

The frontend defaults to `http://127.0.0.1:8000` as its API base URL. To override it, copy `frontend/.env.example` to `frontend/.env` and edit `VITE_API_BASE_URL`. Restart Vite after modifying the file.

Keep credentials in the root `.env` file. All `.env` files other than the example templates are Git-ignored. Vite exposes `VITE_` variables to client-side code, so use them only for public configuration.

## AI testing page

1. Record on localhost with microphone permission or upload audio. Review the clip and click **Transcribe audio**. Recording stops automatically after 29 seconds.
2. Edit the transcript, type a new order or choose a sample. Click **Parse order**. Review the JSON and clarify any questions by editing and parsing again.
3. Choose English or Tamil. Review the editable summary before clicking **Generate audio**. The language selector changes the voice and confirmation prompt. Product names and instructions retain their extracted wording. For fully localized speech, enter the desired wording in the selected language.

Each action sends the relevant input to Sarvam through FastAPI. Replay uses the current audio locally. SDK calls use a 45-second timeout with automatic retries disabled. The browser stops waiting after 60 seconds.

### POST endpoints

| Path | Request | Result |
| --- | --- | --- |
| `/api/ai/transcribe` | Multipart `file`, up to 10 MiB and 30 seconds | `transcript` and predominant `language_code` (nullable) |
| `/api/ai/parse-order` | JSON `{"text":"Two cakes for pickup tomorrow"}`, up to 2,000 characters | Validated draft with items, customer, delivery, special instructions, `needs_clarification` and `clarification_questions` |
| `/api/ai/speak` | JSON `{"text":"Two cakes, correct?","language_code":"en-IN"}`, up to 1,000 characters, `en-IN` or `ta-IN` | Binary `audio/wav` at 16 kHz |

PyAV checks audio locally before transcription. Supported extensions include WAV, MP3, WebM, OGG, Opus, M4A, MP4, AAC, FLAC, AIFF, AMR and WMA. Saaras v4 uses automatic detection and code-mixed output. Tanglish can return Tamil script alongside English words with a dominant language such as `ta-IN`. [Saaras REST guide](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api)

Sarvam-105B uses Chat Completions V2 with a strict JSON schema and a 1,500-token response cap. Pydantic validates the result. Missing scalar values use null and missing lists use empty arrays. Review model interpretations against the source before acting on them. [Chat completions](https://docs.sarvam.ai/api/token-factory/chat-completions)

Bulbul v4 Flash uses `gokul_ta_narration` and `simran_en_customer`. FastAPI decodes the base64 WAV for browser playback. [Bulbul REST guide](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api)

Errors use HTTP 413 for excess upload size, 415 for unsupported extensions, 422 for invalid inputs, 429 for rate limits, 502 for network or invalid provider responses, 503 for configuration, access or credit issues, and 504 for upstream timeouts.

## Checks

In `backend/` with the virtual environment active, run `python -m unittest -v` for offline tests with mocked Sarvam responses. To spend credits on a live smoke test, run `python -X utf8 live_smoke.py --live --case Tamil`. Replace Tamil with English or Tanglish, or omit the case for all three. Each case makes up to three provider calls and uses the generated speech as transcription input. Inspect the printed extraction and transcript for accuracy. The script checks response success, not semantic accuracy.

Run the following from `frontend/`:

```bash
npm run lint
npm run build
```

Check the API in PowerShell while the backend is running:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```
