"""Genie AI assistant chat routes backed by MCP tool calling."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai_agent import run_genie_chat
from app.auth import get_current_token, get_current_user
from app.config import PUBLIC_MCP_URL, get_ai_status_live
from app.database import get_db
from app.models import ChatMessage, ChatSession, User
from app.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["Genie AI Assistant"])


@router.get("/status")
async def ai_status():
    status = await get_ai_status_live()
    status["mcp_endpoint"] = PUBLIC_MCP_URL
    return status


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return {
        "sessions": [
            {
                "id": s.id,
                "title": s.title,
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
            }
            for s in sessions
        ]
    }


@router.get("/sessions/{session_id}")
def get_session_messages(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id, ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return {
        "session": {"id": session.id, "title": session.title},
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_calls": json.loads(m.tool_calls_json or "[]"),
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }


@router.post("", response_model=ChatResponse)
async def send_chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    token: str = Depends(get_current_token),
    db: Session = Depends(get_db),
):
    result = await run_genie_chat(
        db=db,
        user=user,
        bearer_token=token,
        message=payload.message,
        session_id=payload.session_id,
        max_total=payload.max_total,
    )
    return ChatResponse(**result)
