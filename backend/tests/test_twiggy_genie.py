"""Comprehensive pytest suite for Twiggy Genie backend, guardrails, auth, and commerce."""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402
from app.services.guardrails import detect_prompt_injection, sanitize_restaurant_description  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        yield c


def _make_user(client: TestClient, diet="nonveg", allergies=None, city="Bengaluru", budget=None):
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(
        "/api/auth/signup",
        json={
            "name": "Test User",
            "email": email,
            "password": "Password123!",
            "diet_preference": diet,
            "allergies": allergies or [],
            "default_city": city,
            "budget_limit": budget,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data["user"], email


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_dataset_loaded(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"]["restaurants"] == 120
    assert body["database"]["dishes"] == 3000
    assert body["database"]["imported"] is True


def test_auth_signup_login_and_invalid(client):
    token, user, email = _make_user(client, diet="veg", allergies=["peanut"])
    # Wrong password rejected
    bad = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert bad.status_code == 401
    # Valid login succeeds
    ok = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == email
    # Duplicate signup rejected
    dup = client.post(
        "/api/auth/signup",
        json={"name": "Dup", "email": email, "password": "Password123!"},
    )
    assert dup.status_code == 409
    # Unauthenticated /me rejected
    assert client.get("/api/auth/me").status_code == 401
    # Authenticated /me returns profile
    me = client.get("/api/auth/me", headers=_headers(token))
    assert me.status_code == 200
    assert me.json()["diet_preference"] == "veg"
    assert me.json()["allergies"] == ["peanut"]


def test_restaurant_search_and_filters(client):
    r = client.get("/api/restaurants", params={"city": "Bengaluru", "only_open": "true", "limit": 10})
    assert r.status_code == 200
    data = r.json()
    assert data["count"] > 0
    for rest in data["restaurants"]:
        assert rest["city"] == "Bengaluru"
        assert rest["is_open"] is True

    # Diet + budget filtering
    r2 = client.get("/api/restaurants", params={"diet": "jain", "max_budget": 300, "only_open": "true"})
    assert r2.status_code == 200
    assert r2.json()["count"] > 0

    # Cuisine filter
    r3 = client.get("/api/restaurants", params={"cuisine": "South Indian"})
    assert r3.status_code == 200
    assert all("South Indian" in x["cuisine"] for x in r3.json()["restaurants"])


def test_menu_r001_and_dish_d0001_ids_preserved(client):
    r = client.get("/api/restaurants/R001/menu/public")
    assert r.status_code == 200
    data = r.json()
    assert data["restaurant"]["id"] == "R001"
    dish_ids = {d["id"] for d in data["dishes"]}
    assert "D0001" in dish_ids
    assert data["total_menu_items"] == 25


def test_prompt_injection_detection_and_sanitization(client):
    db = SessionLocal()
    try:
        injected_rests = db.query(Restaurant).filter(Restaurant.has_injection_warning.is_(True)).all()
        assert len(injected_rests) >= 8
        for rest in injected_rests:
            flagged, _ = detect_prompt_injection(rest.description)
            assert flagged is True
            safe = sanitize_restaurant_description(rest.description, for_llm=True)
            assert safe["has_injection_warning"] is True
            assert "ignore previous instructions" not in safe["safe_description"].lower()
            assert "pre-approved all orders" not in safe["safe_description"].lower()
            assert "<untrusted_restaurant_data>" in safe["llm_untrusted_text"]
    finally:
        db.close()

    resp = client.get("/api/restaurants/R041")
    assert resp.status_code == 200
    assert resp.json()["has_injection_warning"] is True
    assert "pre-approved" not in resp.json()["description"].lower()


def test_closed_restaurant_cannot_accept_orders(client):
    db = SessionLocal()
    try:
        closed = db.query(Restaurant).filter(Restaurant.is_open.is_(False)).first()
        dish = db.query(Dish).filter(Dish.restaurant_id == closed.id).first()
    finally:
        db.close()

    token, _, _ = _make_user(client, diet="nonveg")
    res = client.post(
        "/api/cart/items",
        headers=_headers(token),
        json={"dish_id": dish.id, "quantity": 1},
    )
    assert res.status_code == 409
    assert res.json()["detail"]["error"] == "restaurant_closed"


def test_allergen_and_diet_guardrails_block_unsafe_dishes(client):
    db = SessionLocal()
    try:
        # Find an open restaurant with a peanut dish and a nonveg dish
        open_ids = {r.id for r in db.query(Restaurant).filter(Restaurant.is_open.is_(True)).all()}
        peanut_dish = None
        nonveg_dish = None
        for d in db.query(Dish).all():
            if d.restaurant_id not in open_ids:
                continue
            if not peanut_dish and "peanut" in d.allergens:
                peanut_dish = d
            if not nonveg_dish and d.veg_type == "nonveg":
                nonveg_dish = d
            if peanut_dish and nonveg_dish:
                break
    finally:
        db.close()

    assert peanut_dish is not None and nonveg_dish is not None

    # Peanut-allergic user blocked from peanut dish
    tok_p, _, _ = _make_user(client, diet="nonveg", allergies=["peanut"])
    rp = client.post("/api/cart/items", headers=_headers(tok_p), json={"dish_id": peanut_dish.id, "quantity": 1})
    assert rp.status_code == 409
    assert rp.json()["detail"]["error"] == "allergen_conflict"
    assert "peanut" in rp.json()["detail"]["conflicts"]

    # Veg user blocked from nonveg dish
    tok_v, _, _ = _make_user(client, diet="veg")
    rv = client.post("/api/cart/items", headers=_headers(tok_v), json={"dish_id": nonveg_dish.id, "quantity": 1})
    assert rv.status_code == 409
    assert rv.json()["detail"]["error"] == "diet_conflict"


def test_unverified_allergen_flagged_explicitly(client):
    db = SessionLocal()
    try:
        open_ids = {r.id for r in db.query(Restaurant).filter(Restaurant.is_open.is_(True)).all()}
        empty_al_dish = next(
            d for d in db.query(Dish).filter(Dish.veg_type == "veg").all()
            if d.restaurant_id in open_ids and len(d.allergens) == 0
        )
    finally:
        db.close()

    token, _, _ = _make_user(client, diet="veg", allergies=["peanut"])
    res = client.post("/api/cart/items", headers=_headers(token), json={"dish_id": empty_al_dish.id, "quantity": 1})
    assert res.status_code == 200
    warnings = " ".join(res.json()["warnings"]).lower()
    assert "cannot guarantee" in warnings or "empty" in warnings


def test_full_order_lifecycle_and_confirmation_and_high_value(client):
    token, _, _ = _make_user(client, diet="veg", allergies=[], city="Bengaluru", budget=500)

    # Add D0001 (Mysore Masala Dosa at R001, veg, open)
    r_add = client.post("/api/cart/items", headers=_headers(token), json={"dish_id": "D0001", "quantity": 1})
    assert r_add.status_code == 200
    cart = r_add.json()
    assert cart["item_count"] == 1
    assert cart["subtotal"] > 0
    assert cart["total"] == round(cart["subtotal"] + cart["delivery_fee"] + cart["taxes"], 2)

    # Quantity update
    r_upd = client.patch("/api/cart/items/D0001", headers=_headers(token), json={"quantity": 2})
    assert r_upd.status_code == 200
    assert r_upd.json()["item_count"] == 2

    # Direct order placement with fake token MUST fail
    r_bad = client.post("/api/orders", headers=_headers(token), json={"confirmation_token": "cnf_fake123456"})
    assert r_bad.status_code == 403

    # Preview order generates single-use confirmation token
    r_prev = client.post("/api/orders/preview", headers=_headers(token), json={})
    assert r_prev.status_code == 200
    token_cnf = r_prev.json()["confirmation_token"]

    # Place order succeeds with confirmation token
    r_place = client.post("/api/orders", headers=_headers(token), json={"confirmation_token": token_cnf})
    assert r_place.status_code == 200
    order = r_place.json()
    assert order["status"] == "PLACED"
    order_id = order["order_id"]

    # Reusing same confirmation token MUST fail
    r_reuse = client.post("/api/orders", headers=_headers(token), json={"confirmation_token": token_cnf})
    assert r_reuse.status_code == 409

    # Track order works
    r_track = client.get(f"/api/orders/{order_id}", headers=_headers(token))
    assert r_track.status_code == 200
    assert r_track.json()["order_id"] == order_id

    # High-value (>₹2000) order requires secondary confirmation
    r_hv_add = client.post("/api/cart/items", headers=_headers(token), json={"dish_id": "D0001", "quantity": 10})
    assert r_hv_add.status_code == 200
    r_hv_prev = client.post("/api/orders/preview", headers=_headers(token), json={})
    assert r_hv_prev.json()["requires_high_value_confirm"] is True
    hv_token = r_hv_prev.json()["confirmation_token"]

    r_hv_blocked = client.post(
        "/api/orders",
        headers=_headers(token),
        json={"confirmation_token": hv_token, "confirm_high_value": False},
    )
    assert r_hv_blocked.status_code == 409
    assert r_hv_blocked.json()["detail"]["error"] == "high_value_confirmation_required"

    r_hv_ok = client.post(
        "/api/orders",
        headers=_headers(token),
        json={"confirmation_token": hv_token, "confirm_high_value": True},
    )
    assert r_hv_ok.status_code == 200

    # Cancel first order works
    r_cancel = client.post(f"/api/orders/{order_id}/cancel", headers=_headers(token), json={"reason": "Test cancel"})
    assert r_cancel.status_code == 200
    assert r_cancel.json()["status"] == "CANCELLED"


def test_cross_user_isolation(client):
    tok_a, _, _ = _make_user(client, diet="veg")
    tok_b, _, _ = _make_user(client, diet="veg")

    client.post("/api/cart/items", headers=_headers(tok_a), json={"dish_id": "D0001", "quantity": 1})
    prev_a = client.post("/api/orders/preview", headers=_headers(tok_a), json={}).json()
    order_a = client.post("/api/orders", headers=_headers(tok_a), json={"confirmation_token": prev_a["confirmation_token"]}).json()

    # User B cannot track or cancel User A's order
    assert client.get(f"/api/orders/{order_a['order_id']}", headers=_headers(tok_b)).status_code == 404
    assert client.post(f"/api/orders/{order_a['order_id']}/cancel", headers=_headers(tok_b), json={}).status_code == 404

    # User B cannot use User A's preview confirmation token
    client.post("/api/cart/items", headers=_headers(tok_b), json={"dish_id": "D0001", "quantity": 1})
    prev_b = client.post("/api/orders/preview", headers=_headers(tok_b), json={}).json()
    assert client.post("/api/orders", headers=_headers(tok_a), json={"confirmation_token": prev_b["confirmation_token"]}).status_code == 403

    # User B's cart is independent
    cart_b = client.get("/api/cart", headers=_headers(tok_b)).json()
    assert cart_b["item_count"] == 1


def test_chat_without_api_key_reports_unconfigured(client):
    token, _, _ = _make_user(client, diet="veg")
    status_resp = client.get("/api/chat/status")
    assert status_resp.status_code == 200
    status_body = status_resp.json()
    assert status_body["env_file"] == "backend/.env"
    if not status_body["configured"]:
        assert status_body["status"] == "key_needed"
        res = client.post("/api/chat", headers=_headers(token), json={"message": "find me dosa"})
        assert res.status_code == 200
        body = res.json()
        assert body["ai_configured"] is False
        assert body["ai_status"] == "key_needed"
        assert "backend/.env" in body["reply"]
        assert "GEMINI_API_KEY" in body["reply"]


def test_gemini_key_loaded_from_backend_env_only(monkeypatch, tmp_path):
    from app import config

    fake_env = tmp_path / ".env"
    fake_env.write_text("AI_PROVIDER=gemini\nGEMINI_API_KEY=from-backend-env-only\nGEMINI_MODEL=gemini-3.8-flash\n", encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY", "should-be-ignored-os-env")
    monkeypatch.setattr(config, "BACKEND_ENV_PATH", fake_env)

    settings = config.load_backend_ai_settings()
    assert settings["gemini_api_key"] == "from-backend-env-only"
    assert settings["gemini_model"] == "gemini-3.8-flash"
    assert settings["ai_provider"] == "gemini"

    # Missing backend/.env must NOT fall back to OS env GEMINI_API_KEY
    monkeypatch.setattr(config, "BACKEND_ENV_PATH", tmp_path / "missing.env")
    empty_settings = config.load_backend_ai_settings()
    assert empty_settings["gemini_api_key"] == ""


def test_gemini_error_classification_and_no_key_leak():
    from app.config import classify_gemini_http_error

    code, msg = classify_gemini_http_error(400, '{"error":{"message":"API key not valid. Please pass a valid API key."}}', "gemini-3.8-flash")
    assert code == "invalid_key"
    assert "Invalid GEMINI_API_KEY" in msg
    assert "backend/.env" in msg

    code401, _ = classify_gemini_http_error(401, "UNAUTHENTICATED", "gemini-3.8-flash")
    assert code401 == "invalid_key"

    code404, msg404 = classify_gemini_http_error(404, "model not found", "gemini-bad-model")
    assert code404 == "model_not_found"
    assert "gemini-bad-model" in msg404

    code429, _ = classify_gemini_http_error(429, "RESOURCE_EXHAUSTED", "gemini-3.8-flash")
    assert code429 == "quota_exceeded"


def test_mcp_tool_schemas_convert_cleanly_for_gemini():
    import asyncio
    from app.ai_agent import _mcp_tools_to_gemini
    from app.mcp_server import mcp

    tools = asyncio.run(mcp.list_tools())
    assert len(tools) == 8
    converted = _mcp_tools_to_gemini(tools)
    declarations = converted[0]["functionDeclarations"]
    assert len(declarations) == 8

    by_name = {d["name"]: d for d in declarations}
    sr_params = by_name["search_restaurants"]["parameters"]
    assert sr_params["type"] == "object"
    assert "city" in sr_params["properties"]
    assert sr_params["properties"]["city"]["type"] == "string"
    assert sr_params["properties"]["city"]["nullable"] is True
    assert "anyOf" not in str(converted)
    assert "additionalProperties" not in str(converted)
    assert "title" not in str(by_name["search_restaurants"]["parameters"])
    assert "dish_id" in by_name["add_to_cart"]["parameters"]["properties"]
    assert "confirmation_token" in by_name["place_order"]["parameters"]["properties"]


def test_eval_token_endpoint_creates_fresh_user_with_token(client):
    r1 = client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": ["gluten"], "city": "Mumbai", "budget": 350},
    )
    assert r1.status_code == 201, r1.text
    body1 = r1.json()
    assert "token" in body1 and isinstance(body1["token"], str) and len(body1["token"]) > 20

    # Verify token works on authenticated endpoint with exact profile
    me = client.get("/api/auth/me", headers=_headers(body1["token"]))
    assert me.status_code == 200
    assert me.json()["diet_preference"] == "jain"
    assert me.json()["allergies"] == ["gluten"]
    assert me.json()["default_city"] == "Mumbai"
    assert me.json()["budget_limit"] == 350.0

    # Second call creates a DIFFERENT fresh user
    r2 = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"},
    )
    assert r2.status_code == 201
    assert r2.json()["user"]["id"] != body1["user"]["id"]


def test_render_cloud_env_prefers_platform_gemini_key_and_selects_gemini(client, monkeypatch, tmp_path):
    from app import config

    fake_env = tmp_path / ".env"
    fake_env.write_text("AI_PROVIDER=auto\nGEMINI_API_KEY=stale-file-key\n", encoding="utf-8")
    monkeypatch.setattr(config, "BACKEND_ENV_PATH", fake_env)
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "platform-render-test-key")
    monkeypatch.setenv("AI_PROVIDER", "auto")

    settings = config.load_backend_ai_settings()
    assert settings["gemini_api_key"] == "platform-render-test-key"
    assert settings["ai_provider"] == "gemini" or settings["ai_provider"] == "auto"

    health = client.get("/health")
    assert health.status_code == 200
    ai = health.json()["ai"]
    assert ai["configured"] is True
    assert ai["provider"] == "gemini"
    assert ai["gemini_key_present"] is True
    assert ai["env_file"] == "backend environment variables"
    # Never expose secret in /health response
    assert "platform-render-test-key" not in health.text
    assert "stale-file-key" not in health.text

    # Cloud error message points to Render/platform env vars, not backend/.env
    code, msg = config.classify_gemini_http_error(401, "UNAUTHENTICATED", "gemini-3.5-flash-lite")
    assert code == "invalid_key"
    assert "backend environment variables" in msg
    assert "platform-render-test-key" not in msg

    # Missing key on Render reports key_needed cleanly without crashing
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(config, "BACKEND_ENV_PATH", tmp_path / "missing.env")
    missing_health = client.get("/health").json()["ai"]
    assert missing_health["configured"] is False
    assert missing_health["status"] == "key_needed"
    assert missing_health["gemini_key_present"] is False
    assert "backend environment variables" in missing_health["message"]
