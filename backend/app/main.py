"""FastAPI entrypoint for Twiggy Genie backend."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth_routes, chat_routes, commerce_routes, eval_routes
from app.config import (
    APP_NAME,
    APP_VERSION,
    AUTO_SEED_DATASET,
    CORS_ORIGINS,
    PUBLIC_MCP_URL,
    get_ai_status,
)
from app.database import SessionLocal, init_db
from app.models import Dish, Restaurant

logger = logging.getLogger("twiggy_genie")

_mount_flag = os.getenv("MOUNT_MCP_ON_FASTAPI", "").strip().lower()
if _mount_flag in ("0", "false", "no"):
    MOUNT_MCP_ON_FASTAPI = False
elif _mount_flag in ("1", "true", "yes"):
    MOUNT_MCP_ON_FASTAPI = True
else:
    MOUNT_MCP_ON_FASTAPI = bool(os.getenv("VERCEL") or os.getenv("RENDER"))

_mcp_sub_app = None
if MOUNT_MCP_ON_FASTAPI:
    from app.mcp_server import create_app as create_mcp_app

    _mcp_sub_app = create_mcp_app(include_init_db=False)


def _ensure_dataset_seeded() -> None:
    if not AUTO_SEED_DATASET:
        return
    try:
        from app.scripts.import_dataset import import_dataset

        result = import_dataset(force=False, write_report=False)
        logger.info("Dataset seed status: %s", result)
    except Exception as exc:
        logger.warning("Auto-seed dataset skipped or failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    init_db()
    _ensure_dataset_seeded()
    if _mcp_sub_app is not None:
        async with _mcp_sub_app.router.lifespan_context(_mcp_sub_app):
            yield
    else:
        yield


app = FastAPI(
    title=f"{APP_NAME} API",
    version=APP_VERSION,
    description=(
        "AI-Powered Food Ordering backend over Model Context Protocol (MCP). "
        "All restaurant and dish records come directly from the original competition dataset."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
)

# Register API routes
app.include_router(auth_routes.router)
app.include_router(commerce_routes.router)
app.include_router(chat_routes.router)
app.include_router(eval_routes.router)


@app.get("/health", tags=["Health"])
def health_check():
    db = SessionLocal()
    try:
        restaurants = db.query(Restaurant).count()
        dishes = db.query(Dish).count()
    finally:
        db.close()

    return {
        "status": "ok",
        "app": APP_NAME,
        "version": APP_VERSION,
        "database": {
            "restaurants": restaurants,
            "dishes": dishes,
            "imported": restaurants > 0 and dishes > 0,
        },
        "mcp_endpoint": PUBLIC_MCP_URL,
        "mcp_mounted": _mcp_sub_app is not None,
        "cors_origins": CORS_ORIGINS,
        "ai": get_ai_status(),
    }


@app.get("/", tags=["Health"])
def root():
    return {
        "app": APP_NAME,
        "docs": "/docs",
        "health": "/health",
        "mcp_endpoint": PUBLIC_MCP_URL,
    }


# On Render/Vercel (or when MOUNT_MCP_ON_FASTAPI=1), mount stateless Streamable HTTP MCP at /mcp
# after FastAPI routes so /docs, /health, and /api/* continue to be handled by FastAPI.
if _mcp_sub_app is not None:
    app.mount("/", _mcp_sub_app)
