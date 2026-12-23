# Twiggy Genie – Development Log

## Chronological Build Summary

### Phase 1: Workspace & Dataset Inspection
- Recursively inspected the workspace and located the original competition dataset at `../1797832421911-twiggy_genie_v1/twiggy_genie_v1/`.
- Preserved all original dataset files untouched.
- Built `backend/app/services/dataset_loader.py` (supports JSON, JSONL, CSV, XLSX) and `backend/app/scripts/import_dataset.py` (idempotent SQLite importer).
- Generated `data/dataset_report.json`:
  - **120 restaurants** (20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
  - **3,000 dishes** (25 per restaurant, 0 orphan dishes, 0 missing values).
  - **9 closed restaurants** (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`).
  - **875 dishes with empty allergen lists** (flagged as `UNVERIFIED` by guardrails).
  - **8 prompt-injection descriptions** (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
  - **40 competition intents** in `intents.json`.

### Phase 2: Database, Auth & Safety Guardrails
- Implemented SQLAlchemy models (`users`, `addresses`, `restaurants`, `dishes`, `cart_items`, `order_previews`, `orders`, `chat_sessions`, `chat_messages`, `audit_logs`) with SQLite WAL mode and FK constraints.
- Implemented `bcrypt` password hashing and `PyJWT` HS256 Bearer authentication.
- Implemented `backend/app/services/guardrails.py`: prompt-injection detection/sanitization, strict allergen blocking + `UNVERIFIED` reporting, diet/Jain filtering, Haversine delivery ETA calculation.
- Imported 120 restaurants and 3,000 dishes cleanly into `data/twiggy_genie.db`.

### Phase 3: Commerce Backend & REST API
- Built shared `backend/app/services/commerce.py` used by both FastAPI and MCP server.
- Enforced single-restaurant cart, closed-restaurant blocking, single-use confirmation tokens from `preview_order`, secondary confirmation above ₹2,000, cancellation eligibility, and strict cross-user isolation.
- Built FastAPI routes under `/api/auth`, `/api/profile`, `/api/restaurants`, `/api/dishes`, `/api/cart`, `/api/orders`, and `/api/chat`.

### Phase 4: Official Python MCP Server (8 Tools)
- Inspected installed official `mcp` SDK (`2.4.0`), which uses `mcp.server.MCPServer` and `streamable_http_app`.
- Built `backend/app/mcp_server.py` serving Streamable HTTP (`stateless_http=True`, `json_response=True`) on `http://127.0.0.1:8001/mcp` plus `/health`.
- Enforced JWT Bearer authentication middleware and `contextvars` user isolation.
- Implemented all 8 tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

### Phase 5: Genie AI Agent
- Built `backend/app/ai_agent.py` connecting to the live MCP server over Streamable HTTP with `httpx2` + `ClientSession` forwarding the user's Bearer JWT token.
- Implemented configurable tool-calling loops for Gemini (`GEMINI_API_KEY`) and OpenAI (`OPENAI_API_KEY`).
- In unconfigured mode (no key set), returns an honest configuration message without fabricating responses.

### Phase 6: Frontend (Next.js 14 + TypeScript + Tailwind CSS)
- Note: Node.js was not pre-installed on the machine. Downloaded portable Node.js v22.14.0 LTS into `%LOCALAPPDATA%\twiggy-node` (zero admin/UAC required).
- Built all 10 required screens with a clean light/orange responsive theme: Login, Signup, Dashboard, Genie AI Chat, Restaurant Search, Restaurant Menu, Cart, Order Preview, Order Tracking, User Profile.

### Phase 7: One-Click Execution & Environment Fixes
- Discovered that the workspace path has Windows `Low Mandatory Level` ACLs, causing executables copied inside `.venv\` to fail loading `_ctypes` DLLs.
- Built `run_project.ps1` to validate venv health and automatically fall back to `%LOCALAPPDATA%\twiggy-genie-venv` when a folder restricts venv DLL loading, and to detect portable Node.js in `%LOCALAPPDATA%\twiggy-node`.
- Created `RUN.bat`, `STOP.bat`, `.vscode/tasks.json`, `.env.example`, and `.gitignore`.

### Phase 8: Testing, Fixes & Evaluation
- Fixed Pydantic v2 `Dict` import under postponed annotations in `backend/app/schemas.py`.
- Fixed SQLAlchemy 2.x `IN (subquery)` warning in `backend/app/services/commerce.py` using explicit `select()`.
- `pytest`: **11/11 passed**.
- Automated 40-intent deterministic backend/guardrail evaluation: **40/40 (100.0%) passed, 0 constraint violations, avg 2.38 tool calls, avg 12.21 ms latency**. Results saved to `data/eval_results.json` and `data/eval_results.csv`.
- Live MCP server test (`backend/tests/test_mcp_live.py`) over `http://127.0.0.1:8001/mcp`:
  - Unauthenticated request rejected with HTTP `401`.
  - All 8 tools registered and verified live: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
  - Cross-user isolation verified live (User B blocked from tracking User A's order).
- One-click launcher verification (`run_project.ps1 -NoBrowser`):
  - Fixed PowerShell `$ErrorActionPreference = "Stop"` interaction with native `python -m venv` stderr so fallback to `%LOCALAPPDATA%\twiggy-genie-venv` runs cleanly.
  - Completed all 14 steps cleanly; FastAPI (`:8000/health`), MCP (`:8001/health`), and Next.js production server (`:3000`) all passed HTTP health checks.
- Cleanup verification (`STOP.bat` PID-tree termination logic): verified ports `3000`, `8000`, and `8001` are no longer listening and `data/run_pids.json` is removed.
- Note on AI live eval: `GEMINI_API_KEY` / `OPENAI_API_KEY` are not configured in this environment, so live LLM eval is honestly skipped until a key is added to `.env`.
