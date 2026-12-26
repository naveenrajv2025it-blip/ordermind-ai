# OrderMind AI

Sarvam Year-End Hackathon · Phase 4

OrderMind AI handles bakery orders in ten Indian languages, English and Tanglish (Tamil mixed with English).

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React + Vite |
| Backend | Python + FastAPI + Uvicorn |
| Database | Supabase PostgreSQL |
| Speech recognition | Sarvam Saaras (Speech-to-Text) |
| Language understanding | Sarvam LLM |
| Speech synthesis | Sarvam Bulbul (Text-to-Speech) |
| Owner tools | Sarvam Translate, Dictate, Document AI Extract, Prism and Gemma 4 on Token Factory |

Phase 4 adds ingredient planning and stock movements for one bakery. Parsing creates an in-memory draft. Saving a confirmed order adds demand without reserving or consuming ingredients. Record deliveries and production separately.

## Project structure

```text
sarvam-hac/
├── backend/
│   ├── main.py
│   ├── orders.py
│   ├── database.py
│   ├── inventory.py
│   ├── owner_tools.py
│   ├── test_owner_tools.py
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
3. Review the editable summary before clicking **Generate audio**. The selected language controls the voice, confirmation question, pickup and delivery labels, and seeded product translations. Customer names, free text and instructions keep their extracted wording. Check the preview for mixed scripts before playback. An ambiguous draft prompts for clarification.

### Order language and end-to-end checklist

Select **Order language** before recording or choosing the example. The reusable `OrderLanguage` component reads the catalog from `GET /api/ai/languages`. The testing page remembers the selection locally under `orderLanguage`. A future dashboard can reuse this selector. English uses `en-IN` and `simran_en_customer`. Tanglish uses automatic code-mixed recognition, a Tamil parsing hint and Tamil preview. The default detection option preserves automatic recognition and English preview.

Use each row as a separate manual test. The examples deliberately request the same products for comparison. The boxes track manual checks, independent of the offline suite.

| Language | REST code | Bulbul v4 Flash speaker | Example | Checklist |
| --- | --- | --- | --- | --- |
| Tamil | `ta-IN` | `gokul_ta_narration` | மாயாவுக்கு இரண்டு சாக்லேட் கேக் வேண்டும். நட்ஸ் சேர்க்க வேண்டாம். | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Hindi | `hi-IN` | `ritu_hi_customer` | माया के लिए दो चॉकलेट केक चाहिए। मेवे मत डालना। | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Telugu | `te-IN` | `kavitha_te_conversation` | మాయ కోసం రెండు చాక్లెట్ కేకులు కావాలి. నట్స్ వేయకండి. | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Malayalam | `ml-IN` | `sreejith_ml_customer` | മായയ്ക്ക് രണ്ട് ചോക്ലേറ്റ് കേക്ക് വേണം. നട്സ് ചേർക്കരുത്. | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Kannada | `kn-IN` | `chaitra_kn_conversation` | ಮಾಯಾಗೆ ಎರಡು ಚಾಕೊಲೇಟ್ ಕೇಕ್ ಬೇಕು. ನಟ್ಸ್ ಹಾಕಬೇಡಿ. | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Bengali | `bn-IN` | `roopa_bn_conversational` | মায়ার জন্য দুটো চকলেট কেক চাই। বাদাম দেবেন না। | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Marathi | `mr-IN` | `ishita_mr_conversational` | मायासाठी दोन चॉकलेट केक हवे आहेत. सुकामेवा घालू नका. | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Gujarati | `gu-IN` | `pooja_gu_customer` | માયા માટે બે ચોકલેટ કેક જોઈએ. સૂકો મેવો નાખશો નહીં. | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Punjabi | `pa-IN` | `harpreet_pa_narration` | ਮਾਇਆ ਲਈ ਦੋ ਚਾਕਲੇਟ ਕੇਕ ਚਾਹੀਦੇ ਹਨ। ਮੇਵੇ ਨਾ ਪਾਉਣਾ। | ☐ T ☐ S ☐ V ☐ R ☐ C |
| Odia | `od-IN` | `ipsita_or_customer` | ମାୟାଙ୍କ ପାଇଁ ଦୁଇଟି ଚକୋଲେଟ୍ କେକ୍ ଦରକାର। ବାଦାମ ପକାନ୍ତୁ ନାହିଁ। | ☐ T ☐ S ☐ V ☐ R ☐ C |

- **T — Typed**. Parse the example. Verify Maya, two chocolate cakes, the instruction to omit nuts and empty unspecified fields. Remove the quantity and check for a clarification before restoring it.
- **S — Spoken**. Record the same order, transcribe and parse. Check the quantity, name, product and negative instruction against the source. English words in a native-script transcript are expected in code-mixed mode.
- **V — Voice**. Generate and play the editable confirmation. Verify the language, pronunciation, amount and instruction with a fluent listener.
- **R — Review**. Verify Chocolate Cake, two pieces and 360 g flour. Inspect the other calculations, balances and shortages. Confirm that parsing and review produce no database writes.
- **C — Confirm**. In a test database, check the review box, explicitly save and retrieve the UUID. Compare the stored draft and outstanding demand. Check that stock remains unchanged.

Native product matching uses exact normalized aliases for the four seed products. Add additional spellings to `bakery.products.aliases` for your own catalog. Unknown and conflicting names require correction. This flow does not infer recipe substitutions from free-text instructions.

The pinned SDK accepts voice IDs as strings. Its type hints predate the dedicated Malayalam and Odia voices. Sarvam uses `od-IN` for REST speech and the `or` suffix in the Odia speaker name. [Supported languages](https://docs.sarvam.ai/api/getting-started/supported-languages) · [Voice catalog update](https://docs.sarvam.ai/changelog/2026/12/23) · [Bulbul guidance](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/best-practices)

Each action sends the relevant input to Sarvam through FastAPI. Replay uses the current audio locally. SDK calls use a 45-second timeout with automatic retries disabled. The browser stops waiting after 60 seconds.

### POST endpoints

| Path | Request | Result |
| --- | --- | --- |
| `/api/ai/transcribe` | Multipart `file`, optional `language_code`, up to 10 MiB and 30 seconds | Transcript and language code, nullable |
| `/api/ai/parse-order` | JSON `{"text":"Two chocolate cakes","language_code":"en-IN"}`, optional code, up to 2,000 characters | Validated draft with items, customer, delivery, instructions and clarification fields |
| `/api/ai/speak` | JSON `{"text":"Two cakes, correct?","language_code":"en-IN"}`, up to 1,000 characters, any catalog code | Binary `audio/wav` at 16 kHz |

PyAV checks audio locally before transcription. Supported extensions include WAV, MP3, WebM, OGG, Opus, M4A, MP4, AAC, FLAC, AIFF, AMR and WMA. Saaras v4 uses automatic detection and code-mixed output. Tanglish can return Tamil script alongside English words with a dominant language such as `ta-IN`. [Saaras REST guide](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api)

Sarvam-105B uses Chat Completions V2 with a strict JSON schema and a 1,500-token response cap. Pydantic validates the result. Missing scalar values use null and missing lists use empty arrays. Review model interpretations against the source before acting on them. [Chat completions](https://docs.sarvam.ai/api/token-factory/chat-completions)

FastAPI decodes Bulbul's base64 WAV for browser playback. [Bulbul REST guide](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api)

Errors use HTTP 413 for excess upload size, 415 for unsupported extensions, 422 for invalid inputs, 429 for rate limits, 502 for network or invalid provider responses, 503 for configuration, access or credit issues, and 504 for upstream timeouts.

## Owner tools

Install the updated backend requirements (including Pillow and pypdf) and restart FastAPI. Each tool uses the existing backend `SARVAM_API_KEY`. The page sends content only when you ask for that operation. These tools share the local testing API's lack of user authentication. Keep the server on loopback. Drafts and edits live in page memory. Reloading clears them.

All routes below use the prefix `/api/ai`. They never call order or stock write endpoints.

| Tool | Route | Workflow |
| --- | --- | --- |
| [Translate](https://docs.sarvam.ai/api/api-guides-tutorials/text-processing/translation) | POST `/translate` | Type or transcribe an order, choose a different owner language and translate. Uses `sarvam-translate:v1` with `text` (up to 2,000 characters), optional `source` and required `target`. Compare both versions. Parsing continues to use the original. |
| [Dictate](https://docs.sarvam.ai/api/api-guides-tutorials/dictate/overview) | POST `/dictate` | Record a separate shift note or upload a clip as `file` with optional `language_code` (30 seconds, 10 MiB). The clean preset removes hesitations. Edit the result and check numbers. A fallback transcript is labeled raw. |
| [Document AI](https://docs.sarvam.ai/doc-ai/extract/overview) | POST `/invoice`, GET `/invoice/{ticket}` | Submit a single unencrypted PDF page, JPEG or PNG as `file` (5 MiB, images up to 20 MP). Basic extraction returns a ticket. The page checks progress automatically, then **Check extraction** resumes polling without uploading again. Review names, quantities, units and unit prices against the original. Missing fields stay blank. Record actual receipts separately using the inventory workflow. |
| [Prism](https://docs.sarvam.ai/api/token-factory/decisions-api) | POST `/priority` | Send order `text` to `sarvam-prism`. The result is an advisory choice of urgent, review or routine with the selected option's probability. The owner decides what to do. |
| [Token Factory](https://docs.sarvam.ai/api/token-factory/chat-completions) | POST `/purchase-list` | Draft from current shortages for confirmed, unproduced orders. Empty demand skips inference. Open-weight Gemma 4 31B (`gemma4`, Chat Completions V2) groups up to 50 ingredient names by shopping section. The backend requires every index exactly once and supplies the original quantities and units. Refresh before purchasing if stock or orders change. |

Invoice tickets are opaque and valid for up to 15 minutes in a single FastAPI process. Restarting the server or exceeding 100 pending/recent tickets can expire them earlier. Failed and partial extractions are rejected. Avoid resubmitting a slow job because a new submission can cost credits.

### Live verification and credit record

Synthetic inputs were submitted through the FastAPI test client with real Sarvam services. The purchase test used an isolated local PostgreSQL cluster. No supplier purchase, production movement or hosted database write was made. The first purchase draft mislabeled dry goods as produce. The second call verified the revised categories.

| Product | Live usage | Estimated pay-as-you-go cost in INR |
| --- | --- | ---: |
| Translate | 13 Hindi input characters | 0.026000 |
| Dictate | 3.654 seconds of synthesized English speech | 0.030450 |
| Document AI Extract | 1 basic page, 1 status check and 1 result fetch | 1.000000 |
| Prism | 102 input tokens | 0.000408 |
| Gemma 4 | 2 requests, 275 uncached input and 312 output tokens total | 0.037705 |
| **Total** | **6 inference requests plus 2 document reads** | **1.094563** |

This estimate uses [Sarvam's published prices](https://docs.sarvam.ai/api/getting-started/pricing) before tax and account-specific adjustments. The actual account debit was unavailable. Offline tests use mock responses and spend zero credits.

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
