"""Evaluation token endpoint for automated grading harnesses."""
from __future__ import annotations

import secrets
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import create_access_token, hash_password
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class EvalTokenRequest(BaseModel):
    diet: Optional[str] = Field(default=None)
    diet_preference: Optional[str] = Field(default=None)
    allergens: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    city: Optional[str] = Field(default=None)
    default_city: Optional[str] = Field(default=None)
    budget: Optional[float] = Field(default=None, gt=0)
    budget_limit: Optional[float] = Field(default=None, gt=0)
    name: Optional[str] = Field(default=None, max_length=120)


@router.post("/token", status_code=status.HTTP_201_CREATED)
def issue_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    """Create a fresh isolated user from the supplied profile and return a Bearer JWT usable on /mcp."""
    raw_diet = (payload.diet or payload.diet_preference or "veg").strip().lower()
    if raw_diet not in ("veg", "egg", "nonveg", "jain"):
        raw_diet = "veg"

    combined_allergens = [
        str(a).strip().lower()
        for a in (payload.allergens or payload.allergies or [])
        if str(a).strip()
    ]
    city = (payload.city or payload.default_city or "Bengaluru").strip()
    budget = payload.budget if payload.budget is not None else payload.budget_limit

    suffix = uuid.uuid4().hex[:10]
    email = f"eval_{suffix}@twiggygenie.local"
    name = (payload.name or f"Eval User {suffix[:6]}").strip()

    user = User(
        name=name,
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(18)),
        diet_preference=raw_diet,
        budget_limit=float(budget) if budget is not None else None,
        default_city=city,
    )
    user.allergies = combined_allergens
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return {
        "token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "diet": user.diet_preference,
            "allergens": user.allergies,
            "city": user.default_city,
            "budget": user.budget_limit,
        },
    }
