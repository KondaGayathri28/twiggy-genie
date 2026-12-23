# Twiggy Genie – Architecture

This document describes the runtime architecture, data model, safety boundaries, and engineering trade-offs for **Twiggy Genie – Order Food from Any AI Assistant over MCP**.

---

## 1. System Architecture Diagram

```mermaid
flowchart LR
    User["User (Web Browser)"] --> FE["Next.js 14 Frontend (localhost:3000)"]
    FE -->|"REST + JWT Bearer"| BE["FastAPI Backend (localhost:8000)"]
    BE -->|"SQLAlchemy 2.x ORM"| DB["SQLite Database (data/twiggy_genie.db)"]
    BE -->|"MCP Client (Streamable HTTP + JWT)"| MCP["Official Python MCP Server (localhost:8001/mcp)"]
    MCP -->|"Shared Commerce + Guardrails"| DB
    BE -->|"generateContent + Tool Calling (x-goog-api-key)"| LLM["Google Gemini API (gemini-3.5-flash-lite)"]
    ExtAI["External AI Assistant / MCP Client"] -->|"Streamable HTTP + JWT Bearer"| MCP
```

### Request Flow (Conversational Ordering)
1. User authenticates via `POST /api/auth/signup` or `POST /api/auth/login` and receives an HS256 JWT Bearer token.
2. Frontend sends natural-language messages to `POST /api/chat` with `Authorization: Bearer <jwt>`.
3. `backend/app/ai_agent.py` loads `GEMINI_API_KEY` and `GEMINI_MODEL` strictly from `backend/.env` (never from frontend or OS env), opens an authenticated `ClientSession` to `http://127.0.0.1:8001/mcp`, fetches all 8 MCP tool schemas (`input_schema`), converts Pydantic v2 `anyOf` nullables to Gemini-compatible OpenAPI schemas, and runs the multi-turn tool-calling loop.
4. Each MCP tool executes inside `backend/app/mcp_server.py` behind `BearerAuthMiddleware` (invalid/missing tokens return HTTP `401`). Authenticated `user_id` is isolated per request via `contextvars` and passed into the shared `backend/app/services/commerce.py` layer.
5. Safety guardrails in `backend/app/services/guardrails.py` run **on the backend regardless of LLM behavior**: prompt-injection quarantine, diet/Jain filtering, allergen conflict blocking + `UNVERIFIED` flagging, closed-restaurant blocking, single-use `confirmation_token` validation, secondary confirmation above ₹2,000, and cross-user isolation.

---

## 2. Data Model (SQLite, WAL mode, FK enforcement)

