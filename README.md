# OrderMind AI

Sarvam Year-End Hackathon · Phase 4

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

Phase 4 adds ingredient planning and stock movements for one bakery. Parsing creates an in-memory draft. Saving a confirmed order adds demand without reserving or consuming ingredients. Record deliveries and production separately.

## Project structure

```text
sarvam-hac/
├── backend/
│   ├── main.py
│   ├── orders.py
│   ├── database.py
│   ├── inventory.py
│   ├── test_orders.py
│   ├── ai_routes.py
│   ├── schemas.py
│   ├── sarvam_service.py
│   ├── test_ai.py
│   ├── live_smoke.py
│   └── requirements.txt
├── supabase/
│   ├── migrations/
│   └── seed.sql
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

Install Node.js 24 (with npm) and Python 3.14. Start both terminals in the project root. In terminal 1, run the backend commands for your operating system. In terminal 2, run the frontend commands.

### Backend (terminal 1)

#### Windows PowerShell

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

#### macOS/Linux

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
| [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) | FastAPI health check |
| `http://127.0.0.1:8000/docs` | Interactive OpenAPI documentation |

The `GET /health` endpoint returns HTTP 200 with:

```json
{"status": "ok", "service": "OrderMind AI"}
```

## Environment configuration

Set `SARVAM_API_KEY` in the root `.env` and restart FastAPI. The health check runs without credentials. `FRONTEND_ORIGINS` lists allowed browser origins separated by commas. The AI endpoints work independently of PostgreSQL.

The frontend defaults to `http://127.0.0.1:8000` as its API base URL. To override it, copy `frontend/.env.example` to `frontend/.env` and edit `VITE_API_BASE_URL`. Restart Vite after modifying the file.

Keep credentials in the root `.env` file. All `.env` files other than the example templates are Git-ignored. Vite exposes `VITE_` variables to client-side code, so use them only for public configuration.

## Supabase setup for one bakery

