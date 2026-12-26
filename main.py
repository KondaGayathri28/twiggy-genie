
"""FastAPI entrypoint for Twiggy Genie backend."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth_routes, chat_routes, commerce_routes, eval_routes
from app.config import APP_NAME, APP_VERSION, MCP_URL, get_ai_status
from app.database import SessionLocal, init_db
from app.models import Dish, Restaurant


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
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

# CORS configuration for local development and Render frontend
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