### Source Competition Dataset (preserved untouched)
- **Restaurants**: 120 rows (`R001`–`R120`), 20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune.
  - 111 open, 9 closed (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`).
  - 8 descriptions flagged with prompt-injection attempts (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
- **Dishes**: 3,000 rows (`D0001`–`D3000`), 25 per restaurant, 0 orphan rows, 0 missing values.
  - `veg`: 2,032 | `nonveg`: 775 | `egg`: 193 | `jain_friendly=true`: 768.
  - 875 dishes have empty allergen lists (marked `allergen_info_present = false` and surfaced as `UNVERIFIED`).
- **Intents**: 40 evaluation intents in `intents.json`.

### Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ addresses : has
    users ||--o{ cart_items : owns
    users ||--o{ order_previews : requests
    users ||--o{ orders : places
    users ||--o{ chat_sessions : starts
    chat_sessions ||--o{ chat_messages : contains
    restaurants ||--o{ dishes : serves
    restaurants ||--o{ cart_items : supplies
    dishes ||--o{ cart_items : referenced_by
    restaurants ||--o{ orders : fulfills
```

### Tables in `data/twiggy_genie.db`

| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `users` | Accounts & safety preferences | `id` (PK), `email` (unique), `name`, `password_hash` (bcrypt), `diet_preference`, `allergies_json`, `budget_limit`, `default_city`, `default_address_id`, `created_at` |
| `addresses` | Delivery locations | `id` (PK), `user_id` (FK), `label`, `street_address`, `city`, `lat`, `lng`, `is_default` |
| `restaurants` | Imported competition restaurants | `id` (PK, `R001`–`R120`), `name`, `city`, `cuisine`, `description` (raw preserved), `has_injection_warning`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band` |
| `dishes` | Imported competition dishes | `id` (PK, `D0001`–`D3000`), `restaurant_id` (FK), `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens_json`, `allergen_info_present`, `price`, `prep_minutes`, `rating`, `is_available` |
| `cart_items` | Per-user shopping cart | `id` (PK), `user_id` (FK), `dish_id` (FK), `restaurant_id` (FK), `quantity`, `unit_price`, unique `(user_id, dish_id)` |
| `order_previews` | Single-use confirmation tokens | `id` (PK, `cnf_...`), `user_id` (FK), `restaurant_id`, `items_snapshot_json`, `subtotal`, `delivery_fee`, `taxes`, `total`, `eta_minutes`, `requires_high_value_confirm`, `status` (`pending`/`used`/`expired`), `expires_at` |
| `orders` | Placed orders & status timeline | `id` (PK, `ORD-...`), `user_id` (FK), `restaurant_id` (FK), `items_json`, `subtotal`, `delivery_fee`, `taxes`, `total`, `eta_minutes`, `status`, `status_history_json`, `payment_method`, `confirmation_token`, `placed_at`, `updated_at` |
| `chat_sessions` | Multi-turn Genie conversations | `id` (PK, `chat_...`), `user_id` (FK), `title`, `created_at`, `updated_at` |
| `chat_messages` | Messages & MCP tool logs | `id` (PK), `session_id` (FK), `user_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `audit_logs` | Security & commerce audit trail | `id` (PK), `user_id`, `event_type`, `details_json`, `created_at` |

---

## 3. Key Trade-Offs

| Decision | Trade-Off Chosen | Why / Limitation |
|---|---|---|
| **Database: SQLite (WAL mode)** | Single-file zero-install local DB instead of PostgreSQL | Enables one-click `RUN.bat` execution with zero external DB daemon. Not designed for heavy multi-writer horizontal scaling. |
| **MCP Transport: Stateless Streamable HTTP (`json_response=True`)** | Fresh stateless request handling per tool call over `http://127.0.0.1:8001/mcp` | Simple, resilient, compatible with external clients and `BearerAuthMiddleware` without sticky session failures. No server-initiated SSE push notifications. |
| **Shared Commerce Service (`commerce.py`)** | FastAPI REST routes and MCP tools both call the same Python service directly | Zero network hop overhead and guaranteed identical guardrails across UI and AI paths. Slightly tighter coupling than separate microservices. |
| **Gemini Model: `gemini-3.5-flash-lite`** | Defaulted templates and `backend/.env` to `gemini-3.5-flash-lite` instead of `gemini-3.8-flash` | Live latency probing against the configured key showed `gemini-3.8-flash`, `gemini-3.5-flash`, and `gemini-flash-latest` timing out (>20s) or returning HTTP `503`, while `gemini-3.5-flash-lite` replied in `1.58s` and passed all 4 live tool-calling turns. Less reasoning depth than heavier models on ultra-complex prompts. |
| **Direct REST vs `google-genai` SDK** | Called Gemini REST API via `httpx` with `x-goog-api-key` header | Minimal dependency footprint, explicit control over schema conversion (`anyOf` nullables), `thoughtSignature` preservation, and secret-free error classification. |
| **Empty Allergen Lists Treated as `UNVERIFIED`** | Never block empty-allergen dishes outright, never claim allergen-free | Source dataset leaves `allergens` empty on 875/3,000 dishes. Blocking all 875 would hide valid dishes, while claiming "safe" would be dangerous; warning explicitly balances usability and honesty. |
| **Prompt Injection Handling** | Keep raw text in SQLite, serve sanitized text + `<untrusted_restaurant_data>` tags to LLM | Preserves original dataset fidelity while preventing untrusted text from overriding system instructions. Regex-based detection may miss novel paraphrased injections, so critical invariants (confirmation token, diet/allergen checks) remain enforced in backend code. |
| **JWT Storage in `localStorage`** | Simple client-side Bearer storage for SPA → REST API | Fast to implement across `localhost:3000` → `localhost:8000` CORS without SameSite cookie complexity. For public production deployment, `HttpOnly` cookies + CSRF protection are preferred. |
| **Windows Venv Fallback** | `run_project.ps1` falls back to `%LOCALAPPDATA%\twiggy-genie-venv` if local `.venv` fails DLL checks | Works around Windows `Low Mandatory Level` ACL restrictions inside the Desktop workspace folder. Slightly outside the repo folder, though auto-managed on launch. |
