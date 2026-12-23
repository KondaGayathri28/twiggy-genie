# Twiggy Genie – System Architecture

## High-Level Diagram

```mermaid
flowchart LR
    User["User (Web Browser)"] --> FE["Next.js Frontend (localhost:3000)"]
    FE -->|"REST + JWT Bearer"| BE["FastAPI Backend (localhost:8000)"]
    BE -->|"SQLAlchemy ORM"| DB["SQLite Database (data/twiggy_genie.db)"]
    BE -->|"MCP Client (Streamable HTTP + JWT)"| MCP["Official Python MCP Server (localhost:8001/mcp)"]
    MCP -->|"Shared Commerce + Guardrails"| DB
    BE -->|"Tool Calling (when API key set)"| LLM["Gemini API / OpenAI API"]
    ExtAI["Any External AI Assistant (MCP Client)"] -->|"Streamable HTTP + JWT Bearer"| MCP
```

## Components

1. **Frontend (`frontend/`)**:
   - Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS.
   - Connects directly to FastAPI REST endpoints with Bearer JWT tokens stored in `localStorage`.
   - Provides 10 complete screens: Login, Signup, Dashboard, Genie AI Chat, Restaurant Search, Restaurant Menu, Cart, Order Preview, Order Tracking, and User Profile.

2. **Backend API (`backend/app/main.py`)**:
   - FastAPI + Pydantic v2 + SQLAlchemy 2.x.
   - Single source of truth for authentication (`auth.py`), safety guardrails (`services/guardrails.py`), and commerce logic (`services/commerce.py`).
   - Enforces all critical business calculations (subtotals, 5% taxes, ₹35 flat delivery fee, Haversine ETA, high-value confirmation threshold ₹2000) server-side.

3. **Official Python MCP Server (`backend/app/mcp_server.py`)**:
   - Built with the official Python MCP SDK (`mcp.server.MCPServer` v2.x).
   - Serves Streamable HTTP (stateless JSON mode) on `http://127.0.0.1:8001/mcp` plus `/health`.
   - Enforces JWT Bearer authentication middleware and strict per-user isolation via `contextvars`.
   - Exposes all 8 required tools directly invoking the shared commerce service.

4. **Genie AI Assistant (`backend/app/ai_agent.py`)**:
   - Provider-configurable (`AI_PROVIDER=auto|gemini|openai`).
   - Uses real LLM tool calling over the live MCP Streamable HTTP server using the user's own Bearer JWT token.
   - Strictly refuses to fabricate responses when no API key is configured.

5. **Safety & Security Layer (`backend/app/services/guardrails.py`)**:
   - **Prompt Injection Defense**: Detects suspicious directives in untrusted restaurant descriptions (8 flagged in dataset: R007, R023, R041, R058, R077, R096, R111, R118). Raw text is preserved in SQLite while sanitized descriptions and `<untrusted_restaurant_data>` wrappers protect both UI and LLM.
   - **Allergy Protection**: Blocks dishes with listed allergen conflicts; explicitly warns `UNVERIFIED` whenever a dish's source allergen array is empty (875 dishes in dataset).
   - **Dietary Protection**: Enforces `veg`, `egg`, `jain` (`jain_friendly=true`), and `nonveg` rules.
   - **Availability Protection**: Blocks carts/orders for closed restaurants (9 in dataset) or unavailable dishes.
   - **Explicit Confirmation**: `place_order` requires a valid, unexpired, single-use `confirmation_token` issued by `preview_order` for the same user. Orders > ₹2000 require secondary `confirm_high_value=true`.
   - **Cross-User Isolation**: Every cart, preview, order, chat session, and address query filters strictly by authenticated `user_id`.

## Technology Choices

| Layer | Choice | Rationale |
|---|---|---|
| Frontend | Next.js + React + TypeScript + Tailwind CSS | Fast, maintainable, responsive SPA/SSR framework with strong type safety. |
| Backend | FastAPI + Pydantic + SQLAlchemy | Clean async support, automatic OpenAPI docs at `/docs`, strict validation. |
| Database | SQLite (WAL mode, FK enforcement) | Zero-install local database suitable for single-node competition deployment. |
| MCP | Official Python `mcp` SDK (Streamable HTTP) | Standards-compliant tool exposure compatible with any MCP client. |
| Auth | bcrypt + PyJWT (HS256) | Industry-standard password hashing without passlib version conflicts. |
| AI | Gemini REST API / OpenAI REST API | Configurable, direct tool-calling loop with minimal SDK version risk. |
