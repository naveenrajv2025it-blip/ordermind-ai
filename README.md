# OrderMind AI

**Sarvam Year-End Hackathon** | [Open the live app](https://ordermind-ai-ashy.vercel.app/) (owner sign-in required) | [Demo walkthrough](DEMO.md) | **Demo video** [URL pending]

## The bakery problem

A customer asks for two milk buns in Tanglish. The owner has to copy the order, check the recipe and work out whether there is enough flour and milk while serving the next customer. A missed quantity can turn into a shortage at baking time.

## How it works

OrderMind AI turns speech or text into an unsaved order. The owner checks the product and quantity against the catalog, sees ingredient requirements alongside stock, and explicitly confirms the order. Two Milk Buns require 90 g flour and 50 ml milk. The app shows the full recipe and highlights shortages before the owner saves. Starting production is a separate action that deducts ingredients once.

The interface offers ten Indian languages plus English and Tanglish. See the [language test record](#order-language-and-end-to-end-checklist) for coverage.

## Quick setup

1. Clone [the repository](https://github.com/naveenrajv2025it-blip/ordermind-ai). Install Node.js 24 and Python 3.14. Copy the root `.env.example` to `.env`.
2. In a separate Supabase project, [apply all three migrations in order and seed the catalog](#supabase-setup-for-one-bakery).
3. [Create the owner](#phase-5-owner-setup). Set the Supabase URL, publishable key, owner UUID, TLS database URI and Sarvam key in the root `.env`.
4. [Run FastAPI and Vite](#local-setup) in separate terminals. Open [the local app](http://127.0.0.1:5173) and sign in. [Offline tests](#checks) use mocked Sarvam responses and temporary PostgreSQL.

## Architecture

- **React + Vite on Vercel** handles audio capture, editing and review. Supabase Auth issues the owner's session.
- **FastAPI on Railway** verifies the session and owner ID, enforces limits, calls Sarvam and validates drafts with Pydantic.
- **Supabase PostgreSQL** stores orders, recipes, stock movements, quotas and expiring job references. Recipe arithmetic and stock checks run on the backend. An invoice extraction or purchase suggestion stays a draft.

## Sarvam integration record

Nine products passed live feature checks during Phase 7. Voice Agents and Cowork are blocked and excluded from that count. See the [public test report](#phase-7-checks) for retries and limitations.

| Sarvam product | Bakery feature | Code location | Live verification |
| --- | --- | --- | --- |
| Saaras v4 | Short order transcription | `backend/sarvam_service.py` · `transcribe` | Public English WAV transcribed accurately after MIME fix |
| Sarvam-105B | Validate an unsaved draft | `backend/sarvam_service.py` · `parse_order` | Public browser passed after retries and review, one confirmed save |
| Bulbul v4 Flash | Confirmation preview | `backend/sarvam_service.py` · `speak` | Public English preview returned an audio player |
| Sarvam Translate | Owner translation alongside original | `backend/owner_tools.py` · `translate` | Public Tamil to English passed after source fix |
| Dictate | Editable shift note | `backend/owner_tools.py` · `dictate` | Public English audio returned an accurate editable note |
| Document AI | Supplier invoice draft | `backend/owner_tools.py` · `invoice`, `invoice_result` | Public invoice extracted and recovered after restart |
| Prism | Advisory order priority | `backend/owner_tools.py` · `priority` | Public advisory result routine, 94% |
| Token Factory · Gemma 4 | Purchase draft from shortages | `backend/owner_tools.py` · `purchase_list` | Public purchase draft matched all five shortages |
| Voice Agents | Owner-assisted customer conversation and reply import | `backend/agents.py` · `frontend/src/Extras.jsx` | Blocked. No configured workspace and committed agent. Mock session only |
| Content Studio | Dub an announcement, inspect progress and play WAV | `backend/dubbing.py` · `frontend/src/Extras.jsx` | Public revised Tamil dub played with freshness preserved. Earlier Hindi test passed |
| Indus Cowork | Editable daily checklist | `backend/agents.py` · `frontend/src/Extras.jsx` | Blocked. Live discovery returned zero agents. Checklist generation mocked only |

## Phase 7 · Production

- [OrderMind AI on Vercel](https://ordermind-ai-ashy.vercel.app) serves the static React build.
- [Railway health check](https://ordermind-api-production.up.railway.app/health) serves FastAPI. The API origin is `https://ordermind-api-production.up.railway.app`.
- These are manual deployments. A Git push does not update either service. The nine previously live integrations are retained. The product table below distinguishes previous checks from current public verification.

### Configure the existing bakery

1. Follow the Supabase and owner setup below. For an existing Phase 6 database, apply only [the private jobs and quotas migration](supabase/migrations/20261227172000_owner_jobs.sql) once as the migration role. It has already been applied to this bakery. Both tables have RLS enabled and no client grants. Keep the existing schema private and use the same database role for Railway.
2. In Railway production, set `APP_ENV=production`, `PORT=8080`, and `FRONTEND_ORIGINS=https://ordermind-ai-ashy.vercel.app`. Add `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_OWNER_ID`, `SUPABASE_DB_URL` with TLS, and `SARVAM_API_KEY` from protected configuration. Do not put values in build arguments, shell history or Git. Optional Voice Agents and Cowork settings remain unset. Railway's public domain must target port 8080.
3. In Supabase **Authentication → URL Configuration**, set Site URL to `https://ordermind-ai-ashy.vercel.app` and allow the exact redirect `https://ordermind-ai-ashy.vercel.app/`. Retain required localhost callbacks separately. See [Supabase redirect guidance](https://supabase.com/docs/guides/auth/redirect-urls). Password sign-in uses no redirect. It cannot verify recovery or invitation links.
4. Vercel production uses only `VITE_API_BASE_URL=https://ordermind-api-production.up.railway.app`. A local static build must set this variable before compiling. The browser obtains the Supabase URL and public key from FastAPI. No privileged environment file is needed in the frontend.

### Reproduce the deployments

Run the tests and security checks first. Use a logged-in [Railway CLI](https://docs.railway.com/guides/fastapi), with the correct production project linked. From the repository root upload only the backend directory. The Dockerfile starts one worker. The infrastructure definition in `infra/railway/.railway/railway.ts` pins the Dockerfile builder and health check and leaves variables unmanaged. For infrastructure changes install dependencies in `infra/railway`, link the existing project there, review `railway config plan` and only then apply it.

```bash
railway up ./backend --path-as-root --service ordermind-api --environment production
```

From `frontend`, install dependencies and build with the public HTTPS origin. For the [Vercel deployment](https://vercel.com/docs/frameworks/frontend/vite), stage the contents of the fresh `dist` directory and `vercel.json` together in an otherwise empty directory. Link that directory to the existing `ordermind-ai` project under the correct team, then run `vercel deploy --prod` there. Never upload the repository root. Verify the live asset hashes, sign-in, CORS and protected routes after each release.

```powershell
npm ci
$env:VITE_API_BASE_URL = "https://ordermind-api-production.up.railway.app"
npm run lint
npm run build
```

```bash
npm ci
export VITE_API_BASE_URL=https://ordermind-api-production.up.railway.app
npm run lint
npm run build
```

### Security and restart behavior

FastAPI verifies the bearer token with Supabase and checks the single designated owner. Production disables OpenAPI and interactive docs, rejects wildcard or insecure CORS origins and disables Uvicorn access logging. The only public application reads are health and publishable Auth configuration. Requests have a 256 KiB default body cap. Invoice uploads allow 5 MiB and audio 10 MiB plus 64 KiB for the multipart envelope. Content checks and existing duration limits still apply.

The single worker permits 300 non-health requests per rolling minute before verification. This shared limit can affect other requests during heavy traffic and resets on restart. PostgreSQL enforces separate atomic per-owner calendar-minute quotas across restarts. Four job or voice starts, 15 other AI submissions, 30 bakery submissions including reviews, and 60 AI status/access reads. A 429 means wait one minute. Limits reduce abuse but are not a spending cap.

Sarvam processes jobs asynchronously. No separate worker is needed for polling. FastAPI stores the owner, opaque ticket, provider reference, type, target language and timestamps in `bakery.owner_jobs`. No raw media or signed URLs are stored there. Tickets expire after 24 hours and expired records are cleared on subsequent submissions. The browser keeps the last ticket per tool in tab session storage. Use **Check extraction** or **Check dub status** after reload. Closing the tab, signing out, changing owners or provider expiry may prevent resuming. An interruption before the initial submission response reaches the browser may require checking Sarvam before retrying. Old in-memory Phase 6 tickets cannot be recovered.

### Final submission recheck

The public app opened an authenticated owner session. The [Tanglish recording example](DEMO.md) produced an unsaved draft on the first attempt. Review showed five shortages for two Milk Buns. The save button became available only after confirmation. **Demo Test** persisted after reload alongside **Phase Five Test** and **Phase Seven Test**. These are synthetic orders and count toward demand. All eight stock balances stayed at zero. The Gemma 4 purchase draft matched the combined requirements for four buns (180 g flour, 100 ml milk, 24 g sugar, 16 g butter and 2.8 g yeast). Sign-out returned to login after reload. Password entry was covered by the earlier Phase 7 run.

All 45 local tests, lint and the production build passed again. The four deployed frontend files matched the local build. The API returned 401 on all 29 anonymous operations and an invalid bearer token. Health and the approved CORS preflight returned 200. An untrusted origin received 400.

### Phase 7 checks

Local verification passed 45 backend tests, including temporary PostgreSQL, quota concurrency, ticket lookup after module reload, owner isolation, expiration, unauthorized users and body limits. Frontend lint and production build passed. The working tree, Git history and build were scanned for configured secrets. No matching values were found.

Public checks verified the Vercel build files against local output, Railway health and public Auth configuration, rejection of an invalid token, 401 on all 29 anonymous operations and CORS rejection for an untrusted origin. Environment files, Git configuration, application source paths and production docs returned 404. Repeated automated requests also encountered a Vercel challenge. Sampled Railway build and application logs contained no configured secret values.

The Supabase Auth dashboard confirmed the production Site URL and exact redirect listed in step 3. The browser test covered password sign-in and sign-out. Recovery and invitation email links remain untested.

The owner signed in on Vercel. Four live parsing attempts yielded an incomplete response, a misplaced customer label, a catalog mismatch and finally a valid draft with separate customer, product and quantity fields. Review showed five shortages. Saving required explicit confirmation. The new Phase Seven Test order (one Milk Bun) persisted alongside Phase Five Test after reload. Production was blocked. All eight stock levels stayed at zero with no movements. Sign-out followed by a reload returned to owner sign-in. The two orders together require 8 g butter, 90 g flour, 50 ml milk, 12 g sugar and 1.4 g yeast.

A single synthetic invoice and one dub were retrieved again after a Railway redeployment and browser reload using their original tickets. The extracted flour (2 kg) and sugar (1 kg) stayed in an editable draft. The revised English announcement explicitly mentioned freshly baked bread just out of the oven. Listening to the Tamil playback confirmed both ideas were present and the result was usable. Nothing was published. The 4.95-second dub costs approximately INR 3.30 before tax at INR 40/minute before rounding. Actual total credits debited were unavailable.

Two public WAV submissions failed before the fix. A direct comparison reproduced rejection of audio/vnd.wave. Sending explicit audio/wav restored the full English transcript on Railway. Browser microphone capture and all ten languages were not retested in production.

For translation, choose the source language explicitly for ambiguous scripts. The original automatic source value failed. The updated backend recognized Tamil script and translated the test request as "I need two milk buns today." A separate Mayura comparison incorrectly returned bowls of milk, so the app keeps Sarvam Translate. These spot checks do not establish accuracy across all languages.

## Owner tool details

Open **New order** for the multilingual voice, upload, text, review and confirmation flow. **Owner tools** contains the additional features. Navigating between these two views keeps order text in memory. Edits or importing a conversation replace the current draft. Navigating to Overview, Orders or Stock discards unsaved edits. Run `npm ci` in `frontend` after upgrading, then restart both servers. Phase 7 requires the private jobs and quotas migration.

### Customer voice intake

Use the [Voice Agents setup and prompt](VOICE_AGENT.md) and [Web SDK guide](https://docs.sarvam.ai/voice-agents/deploy/sdks/web). Set `SARVAM_VOICE_ORG_ID`, `SARVAM_VOICE_WORKSPACE_ID`, `SARVAM_VOICE_APP_ID` and `SARVAM_VOICE_VERSION` in the root environment. Use `SARVAM_VOICE_API_KEY` only if the current Sarvam key does not belong to that workspace. Keep both keys on the backend. The app has no agent creation or write tools.

**Check voice setup** verifies local configuration. The owner-only proxy requests a signed session for the configured agent and version when the owner starts a call. The browser receives the temporary connection grant. The SDK is stopped on exit or after a 50-second client timer. Timers cannot guarantee a billing ceiling. [Voice pricing](https://docs.sarvam.ai/voice-agents/pricing) lists ₹3.50 per started 60-second pulse before GST on pay as you go. No call was placed. The four settings above were absent, so workspace entitlement and the real agent's behavior remain unverified. Missing configuration does not establish account denial.

Only customer replies can be imported. Verify their context before parsing. The voice agent has no OrderMind credentials or save, availability or production tool. The external agent instructions and lack of connectors must be checked in Sarvam before use.

### Announcement dubbing

Choose source and destination, then a single-speaker WAV, M4A or MP3 between 1 and 10 seconds, at most 10 MiB. Preview it before **Start paid dub**. **Check dub status** reads the existing job. Play the resulting audio and verify the wording. Dismissal only clears the local ticket. The backend retains ticket mappings in PostgreSQL for 24 hours. Check Content Studio before resubmitting an uncertain or expired job.

`POST /api/ai/dubs` creates, uploads and starts one [Content Studio dubbing job](https://docs.sarvam.ai/creative/api/dubbing/overview). `GET /api/ai/dubs/{ticket}` returns progress, export status or the WAV. It uses the Ishita preset, one target, no voice cloning and no editor flow. Dubbing maps Odia to `or-IN`. Storage grants stay on the server. The upload receives no API key.

Two jobs ran using the same 2.084-second local synthetic announcement, “Fresh bread is ready.” The first creation attempt stopped before upload when the service returned an S3 hostname. After allowing the specific studio bucket, the backend completed a Hindi dub and the browser completed a Tamil dub. Hindi said “ताज़ा ब्रेड तैयार है”. The Tamil result sounded like “bread ready” and omitted “fresh”. Both WAVs decoded and the browser played the Tamil result to the end. No announcement was published.

At ₹40 per minute per target, the two jobs total roughly ₹2.78 by raw duration, or ₹4 if each clip rounds up to three seconds. Sarvam bills whole seconds. These are estimates before tax. One additional live order parse was made. Exact token usage, credit balance and debit were unavailable. No Voice Agents call or Cowork run was made.

### Cowork daily checklist

Create a dedicated agent in **Indus Cowork** without tools, connectors, credentials or scheduled actions. Share it with the workspace key's user. Configure `SARVAM_COWORK_AGENT_ID` with that agent ID and restart FastAPI. [Sarvam distinguishes Cowork agents from managed agents](https://docs.sarvam.ai/managed-agents/cli/commands). The owner must verify the agent's origin and permissions in Cowork. A visible agent alone does not prove its origin or run access.

`GET /api/ai/cowork/access` checks the [authenticated agent list](https://docs.sarvam.ai/managed-agents/authentication). During verification `GET /v2/agents` returned `total: 0` and no agent ID was configured. No account-wide entitlement conclusion is possible. `POST /api/ai/cowork/tasks` uses the [conversation and response endpoints](https://docs.sarvam.ai/managed-agents/features/send-messages) only if configured. It summarizes all unproduced orders and recipe shortages from a read-only snapshot. No customer contact details or free-text instructions are sent. The list is an editable suggestion, with no automatic purchases, production or updates. Empty demand skips inference. The backend stops waiting after a bounded number of status checks. A remote run can continue after a timeout.

### Phase 6 verification

- 39 offline backend tests passed, including a temporary PostgreSQL cluster, mocked agent and dubbing contracts, language regression and authorization tests. Frontend lint and production build passed.
- All 29 private HTTP operations on the running server returned 401 without credentials. Invalid tokens were rejected on all three new product groups. The offline non-owner tests returned 403 across private operations.
- A signed-in browser restored the real owner session. Verified the prior order, separate tools, access errors, dubbing playback, unsaved parse, five shortages and disabled save before confirmation. Checked 375 px and 1280 px viewports. No additional order was saved through the browser.
- Hosted PostgreSQL was exercised through the actual backend handler functions with one shared connection and forced rollback, outside the HTTP authentication layer. A separate temporary Milk Bun order received 4 g butter, 45 g flour, 25 ml milk, 6 g sugar and 0.7 g yeast. Each receipt was retried. Starting production twice issued exactly five deductions in total. The transaction contained two orders and ten movements. A fresh connection after rollback confirmed one original **Phase Five Test** order, zero movements and no temporary order. No Phase 6 test data persisted in Supabase.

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

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Sign in after configuring the owner below. Run `npm ci` again when upgrading from Phase 4.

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

Set `SARVAM_API_KEY` in the root `.env` and restart FastAPI. The health check runs without credentials. `FRONTEND_ORIGINS` lists allowed browser origins separated by commas. Protected AI requests require PostgreSQL for owner quotas.

The frontend defaults to `http://127.0.0.1:8000` as its API base URL. To override it, copy `frontend/.env.example` to `frontend/.env` and edit `VITE_API_BASE_URL`. Restart Vite after modifying the file.

Keep credentials in the root `.env` file. All `.env` files other than the example templates are Git-ignored. Vite exposes `VITE_` variables to client-side code, so use them only for public configuration.

## Supabase setup for one bakery

1. In the Supabase SQL Editor, apply [the initial schema](supabase/migrations/20261225064907_bakery.sql) followed by [the Phase 4 migration](supabase/migrations/20261226142326_stock_policy.sql) once as database owner. Then apply [the jobs and quotas migration](supabase/migrations/20261227172000_owner_jobs.sql). Existing installations should apply only missing migrations. Keep the private `bakery` schema outside exposed Data API schemas.
2. Run [seed.sql](supabase/seed.sql) in the same SQL Editor. Repeating the seed skips existing records. The initial catalog contains Chocolate Cake, Vanilla Cake and Milk Bun by the piece, plus Butter Biscuits by kilogram. Recipe quantities represent one sales unit. Inventory changes use signed quantities in the ingredient's unit.
3. In the project **Connect** panel, copy the PostgreSQL direct connection URI or the session pooler URI for IPv4. Use the same owner role as the migration, URL-encode special characters in the database password and require TLS with `sslmode=require`. Set the full URI as `SUPABASE_DB_URL` in the root `.env`. Restart FastAPI. The backend connects with Psycopg. A Supabase API key cannot substitute for the database URI.
4. Set up the owner below. Use the **Authorize** control in [FastAPI docs](http://127.0.0.1:8000/docs) with a current owner access token to check that `GET /api/products` returns four products on a fresh project. Keep the service on loopback.

The SQL Editor procedure applies the files manually. If you manage migrations with the Supabase CLI, use its migration workflow instead of applying the same SQL twice. [Connections](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Migrations](https://supabase.com/docs/guides/deployment/database-migrations) · [Seeding](https://supabase.com/docs/guides/local-development/seeding-your-database)

## Phase 5 owner setup

Use the same Supabase project for Auth and the database.

1. In Supabase **Authentication > Providers**, enable email/password. Disable public signup for a private bakery. Under **Authentication > Users**, add the intended owner with a strong password. Confirm the email through the configured verification flow or auto-confirm only a verified owner. Copy the user UID from that row.
2. In the root `.env`, set the three values below. Copy the project URL from **Connect** and the publishable key from **Settings > API Keys**. Leave the existing `SUPABASE_DB_URL` and `SARVAM_API_KEY` on the backend. Never use a secret key, service role key or database password as the publishable key. No owner password belongs in an environment file.

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_REPLACE_ME
SUPABASE_OWNER_ID=REPLACE_WITH_USER_UUID
```

3. Restart FastAPI and sign in on the React page with the owner's email and password. To transfer access, replace the owner UUID and restart all backend workers. Revoke the former account's sessions in Supabase. Never paste tokens in chat, URLs or source control.

The browser uses [Supabase password sign-in](https://supabase.com/docs/reference/javascript/auth-signinwithpassword) with tab session storage and automatic token refresh. Sign out before leaving a shared device. Only the project URL and [publishable key](https://supabase.com/docs/guides/api/api-keys) are returned by public `GET /api/auth/config`. Health and local API documentation are also public. The client sends the access token in the Authorization bearer header. FastAPI calls the [Auth user endpoint](https://supabase.com/docs/reference/javascript/auth-getuser) on each private request, including `GET /api/auth/owner`, catalog, orders, inventory and all AI integrations. It compares the verified user ID to the server setting. Missing or rejected sessions get 401, other users get 403 and configuration or verification failures block access with 503. User metadata cannot grant access. For production follow the Phase 7 settings above.

### Dashboard walkthrough

- **Overview** shows five recent orders, pending shortages, balances and six movements. Refresh to fetch current data. **Orders** shows up to 100 saved orders. Select a row for details and current production requirements.
- **New order** opens the multilingual workspace. Type or record an order. Review the unsaved draft, resolve questions and compare the recipe with stock. Check the review box and select **Confirm and save order**. Leaving this workspace discards unsaved edits.
- Reopen the order and verify stock is unchanged. **Stock** shows low balances, shortages and the latest 50 movements. Use **Record stock received** only for actual receipts. Retry a failed receipt without editing or leaving the form to reuse its request ID. After an uncertain network result, check history before starting a fresh receipt.
- On the saved order, check the recipe, acknowledge ingredient use and select **Record production and deduct stock** only when issuing ingredients. Check balances and history again. Sign out and reload to check access is closed.

### Phase 5 verification scope

The offline suite mocks Supabase Auth for boundary tests and substitutes an authorized owner for existing business tests. It checks every private route against missing and non-owner sessions. The browser walkthrough used a temporary Auth HTTP fixture with the real Supabase JS client, local PostgreSQL and one live Sarvam parse. Two chocolate cakes used 360 g flour only after production. Phone-width checks covered saved order details and stock. A subsequent hosted check verified owner sign-in, a live Sarvam clarification and corrected parse, catalog review, explicit saving of one Phase Five Test milk bun, and retrieval after a page reload. All eight ingredient balances stayed at zero. The dashboard showed five shortages and blocked production. The test order remains in pending demand. Hosted production, receipts and token renewal after expiry were not exercised in Phase 5.

## Review and save

1. Parse an order on the New order page. Correct missing details in the input and parse again if clarification is needed. For example, change “some buns” to “two milk buns”.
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

The database connection uses the migration role and can bypass RLS. Keep the bakery schema private. All application reads and writes go through owner verification. Movements record a reason, time and IDs. They do not store an operator UUID.

The New order page shows the current recipe breakdown before confirmation. Two Vanilla Cakes and 0.5 kg of Butter Biscuits need 2 × 200 g + 0.5 × 530 g = 665 g of flour. With 600 g available the shortage is 65 g. Review covers the proposed order alone. Use the requirements endpoint for combined confirmed demand. Each calculation uses the current recipe per sales unit. Missing recipes, incompatible units and fractional ingredient pieces block calculation. Review recipe changes before starting production.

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

## New order

1. Record on localhost with microphone permission or upload audio. Review the clip and click **Transcribe audio**. Recording stops automatically after 29 seconds.
2. Edit the transcript, type a new order or choose a sample. Click **Parse order**. Review the JSON and clarify any questions by editing and parsing again.
3. Review the editable summary before clicking **Generate audio**. The selected language controls the voice, confirmation question, pickup and delivery labels, and seeded product translations. Customer names, free text and instructions keep their extracted wording. Check the preview for mixed scripts before playback. An ambiguous draft prompts for clarification.

### Order language and end-to-end checklist

Select **Order language** before recording or choosing the example. The reusable `OrderLanguage` component reads the catalog from `GET /api/ai/languages`. The New order page remembers the selection locally under `orderLanguage`. New order and Owner tools share this selector. English uses `en-IN` and `simran_en_customer`. Tanglish uses automatic code-mixed recognition, a Tamil parsing hint and Tamil preview. The default detection option preserves automatic recognition and English preview.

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

Install the updated backend requirements (including Pillow and pypdf) and restart FastAPI. Each tool uses the existing backend `SARVAM_API_KEY`. The page sends content only when you ask for that operation. These tools require an owner session. Keep the development server on loopback. Drafts and edits live in page memory. Reloading clears them.

All routes below use the prefix `/api/ai`. They never call order or stock write endpoints.

| Tool | Route | Workflow |
| --- | --- | --- |
| [Translate](https://docs.sarvam.ai/api/api-guides-tutorials/text-processing/translation) | POST `/translate` | Type or transcribe an order, choose a different owner language and translate. Uses `sarvam-translate:v1` with `text` (up to 2,000 characters), optional `source` and required `target`. Compare both versions. Parsing continues to use the original. |
| [Dictate](https://docs.sarvam.ai/api/api-guides-tutorials/dictate/overview) | POST `/dictate` | Record a separate shift note or upload a clip as `file` with optional `language_code` (30 seconds, 10 MiB). The clean preset removes hesitations. Edit the result and check numbers. A fallback transcript is labeled raw. |
| [Document AI](https://docs.sarvam.ai/doc-ai/extract/overview) | POST `/invoice`, GET `/invoice/{ticket}` | Submit a single unencrypted PDF page, JPEG or PNG as `file` (5 MiB, images up to 20 MP). Basic extraction returns a ticket. The page checks progress automatically, then **Check extraction** resumes polling without uploading again. Review names, quantities, units and unit prices against the original. Missing fields stay blank. Record actual receipts separately using the inventory workflow. |
| [Prism](https://docs.sarvam.ai/api/token-factory/decisions-api) | POST `/priority` | Send order `text` to `sarvam-prism`. The result is an advisory choice of urgent, review or routine with the selected option's probability. The owner decides what to do. |
| [Token Factory](https://docs.sarvam.ai/api/token-factory/chat-completions) | POST `/purchase-list` | Draft from current shortages for confirmed, unproduced orders. Empty demand skips inference. Open-weight Gemma 4 31B (`gemma4`, Chat Completions V2) groups up to 50 ingredient names by shopping section. The backend requires every index exactly once and supplies the original quantities and units. Refresh before purchasing if stock or orders change. |

Invoice tickets are opaque and valid for up to 24 hours across backend restarts. Failed and partial extractions are rejected. Avoid resubmitting a slow job because a new submission can cost credits.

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

The optional live AI smoke test prompts for the signed-in owner access token with hidden input and spends Sarvam credits. Each case makes up to three provider calls and uses the generated speech as transcription input. Inspect the output for accuracy.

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
