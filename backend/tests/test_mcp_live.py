"""Live test of all 8 MCP tools over Streamable HTTP (http://127.0.0.1:8001/mcp)."""
from __future__ import annotations

import asyncio
import json
import sys
import uuid
from pathlib import Path

import httpx
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import BACKEND_PORT, MCP_URL  # noqa: E402

API_BASE = f"http://127.0.0.1:{BACKEND_PORT}"

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def _run() -> dict:
    results = {}

    # 1. Verify unauthenticated MCP call is rejected (401)
    async with httpx.AsyncClient(timeout=10.0) as hc:
        unauth = await hc.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        results["unauthenticated_rejected_401"] = unauth.status_code == 401
        if unauth.status_code != 401:
            raise AssertionError(f"Expected 401 for unauthenticated MCP request, got {unauth.status_code}")

        # Create two test users for isolation check
        def signup_payload(tag: str):
            return {
                "name": f"MCP User {tag}",
                "email": f"mcp_{tag}_{uuid.uuid4().hex[:8]}@example.com",
                "password": "Password123!",
                "diet_preference": "veg",
                "allergies": ["peanut"],
                "default_city": "Bengaluru",
            }

        ua = (await hc.post(f"{API_BASE}/api/auth/signup", json=signup_payload("a"))).json()
        ub = (await hc.post(f"{API_BASE}/api/auth/signup", json=signup_payload("b"))).json()
        tok_a, tok_b = ua["access_token"], ub["access_token"]

    # 2. Exercise all 8 tools as User A over Streamable HTTP
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {tok_a}"},
        timeout=20.0,
    ) as mcp_http:
        async with streamable_http_client(MCP_URL, http_client=mcp_http) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                listed = await session.list_tools()
                tool_names = {t.name for t in listed.tools}
                results["tools_registered"] = sorted(tool_names)
                missing = EXPECTED_TOOLS - tool_names
                if missing:
                    raise AssertionError(f"Missing MCP tools: {missing}")

                async def call_json(name: str, args: dict):
                    res = await session.call_tool(name, args)
                    raw = "\n".join(getattr(b, "text", str(b)) for b in res.content)
                    return json.loads(raw)

                sr = await call_json("search_restaurants", {"city": "Bengaluru", "only_open": True, "limit": 5})
                assert sr["count"] > 0
                results["search_restaurants"] = f"OK ({sr['count']} restaurants)"

                menu = await call_json("get_menu", {"restaurant_id": "R001"})
                assert menu["restaurant"]["id"] == "R001"
                results["get_menu"] = f"OK ({menu['dish_count']} dishes on R001)"

                added = await call_json("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                assert added["item_count"] == 1
                results["add_to_cart"] = "OK (D0001 added)"

                cart = await call_json("view_cart", {})
                assert cart["item_count"] == 1
                results["view_cart"] = f"OK (total INR {cart['total']})"

                prev = await call_json("preview_order", {})
                assert prev["confirmation_token"].startswith("cnf_")
                results["preview_order"] = f"OK (token issued)"

                placed = await call_json("place_order", {"confirmation_token": prev["confirmation_token"]})
                order_id = placed["order_id"]
                assert placed["status"] == "PLACED"
                results["place_order"] = f"OK ({order_id})"

                tracked = await call_json("track_order", {"order_id": order_id})
                assert tracked["order_id"] == order_id
                results["track_order"] = f"OK ({tracked['status']})"

                # Verify cross-user isolation as User B
                async with httpx2.AsyncClient(
                    headers={"Authorization": f"Bearer {tok_b}"},
                    timeout=20.0,
                ) as mcp_http_b:
                    async with streamable_http_client(MCP_URL, http_client=mcp_http_b) as streams_b:
                        async with ClientSession(streams_b[0], streams_b[1]) as session_b:
                            await session_b.initialize()
                            b_res = await session_b.call_tool("track_order", {"order_id": order_id})
                            b_data = json.loads("\n".join(getattr(b, "text", str(b)) for b in b_res.content))
                            assert b_data.get("error") == "order_not_found"
                            results["cross_user_isolation"] = "OK (User B blocked)"

                cancelled = await call_json("cancel_order", {"order_id": order_id, "reason": "MCP live test"})
                assert cancelled["status"] == "CANCELLED"
                results["cancel_order"] = "OK (CANCELLED)"

    return results


if __name__ == "__main__":
    summary = asyncio.run(_run())
    print(json.dumps(summary, indent=2))
