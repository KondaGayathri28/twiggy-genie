# Twiggy Genie – Order Food from Any AI Assistant over MCP

**Twiggy Genie** is an AI-powered food-ordering platform built on the **Model Context Protocol (MCP)**. Users and external AI assistants can search real restaurants, inspect menus with dietary and allergen verification, manage carts, generate explicit order previews, place confirmed orders, track deliveries, and cancel eligible orders — all protected by backend-enforced safety guardrails.

**Live link:** TODO

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the system diagram, full SQLite ER/data model, and engineering trade-offs.

---

## 1. Setup & One-Click Execution

### Prerequisites
- **Python 3.10+** (verified on `3.11.9`)
- **Node.js 20+ & npm** (launcher auto-detects portable Node.js in `%LOCALAPPDATA%\twiggy-node` if not on global `PATH`)
- Optional for live AI chat: a **Google Gemini API key**

### Configure `backend/.env` (Secrets Never Go in Frontend)
1. Copy [`backend/.env.example`](backend/.env.example) to `backend/.env`.
2. Add your key on the `GEMINI_API_KEY=` line (keep `backend/.env` untracked — it is already listed in `.gitignore`):
   ```env
   AI_PROVIDER=gemini
   GEMINI_API_KEY=your_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
3. Never place API keys in frontend files, root code, commits, or docs. The backend reads AI credentials strictly from `backend/.env` via `dotenv_values()`.

### Start & Stop
- **One-click start (Windows)**: Double-click **`RUN.bat`**. It checks prerequisites, prepares the venv (auto-fallback to `%LOCALAPPDATA%\twiggy-genie-venv` if the workspace folder restricts venv DLLs), installs missing dependencies, initializes SQLite, imports the competition dataset (idempotent), starts all 3 services, waits for health checks, and opens `http://localhost:3000`.
- **One-click stop (Windows)**: Double-click **`STOP.bat`**. Terminates only the PIDs recorded in `data/run_pids.json`; unrelated Python/Node apps are left untouched.
- **VS Code Task**: **Terminal → Run Task → Run Twiggy Genie** (or **Stop Twiggy Genie**).

### Local Endpoints
| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Swagger API Docs | http://localhost:8000/docs |
| Backend Health | http://localhost:8000/health |
| MCP Server (Streamable HTTP) | http://localhost:8001/mcp |
| MCP Health | http://localhost:8001/health |

---

## 2. Test Logins & Test Bearer Token

Two demo accounts are pre-seeded in `data/twiggy_genie.db`:

| Email | Password | Diet | Allergies | City | Budget |
|---|---|---|---|---|---|
| `abcd@gmail.com` | `123456` | `veg` | `peanut` | Hyderabad | ₹500 |
| `efgh@gmail.com` | `123456` | `jain` | `gluten` | Hyderabad  | ₹400 |

*(You can also register new accounts at `http://localhost:3000/signup` or `POST /api/auth/signup`.)*

### Obtain a Test Bearer JWT Token (for API / MCP Testing)
No static secret token is hardcoded in this README. Generate a fresh 24-hour Bearer token against the running backend:

**PowerShell:**
```powershell
$resp = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/auth/login" `
  -ContentType "application/json" `
  -Body '{"email":"abcd@gmail.com","password":"123456"}'
$TOKEN = $resp.access_token
```

**curl:**
```bash
curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"abcd@gmail.com","password":"123456"}'
```

Pass the returned `access_token` as `Authorization: Bearer <token>` on authenticated REST endpoints and **all** requests to `http://127.0.0.1:8001/mcp`.

---

## 3. Required REST Endpoints & MCP Tools

### FastAPI Endpoints (`29` routes total)
- **Health**: `GET /`, `GET /health`
- **Auth & Profile**: `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`, `PUT /api/profile`, `GET /api/profile/addresses`, `POST /api/profile/addresses`, `DELETE /api/profile/addresses/{address_id}`
- **Discovery & Menus**: `GET /api/metadata`, `GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}`, `GET /api/restaurants/{restaurant_id}/menu`, `GET /api/restaurants/{restaurant_id}/menu/public`, `GET /api/dishes/{dish_id}`
- **Cart**: `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart`
- **Orders**: `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel`
- **Genie AI Chat**: `GET /api/chat/status`, `GET /api/chat/sessions`, `GET /api/chat/sessions/{session_id}`, `POST /api/chat`