1. In the Supabase SQL Editor, apply [the initial schema](supabase/migrations/20261225064907_bakery.sql) followed by [the Phase 4 migration](supabase/migrations/20261226142326_stock_policy.sql) once as database owner. Existing Phase 3 installations need only the second file. Keep the private `bakery` schema outside exposed Data API schemas.
2. Run [seed.sql](supabase/seed.sql) in the same SQL Editor. Repeating the seed skips existing records. The initial catalog contains Chocolate Cake, Vanilla Cake and Milk Bun by the piece, plus Butter Biscuits by kilogram. Recipe quantities represent one sales unit. Inventory changes use signed quantities in the ingredient's unit.
3. In the project **Connect** panel, copy the PostgreSQL direct connection URI or the session pooler URI for IPv4. Use the same owner role as the migration, URL-encode special characters in the database password and require TLS with `sslmode=require`. Set the full URI as `SUPABASE_DB_URL` in the root `.env`. Restart FastAPI. The backend connects with Psycopg. A Supabase API key cannot substitute for the database URI.
4. Open [products](http://127.0.0.1:8000/api/products) and verify four products on a fresh project. Use [FastAPI docs](http://127.0.0.1:8000/docs) to test the order routes. Keep this unauthenticated testing service on loopback.

The SQL Editor procedure applies the files manually. If you manage migrations with the Supabase CLI, use its migration workflow instead of applying the same SQL twice. [Connections](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Migrations](https://supabase.com/docs/guides/deployment/database-migrations) · [Seeding](https://supabase.com/docs/guides/local-development/seeding-your-database)

## Review and save

1. Parse an order on the testing page. Correct missing details in the input and parse again if clarification is needed. For example, change “some buns” to “two milk buns”.
2. Select **Review against catalog**. Check the matched products and quantities against the original text. Names and aliases match case-insensitively. Omitted units are accepted for piece counts only. Weight requires explicit kg. Quantities must be positive, with whole pieces or up to three decimals for kg.
3. Check **I reviewed the items and order details** and select **Confirm and save order**. The page displays the saved UUID after the transaction commits. A retry of the same confirmation reuses its UUID. Editing the source starts a fresh draft.

| Route | Contract |
| --- | --- |
| `GET /api/products` | Active products with IDs, aliases and sales units |
| `POST /api/orders/review` | Send the parsed JSON directly. Returns a request UUID, draft and matched lines without writes |
| `POST /api/orders` | Send `confirmed` as JSON boolean true, the review's `request_id` and `draft`, and `product_ids` as the ordered array of each line's `product_id` |
| `GET /api/orders?limit=25` | Latest confirmed orders, maximum 100 |
| `GET /api/orders/{order_id}` | Saved UUID, creation time, original draft and product IDs |

Save validates the draft and catalog again. Customer details, order and lines commit together. Customer details are recorded per order when provided. Missing details, unsupported units and unknown products return 422. A changed catalog selection or conflicting retry returns 409. Missing orders return 404. Connection and setup failures return 503. After a lost response, retrieve the request UUID or retry the same payload.

## Ingredients and stock

**Access limitation.** FastAPI has no user authentication or role checks. Anyone who can reach it can read orders and confirm order, receipt and production writes. CORS and confirmation flags do not authenticate users. The backend uses the database owner connection, which bypasses RLS. Keep the service local and the database URI in the root `.env`. Movement history records a reason, time and IDs but cannot establish the operator's identity.

The testing page shows the current recipe breakdown before confirmation. Two Vanilla Cakes and 0.5 kg of Butter Biscuits need 2 × 200 g + 0.5 × 530 g = 665 g of flour. With 600 g available the shortage is 65 g. Review covers the proposed order alone. Use the requirements endpoint for combined confirmed demand. Each calculation uses the current recipe per sales unit. Missing recipes, incompatible units and fractional ingredient pieces block calculation. Review recipe changes before starting production.

Stock starts at zero and equals the sum of signed movements. The sample reorder levels in `bakery.ingredients.low_threshold` are editable in SQL in each ingredient's own unit. Low stock means available quantity is at or below that level. The plan also flags projected low stock after use. Orders can be confirmed during shortages. Production requires enough stock for every ingredient.

Use [FastAPI docs](http://127.0.0.1:8000/docs) to perform inventory actions. All paths below start with `/api/inventory`.

| Method and path | Result |
| --- | --- |
| GET `/stock` | Ingredient IDs, balances, units, thresholds and low flags |
| GET `/requirements` | Total demand across confirmed orders awaiting production, including per-line calculations |
| GET `/shortages` | Pending ingredients with a positive shortage |
| GET `/orders/{order_id}/requirements` | Current order requirements or previously issued movements |
| GET `/movements` | Newest first, with optional `ingredient_id`, `order_id`, `limit` (1–200) and `offset` |
| POST `/receive` | Record a positive quantity in the exact ingredient unit |
| POST `/orders/{order_id}/produce` | Issue the entire recipe once when production begins |

For receipt, replace the ingredient ID with one from stock and create a fresh request UUID for each physical delivery line. Reuse that UUID when retrying. Changed receipt details with the same ID return 409.

```json
{
  "request_id": "25eb8943-4765-4539-b6c3-f70b1820a092",
  "ingredient_id": "REPLACE_WITH_FLOUR_UUID",
  "quantity": 1000,
  "unit": "g",
  "reason": "Flour delivery, invoice 42",
  "confirmed": true
}
```

For production, supply the saved order UUID in the path and send this body only when ingredients are issued.

```json
{"confirmed": true, "reason": "Morning bake, batch 12"}
```

Production locks the order and ingredient rows in a stable order, rechecks balances and records all deductions in one transaction. A shortage returns 409 with no deductions. Repeating production returns the prior movements with `already_produced` set to true. Each order can be produced once in full. Use the API for all writes so every writer follows the same locks.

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

From `backend/` with the virtual environment active, run the offline suite. Put PostgreSQL 17's `bin` directory on PATH so `initdb` and `pg_ctl` are available. Run as a regular user. The integration tests start an isolated temporary PostgreSQL cluster, apply the migration, seed twice, test confirmation, retries and rollback, then remove the cluster. They skip when the tools are missing. Sarvam is mocked and the tests never connect to your hosted database.

```bash
python -m unittest -v
```

The optional live AI smoke test spends Sarvam credits. Each case makes up to three provider calls and uses the generated speech as transcription input. Inspect the output for accuracy.

```bash
python -X utf8 live_smoke.py --live --case Tamil
```

Run the following from `frontend/`:

```bash
npm run lint
npm run build
```

Check the API in PowerShell while the backend is running:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```
