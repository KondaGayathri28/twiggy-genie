"""SQLAlchemy ORM models for Twiggy Genie."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    diet_preference = Column(String(32), default="veg", nullable=False)  # veg, egg, nonveg, jain
    allergies_json = Column(Text, default="[]", nullable=False)
    budget_limit = Column(Float, nullable=True)
    default_city = Column(String(80), default="Bengaluru", nullable=False)
    default_address_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    addresses = relationship("Address", back_populates="user", cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")

    @property
    def allergies(self) -> list[str]:
        try:
            data = json.loads(self.allergies_json or "[]")
            return [str(a).strip().lower() for a in data if str(a).strip()]
        except json.JSONDecodeError:
            return []

    @allergies.setter
    def allergies(self, values: list[str]) -> None:
        cleaned = sorted({str(v).strip().lower() for v in values if str(v).strip()})
        self.allergies_json = json.dumps(cleaned)


class Address(Base):
    __tablename__ = "addresses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    label = Column(String(80), nullable=False)
    street_address = Column(String(255), nullable=False)
    city = Column(String(80), nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="addresses")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(32), primary_key=True, index=True)  # R001..R120 preserved verbatim
    name = Column(String(160), nullable=False, index=True)
    city = Column(String(80), nullable=False, index=True)
    cuisine = Column(String(80), nullable=False, index=True)
    description = Column(Text, default="", nullable=False)  # Original untrusted text preserved
    has_injection_warning = Column(Boolean, default=False, nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    rating = Column(Float, default=0.0, nullable=False)
    open_hours = Column(String(64), default="", nullable=False)
    is_open = Column(Boolean, default=True, nullable=False, index=True)
    price_band = Column(Integer, default=2, nullable=False, index=True)

    dishes = relationship("Dish", back_populates="restaurant", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(32), primary_key=True, index=True)  # D0001..D3000 preserved verbatim
    restaurant_id = Column(
        String(32), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = Column(String(160), nullable=False, index=True)
    veg_type = Column(String(24), nullable=False, index=True)  # veg, egg, nonveg
    jain_friendly = Column(Boolean, default=False, nullable=False, index=True)
    spice_level = Column(Integer, default=0, nullable=False)
    allergens_json = Column(Text, default="[]", nullable=False)
    allergen_info_present = Column(Boolean, default=False, nullable=False)
    price = Column(Float, nullable=False, index=True)
    prep_minutes = Column(Integer, default=15, nullable=False)
    rating = Column(Float, default=0.0, nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)

    restaurant = relationship("Restaurant", back_populates="dishes")

    @property
    def allergens(self) -> list[str]:
        try:
            data = json.loads(self.allergens_json or "[]")
            return [str(a).strip().lower() for a in data if str(a).strip()]
        except json.JSONDecodeError:
            return []


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_id", "dish_id", name="uq_user_dish_cart"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dish_id = Column(String(32), ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False)
    restaurant_id = Column(String(32), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="cart_items")
    dish = relationship("Dish")
    restaurant = relationship("Restaurant")


class OrderPreview(Base):
    __tablename__ = "order_previews"

    id = Column(String(64), primary_key=True, index=True)  # confirmation token
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id = Column(String(32), nullable=False)
    restaurant_name = Column(String(160), nullable=False)
    address_id = Column(Integer, nullable=True)
    address_snapshot = Column(Text, default="", nullable=False)
    items_snapshot_json = Column(Text, nullable=False)
    subtotal = Column(Float, nullable=False)
    delivery_fee = Column(Float, nullable=False)
    taxes = Column(Float, nullable=False)
    total = Column(Float, nullable=False)
    eta_minutes = Column(Integer, nullable=False)
    warnings_json = Column(Text, default="[]", nullable=False)
    requires_high_value_confirm = Column(Boolean, default=False, nullable=False)
    status = Column(String(24), default="pending", nullable=False)  # pending, used, expired
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    restaurant_id = Column(String(32), ForeignKey("restaurants.id"), nullable=False)
    restaurant_name = Column(String(160), nullable=False)
    address_snapshot = Column(Text, default="", nullable=False)
    items_json = Column(Text, nullable=False)
    subtotal = Column(Float, nullable=False)
    delivery_fee = Column(Float, nullable=False)
    taxes = Column(Float, nullable=False)
    total = Column(Float, nullable=False)
    eta_minutes = Column(Integer, nullable=False)
    status = Column(String(32), default="PLACED", nullable=False, index=True)
    status_history_json = Column(Text, default="[]", nullable=False)
    payment_method = Column(String(32), default="COD", nullable=False)
    confirmation_token = Column(String(64), nullable=False)
    placed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="orders")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), default="New Twiggy Genie Chat", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        String(64), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(24), nullable=False)  # user, assistant, tool
    content = Column(Text, nullable=False)
    tool_calls_json = Column(Text, default="[]", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    event_type = Column(String(80), nullable=False, index=True)
    details_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