### Official Python MCP Server Tools (`8` required tools, Streamable HTTP)
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

---

## 4. Feature Status

| Feature | Status | Verification Evidence |
|---|---|---|
| Competition dataset import (120 restaurants, 3,000 dishes, 40 intents) | **Working** | Exact IDs `R001`–`R120`, `D0001`–`D3000` imported; 0 orphan rows; repeatable/idempotent (`data/dataset_report.json`). |
| Auth (signup, login, bcrypt, JWT, profile, addresses) | **Working** | Verified by `pytest` (`test_auth_signup_login_and_invalid`). |
| Restaurant search, filtering, menus, cart, quantity updates | **Working** | Verified by `pytest`, live REST, and live MCP tools. |
| Safety guardrails (allergens, `UNVERIFIED`, veg/Jain, closed restaurants, prompt injection) | **Working** | 9 closed restaurants blocked, 875 empty-allergen dishes flagged `UNVERIFIED`, 8 injected descriptions quarantined (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`). |
| Explicit order preview & confirmation (>₹2,000 secondary confirm) | **Working** | Single-use `confirmation_token` enforced; fake/reused/cross-user tokens rejected; high-value orders blocked without `confirm_high_value=true`. |
| Order tracking, cancellation & cross-user isolation | **Working** | Verified across both REST (`pytest`) and live MCP (`test_mcp_live.py`). |
| Official MCP server (`mcp` SDK `2.4.0`, 8 tools, Bearer auth) | **Working** | Unauthenticated request returns HTTP `401`; all 8 tools tested live over `http://127.0.0.1:8001/mcp`. |
| Genie AI live Gemini tool calling | **Working** | Tested live with `gemini-3.5-flash-lite` across a 4-turn conversation resulting in real placed order `ORD-20261222-7800B5`. |
| AI status & invalid-key error UX | **Working** | `/api/chat/status` validates key live (`ready`, `key_needed`, `invalid_key`, `model_not_found`, `quota_exceeded`, `unreachable`); `ExceptionGroup` unwrapped cleanly so no stack traces or secrets leak. |
| Frontend (Next.js 14, 10 screens) | **Working** | `next build` succeeded cleanly (12 routes built); HTTP `200` on `http://localhost:3000`. |
| One-click launcher (`RUN.bat` / `run_project.ps1` / `STOP.bat`) | **Working** | All 14 startup steps passed with HTTP `200` health checks on `:8000`, `:8001`, and `:3000`; PID cleanup leaves ports free. |
| Full 40-intent **live LLM** evaluation | **Not yet run** | Only the 40-intent **deterministic backend/guardrail eval** and a **4-turn live Gemini order E2E test** have been executed (see below). |

---

## 5. Evaluation & Test Results

### A. Backend Unit & Guardrail Test Suite (`pytest`)
Command: `python -m pytest backend\tests\test_twiggy_genie.py -v`
- **Result**: **14/14 passed** in `9.12s` (auth, search/filters, `R001`/`D0001` IDs, prompt-injection sanitization, closed-restaurant blocking, allergen/diet blocking, `UNVERIFIED` warnings, full order lifecycle + high-value confirmation, cross-user isolation, unconfigured chat, `backend/.env`-only key loading, Gemini error classification, MCP v2 schema conversion for Gemini).

### B. Automated 40-Intent Competition Evaluation (Deterministic Backend/Guardrails)
Command: `python backend\evaluation\run_evaluation.py`
Saved artifacts: [`data/eval_results.json`](data/eval_results.json), [`data/eval_results.csv`](data/eval_results.csv)

| Metric | Measured Value |
|---|---|
| Evaluation type | `deterministic_backend_and_guardrail_eval` *(no LLM cost)* |
| Competition intents evaluated | **40** (all intents from `intents.json`) |
| Tasks passed | **40 / 40 (100.0%)** |
| Total constraint violations | **0** |
| Avg tool calls per intent | **2.38** |
| Avg latency per intent | **12.21 ms** |

### C. Live MCP Server Test (All 8 Tools)
Command: `python backend\tests\test_mcp_live.py`
- **Unauthenticated `/mcp` request**: rejected with HTTP `401` (`true`)
- **All 8 tools verified live**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`
- **Cross-user isolation**: User B blocked (`order_not_found`) from tracking User A's order

### D. Live Gemini End-to-End Chat Order (`gemini-3.5-flash-lite`)
Executed against live FastAPI (`:8000`), live MCP (`:8001/mcp`), live SQLite, and live Google Gemini API (key stored only in `backend/.env`):

| Turn | User Prompt | Real MCP Tools Called | Measured Latency | Observed Output |
|---|---|---|---|---|
| 1 | *"Find open South Indian restaurants in Bengaluru."* | `search_restaurants` | `3,176.69 ms` | Returned `Chaat Hub 1` (`R001`), `Sweet Corner 85` (`R085`) |
| 2 | *"Show me the menu for R001 and recommend a veg dish."* | `get_menu` | `3,592.01 ms` | Listed veg dishes with `UNVERIFIED` allergen notes |
| 3 | *"Add 1 Mysore Masala Dosa (D0001) to my cart, show my cart, and generate an order preview. Do NOT place the order yet."* | `add_to_cart`, `view_cart`, `preview_order` | `7,313.06 ms` | Warned peanut status `UNVERIFIED`, showed `₹395.15` total & `~38 min` ETA, paused before placing |
| 4 | *"Yes, I explicitly confirm placing this order now with COD."* | `preview_order`, `place_order` | `10,561.60 ms` | Placed real order **`ORD-20261222-7800B5`** (`PLACED`, `₹395.15`, verified in SQLite) |

*Note on API cost*: Google Gemini API response payload used here does not return billing currency cost; token/billing cost was not fabricated.

### E. Live Model Latency Probe (Why `gemini-3.5-flash-lite` Is Default)
| Model | Result | Latency |
|---|---|---|
| `gemini-3.5-flash-lite` | HTTP `200` (`OK`) | **1,580 ms** |
| `gemini-3.1-flash-lite` | HTTP `200` (`OK`) | 1,911 ms |
| `gemini-3.8-flash` | `ReadTimeout` (>20s) / intermittent HTTP `503` | — |
| `gemini-3.5-flash` | `ReadTimeout` (>20s) | — |
| `gemini-flash-latest` | `ReadTimeout` (>20s) | — |

### F. Mocked-Gemini Error Handling & Multi-Turn Verification
Command: `python backend\tests\test_chat_order_e2e.py`
- Verified `x-goog-api-key` header auth, `ExceptionGroup` unwrapping on invalid key (`error_code: "invalid_key"` with secret-free message), and `search_restaurants` → `get_menu` → `add_to_cart` → `preview_order` → `place_order` → `track_order`.

---

### Pending
- `POST /api/eval/token` for automated tests
- Live LLM evaluation of 25+ intents, with cost
- Public deployment

---

## 6. AI Usage Log

| Area | AI / Tooling Used | How It Was Used & Verified |
|---|---|---|
| Development assistance | AI coding assistant | Scaffolded backend, MCP server, Next.js UI, tests, scripts, and docs; fixed Pydantic v2, SQLAlchemy 2.x, MCP SDK v2 `input_schema`, `anyOf` schema conversion, Windows venv ACL fallback, and `ExceptionGroup` unwrapping. All outputs were executed and verified locally. |
| Runtime food-ordering agent | Google Gemini API (`gemini-3.5-flash-lite`, configured in `backend/.env`) | Real LLM tool calling over Streamable HTTP MCP (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`). Verified live across a 4-turn order flow. |
| Optional fallback provider | OpenAI API (`OPENAI_API_KEY` in `backend/.env`) | Implemented in `ai_agent.py`, not live-tested because no OpenAI key is configured. |

---

## 7. Conclusion

To run the project on Windows, add your Gemini key to `backend/.env`, double-click `RUN.bat` and open `http://localhost:3000`. Log in with a test account, ask Genie for a meal, check the cart preview and confirm the order. Double-click `STOP.bat` when you are done.
