"""FastAPI entrypoint for Twiggy Genie backend."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth_routes, chat_routes, commerce_routes, eval_routes
from app.config import APP_NAME, APP_VERSION, CORS_ORIGINS, MCP_URL, get_ai_status
from app.database import SessionLocal, init_db
from app.models import Dish, Restaurant

MOUNT_MCP_ON_FASTAPI = bool(
    os.getenv("VERCEL") or os.getenv("MOUNT_MCP_ON_FASTAPI", "").strip() in ("1", "true", "True")
)

_mcp_sub_app = None
if MOUNT_MCP_ON_FASTAPI:
    from app.mcp_server import create_app as create_mcp_app

    _mcp_sub_app = create_mcp_app(include_init_db=False)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    init_db()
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

CORS_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://twiggy-genie-1-aal2.onrender.com",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
        "mcp_endpoint": MCP_URL,
        "mcp_mounted": _mcp_sub_app is not None,
        "ai": get_ai_status(),
    }


@app.get("/", tags=["Health"])
def root():
    return {
        "app": APP_NAME,
        "docs": "/docs",
        "health": "/health",
        "mcp_endpoint": MCP_URL,
    }


# On Vercel (or when MOUNT_MCP_ON_FASTAPI=1), mount stateless Streamable HTTP MCP at /mcp
# after FastAPI routes so /docs, /health, and /api/* continue to be handled by FastAPI.
if _mcp_sub_app is not None:
    app.mount("/", _mcp_sub_app)
