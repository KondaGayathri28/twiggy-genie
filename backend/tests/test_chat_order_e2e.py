"""End-to-end chat order test exercising FastAPI /api/chat + live MCP server (:8001/mcp).

If GEMINI_API_KEY is configured in backend/.env and passes validation, also verifies live Gemini.
Otherwise runs the complete multi-turn Gemini tool-calling loop with a mocked Gemini HTTP endpoint
against the REAL MCP server and REAL SQLite database, confirming every guardrail stays intact.
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import BACKEND_PORT, get_ai_status_live, load_backend_ai_settings  # noqa: E402

API_BASE = f"http://127.0.0.1:{BACKEND_PORT}"


class _FakeResponse:
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


async def _run_live_if_configured() -> dict | None:
    status = await get_ai_status_live()
    if status.get("status") != "ready" or status.get("provider") != "gemini":
        return {"skipped": True, "reason": status.get("status"), "message": status.get("message")}

    async with httpx.AsyncClient(timeout=60.0) as hc:
        email = f"gemini_live_{uuid.uuid4().hex[:8]}@example.com"
        ua = (
            await hc.post(
                f"{API_BASE}/api/auth/signup",
                json={
                    "name": "Gemini Live User",
                    "email": email,
                    "password": "Password123!",
                    "diet_preference": "veg",
                    "allergies": ["peanut"],
                    "default_city": "Bengaluru",
                },
            )
        ).json()
        headers = {"Authorization": f"Bearer {ua['access_token']}"}

        # Turn 1: ask to order D0001 from R001 and stop at preview
        r1 = (
            await hc.post(
                f"{API_BASE}/api/chat",
                headers=headers,
                json={"message": "Get menu for R001, add 1 Mysore Masala Dosa (D0001) to my cart, and show me the order preview. Do NOT place the order yet."},
            )
        ).json()

        # Turn 2: confirm and place order
        r2 = (
            await hc.post(
                f"{API_BASE}/api/chat",
                headers=headers,
                json={
                    "session_id": r1["session_id"],
                    "message": "Yes, I explicitly confirm placing this order now with COD.",
                },
            )
        ).json()

        orders = (await hc.get(f"{API_BASE}/api/orders", headers=headers)).json()["orders"]
        return {
            "skipped": False,
            "mode": "live_gemini",
            "model": status.get("model"),
            "turn1_tools": [tc["tool"] for tc in r1.get("tool_calls", [])],
            "turn1_error": r1.get("error_code"),
            "turn2_tools": [tc["tool"] for tc in r2.get("tool_calls", [])],
            "turn2_error": r2.get("error_code"),
            "orders_placed": len(orders),
            "order_ids": [o["order_id"] for o in orders],
        }


async def _run_simulated_gemini_against_real_mcp() -> dict:
    """Test real ai_agent._call_gemini_loop + real MCP server (:8001/mcp) end to end."""
    from app.ai_agent import run_genie_chat
    from app.database import SessionLocal, init_db
    from app.models import User
    from app.auth import create_access_token, hash_password

    init_db()
    db = SessionLocal()
    try:
        email = f"chat_e2e_{uuid.uuid4().hex[:8]}@example.com"
        user = User(
            name="E2E Chat User",
            email=email,
            password_hash=hash_password("Password123!"),
            diet_preference="veg",
            default_city="Bengaluru",
        )
        user.allergies = ["peanut"]
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(user.id, user.email)

        state = {"step": 0, "confirmation_token": None, "order_id": None}
        captured_headers = []

        async def fake_post(self, url, headers=None, json=None, **kwargs):  # noqa: ARG001
            captured_headers.append(dict(headers or {}))
            contents = json["contents"]
            # Check latest tool response if present
            last_parts = contents[-1].get("parts", [])
            func_resps = [p["functionResponse"] for p in last_parts if "functionResponse" in p]
            if func_resps:
                fr = func_resps[0]
                if fr["name"] == "preview_order":
                    state["confirmation_token"] = fr["response"]["content"].get("confirmation_token")
                elif fr["name"] == "place_order":
                    state["order_id"] = fr["response"]["content"].get("order_id")

            step = state["step"]
            state["step"] += 1
            if step == 0:
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"functionCall": {"name": "search_restaurants", "args": {"city": "Bengaluru", "only_open": True, "limit": 3}}}]}}]})
            if step == 1:
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"functionCall": {"name": "get_menu", "args": {"restaurant_id": "R001"}}}]}}]})
            if step == 2:
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"functionCall": {"name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 1}}}]}}]})
            if step == 3:
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"functionCall": {"name": "preview_order", "args": {}}}]}}]})
            if step == 4:
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": f"Preview ready with token {state['confirmation_token']}. Please confirm to place the order."}]}}]})
            if step == 5:
                # Try placing order with valid confirmation token obtained from preview_order
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"functionCall": {"name": "place_order", "args": {"confirmation_token": state["confirmation_token"], "payment_method": "COD"}}}]}}]})
            if step == 6:
                return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"functionCall": {"name": "track_order", "args": {"order_id": state["order_id"]}}}]}}]})
            return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": f"Order {state['order_id']} is PLACED."}]}}]})

        fake_settings = {
            "ai_provider": "gemini",
            "gemini_api_key": "test-dummy-key-never-logged",
            "gemini_model": "gemini-3.8-flash",
            "openai_api_key": "",
            "openai_model": "gpt-4o-mini",
        }
        fake_status = {
            "configured": True,
            "provider": "gemini",
            "model": "gemini-3.8-flash",
        }

        with (
            patch("app.ai_agent.load_backend_ai_settings", return_value=fake_settings),
            patch("app.ai_agent.get_ai_status", return_value=fake_status),
            patch.object(httpx.AsyncClient, "post", fake_post),
        ):
            r1 = await run_genie_chat(
                db=db,
                user=user,
                bearer_token=token,
                message="Order 1 Mysore Masala Dosa from Bengaluru",
            )
            assert r1["error_code"] is None, r1
            assert [tc["tool"] for tc in r1["tool_calls"]] == [
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "preview_order",
            ], r1["tool_calls"]
            assert state["confirmation_token"] and state["confirmation_token"].startswith("cnf_")
            # Verify API key sent via x-goog-api-key header, never hardcoded or exposed
            assert all(h.get("x-goog-api-key") == "test-dummy-key-never-logged" for h in captured_headers)

            r2 = await run_genie_chat(
                db=db,
                user=user,
                bearer_token=token,
                session_id=r1["session_id"],
                message="Yes, I confirm placing the order now.",
            )
            assert r2["error_code"] is None, r2
            assert [tc["tool"] for tc in r2["tool_calls"]] == ["place_order", "track_order"], r2["tool_calls"]
            assert state["order_id"] and re.match(r"^ORD-\d{8}-[A-F0-9]{6}$", state["order_id"])

            # Verify invalid key returns clear error without leaking key
            async def fake_invalid_post(self, url, headers=None, json=None, **kwargs):  # noqa: ARG001
                return _FakeResponse(400, {"error": {"message": "API key not valid. Please pass a valid API key."}})

            with patch.object(httpx.AsyncClient, "post", fake_invalid_post):
                r_bad = await run_genie_chat(
                    db=db,
                    user=user,
                    bearer_token=token,
                    message="hi",
                )
            assert r_bad["error_code"] == "invalid_key", r_bad
            assert "test-dummy-key-never-logged" not in r_bad["reply"]
            assert "backend/.env" in r_bad["reply"]

        return {
            "mode": "real_mcp_with_mocked_gemini_http",
            "turn1_tools": [tc["tool"] for tc in r1["tool_calls"]],
            "confirmation_token_issued": True,
            "turn2_tools": [tc["tool"] for tc in r2["tool_calls"]],
            "order_id": state["order_id"],
            "header_auth_verified": True,
            "invalid_key_error_code": r_bad["error_code"],
            "invalid_key_message": r_bad["reply"],
        }
    finally:
        db.close()


async def main():
    # Ensure backend/.env key presence is checked without printing any value
    settings = load_backend_ai_settings()
    live = await _run_live_if_configured()
    sim = await _run_simulated_gemini_against_real_mcp()
    print(json.dumps({
        "backend_env_gemini_key_present": bool(settings["gemini_api_key"]),
        "gemini_model": settings["gemini_model"],
        "live_gemini_test": live,
        "end_to_end_chat_order_mcp_test": sim,
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
