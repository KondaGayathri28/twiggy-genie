"""Application configuration loaded from backend/.env only for AI secrets."""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx
from dotenv import dotenv_values, load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
BACKEND_ENV_PATH = BACKEND_DIR / ".env"

# Load non-AI backend settings from backend/.env (never expose secrets to frontend).
load_dotenv(BACKEND_ENV_PATH, override=False)

APP_NAME = "Twiggy Genie"
APP_VERSION = "1.0.0"

DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = (DATA_DIR / "twiggy_genie.db").resolve()
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    "twiggy-genie-local-dev-secret-change-in-production-32chars",
)
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))

BACKEND_HOST = os.getenv("BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))

MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))
MCP_URL = os.getenv("MCP_URL", f"http://127.0.0.1:{MCP_PORT}/mcp")

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"

HIGH_VALUE_THRESHOLD = float(os.getenv("HIGH_VALUE_THRESHOLD", "2000"))
DELIVERY_FEE_FLAT = float(os.getenv("DELIVERY_FEE_FLAT", "35"))
TAX_RATE = float(os.getenv("TAX_RATE", "0.05"))
PREVIEW_TTL_MINUTES = int(os.getenv("PREVIEW_TTL_MINUTES", "15"))

# Reference city center coordinates (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune)
CITY_COORDS = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

# In-memory validation cache keyed by (key_sha256_prefix, model) -> (expires_at, status_dict)
_KEY_CHECK_CACHE: Dict[Tuple[str, str], Tuple[float, Dict[str, Any]]] = {}
_KEY_CHECK_TTL_SECONDS = 60.0


def load_backend_ai_settings() -> Dict[str, str]:
    """Read AI configuration strictly from backend/.env only (never frontend or root .env)."""
    values: Dict[str, Optional[str]] = (
        dotenv_values(BACKEND_ENV_PATH) if BACKEND_ENV_PATH.exists() else {}
    )
    provider = (values.get("AI_PROVIDER") or "auto").strip().lower()
    gemini_key = (values.get("GEMINI_API_KEY") or "").strip()
    gemini_model = (values.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
    openai_key = (values.get("OPENAI_API_KEY") or "").strip()
    openai_model = (values.get("OPENAI_MODEL") or DEFAULT_OPENAI_MODEL).strip()
    return {
        "ai_provider": provider,
        "gemini_api_key": gemini_key,
        "gemini_model": gemini_model,
        "openai_api_key": openai_key,
        "openai_model": openai_model,
    }


def _select_active_provider(settings: Dict[str, str]) -> Tuple[Optional[str], Optional[str]]:
    has_gemini = bool(settings["gemini_api_key"])
    has_openai = bool(settings["openai_api_key"])
    req = settings["ai_provider"]
    if req == "gemini":
        return ("gemini", settings["gemini_model"]) if has_gemini else (None, None)
    if req == "openai":
        return ("openai", settings["openai_model"]) if has_openai else (None, None)
    # auto: prefer Gemini
    if has_gemini:
        return "gemini", settings["gemini_model"]
    if has_openai:
        return "openai", settings["openai_model"]
    return None, None


def _base_status(settings: Dict[str, str]) -> Dict[str, Any]:
    active_provider, active_model = _select_active_provider(settings)
    has_gemini = bool(settings["gemini_api_key"])
    has_openai = bool(settings["openai_api_key"])
    configured = active_provider is not None
    return {
        "configured": configured,
        "key_valid": None,  # Populated by get_ai_status_live()
        "status": "configured" if configured else "key_needed",
        "message": (
            f"{active_provider.upper()} configured ({active_model})."
            if configured
            else "Add GEMINI_API_KEY to backend/.env to enable Genie AI."
        ),
        "provider": active_provider,
        "model": active_model,
        "env_file": "backend/.env",
        "gemini_key_present": has_gemini,
        "openai_key_present": has_openai,
        "requested_provider": settings["ai_provider"],
    }


def get_ai_status() -> Dict[str, Any]:
    """Synchronous status snapshot without making an external HTTP call."""
    return _base_status(load_backend_ai_settings())


def classify_gemini_http_error(status_code: int, body_text: str, model: str) -> Tuple[str, str]:
    """Translate Gemini REST error responses into clear, secret-free user messages."""
    low = (body_text or "").lower()
    if status_code in (400, 401, 403) and (
        "api_key" in low or "api key" in low or "permission" in low or "unauthenticated" in low or "invalid" in low or status_code in (401, 403)
    ):
        return (
            "invalid_key",
            "Invalid GEMINI_API_KEY in backend/.env. Check the key in Google AI Studio and try again.",
        )
    if status_code == 404:
        return (
            "model_not_found",
            f"Gemini model '{model}' was not found or is unavailable for this API key. Update GEMINI_MODEL in backend/.env.",
        )
    if status_code == 429:
        return (
            "quota_exceeded",
            "Gemini API quota or rate limit exceeded. Wait a moment or check your billing/quota.",
        )
    return (
        "api_error",
        f"Gemini API returned HTTP {status_code}. Verify GEMINI_API_KEY and GEMINI_MODEL in backend/.env.",
    )


def clear_ai_key_cache() -> None:
    _KEY_CHECK_CACHE.clear()


async def validate_gemini_key(api_key: str, model: str) -> Dict[str, Any]:
    """Validate GEMINI_API_KEY with a lightweight metadata request (never exposes the key)."""
    if not api_key:
        return {
            "key_valid": False,
            "status": "key_needed",
            "message": "Add GEMINI_API_KEY to backend/.env to enable Genie AI.",
        }

    digest = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]
    cache_key = (digest, model)
    now = time.monotonic()
    cached = _KEY_CHECK_CACHE.get(cache_key)
    if cached and cached[0] > now:
        return dict(cached[1])

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, headers={"x-goog-api-key": api_key})
        if resp.status_code == 200:
            result = {
                "key_valid": True,
                "status": "ready",
                "message": f"Gemini API key verified ({model}).",
            }
        else:
            code, msg = classify_gemini_http_error(resp.status_code, resp.text, model)
            result = {"key_valid": False, "status": code, "message": msg}
    except httpx.HTTPError:
        result = {
            "key_valid": None,
            "status": "unreachable",
            "message": "Could not reach Gemini API to validate GEMINI_API_KEY. Check internet connectivity.",
        }

    _KEY_CHECK_CACHE[cache_key] = (now + _KEY_CHECK_TTL_SECONDS, result)
    return dict(result)


async def get_ai_status_live() -> Dict[str, Any]:
    """Return live AI configuration status, validating GEMINI_API_KEY against Google's API."""
    settings = load_backend_ai_settings()
    status = _base_status(settings)
    if not status["configured"]:
        status["key_valid"] = False
        return status

    if status["provider"] == "gemini":
        check = await validate_gemini_key(settings["gemini_api_key"], settings["gemini_model"])
        status.update(check)
    else:
        status["key_valid"] = True
        status["status"] = "ready"
        status["message"] = f"OpenAI configured ({status['model']})."

    return status
