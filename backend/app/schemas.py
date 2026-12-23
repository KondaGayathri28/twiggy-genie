"""Pydantic schemas for Twiggy Genie API requests and responses."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignupRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    diet_preference: str = Field(default="veg", pattern="^(veg|egg|nonveg|jain)$")
    allergies: List[str] = Field(default_factory=list)
    budget_limit: Optional[float] = Field(default=None, gt=0)
    default_city: str = Field(default="Bengaluru", min_length=2, max_length=80)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class AddressCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    street_address: str = Field(..., min_length=3, max_length=255)
    city: str = Field(..., min_length=2, max_length=80)
    lat: Optional[float] = None
    lng: Optional[float] = None
    is_default: bool = False


class AddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    label: str
    street_address: str
    city: str
    lat: Optional[float]
    lng: Optional[float]
    is_default: bool


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    diet_preference: Optional[str] = Field(default=None, pattern="^(veg|egg|nonveg|jain)$")
    allergies: Optional[List[str]] = None
    budget_limit: Optional[float] = Field(default=None, ge=0)
    default_city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    default_address_id: Optional[int] = None


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    diet_preference: str
    allergies: List[str]
    budget_limit: Optional[float]
    default_city: str
    default_address_id: Optional[int]
    addresses: List[AddressOut] = Field(default_factory=list)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AddToCartRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=50)
    clear_existing: bool = False
    acknowledge_unverified_allergens: bool = True


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=50)


class PreviewOrderRequest(BaseModel):
    address_id: Optional[int] = None
    max_total: Optional[float] = Field(default=None, gt=0)


class PlaceOrderRequest(BaseModel):
    confirmation_token: str = Field(..., min_length=8, max_length=128)
    confirm_high_value: bool = False
    payment_method: str = Field(default="COD", pattern="^(COD|UPI|CARD)$")


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=240)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    max_total: Optional[float] = Field(default=None, gt=0)


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    ai_configured: bool
    ai_status: Optional[str] = None
    error_code: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    token_usage: Dict[str, int] = Field(default_factory=dict)
    latency_ms: float = 0.0
