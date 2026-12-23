"""Restaurant, menu, cart, and order REST endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Dish, Restaurant, User
from app.schemas import (
    AddToCartRequest,
    CancelOrderRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
    UpdateCartItemRequest,
)
from app.services import commerce
from app.services.commerce import CommerceError

router = APIRouter(prefix="/api", tags=["Commerce"])


def _handle_error(exc: CommerceError):
    raise HTTPException(status_code=exc.status_code, detail=exc.to_dict()) from exc


@router.get("/metadata")
def metadata(db: Session = Depends(get_db)):
    return commerce.list_metadata(db)


@router.get("/restaurants")
def search_restaurants(
    query: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    price_band: Optional[int] = Query(default=None, ge=1, le=4),
    max_budget: Optional[float] = Query(default=None, gt=0),
    diet: Optional[str] = Query(default=None),
    exclude_allergens: Optional[str] = Query(default=None, description="Comma-separated allergens"),
    only_open: bool = Query(default=False),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    sort_by: str = Query(default="rating"),
    limit: int = Query(default=30, ge=1, le=120),
    db: Session = Depends(get_db),
):
    allergens_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens
        else None
    )
    return commerce.search_restaurants(
        db=db,
        user=None,
        query=query,
        city=city,
        cuisine=cuisine,
        price_band=price_band,
        max_budget=max_budget,
        diet=diet,
        exclude_allergens=allergens_list,
        only_open=only_open,
        min_rating=min_rating,
        sort_by=sort_by,
        limit=limit,
    )


@router.get("/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: str, db: Session = Depends(get_db)):
    try:
        menu = commerce.get_menu(db=db, restaurant_id=restaurant_id)
        return menu["restaurant"]
    except CommerceError as exc:
        _handle_error(exc)


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    diet: Optional[str] = Query(default=None),
    exclude_allergens: Optional[str] = Query(default=None),
    max_price: Optional[float] = Query(default=None, gt=0),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    allergens_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens
        else None
    )
    try:
        return commerce.get_menu(
            db=db,
            restaurant_id=restaurant_id,
            user=user,
            diet=diet,
            exclude_allergens=allergens_list,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            search=search,
            respect_user_profile=False,
        )
    except CommerceError as exc:
        _handle_error(exc)


@router.get("/restaurants/{restaurant_id}/menu/public")
def get_restaurant_menu_public(
    restaurant_id: str,
    diet: Optional[str] = Query(default=None),
    exclude_allergens: Optional[str] = Query(default=None),
    max_price: Optional[float] = Query(default=None, gt=0),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    allergens_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens
        else None
    )
    try:
        return commerce.get_menu(
            db=db,
            restaurant_id=restaurant_id,
            user=None,
            diet=diet,
            exclude_allergens=allergens_list,
            max_price=max_price,
            search=search,
        )
    except CommerceError as exc:
        _handle_error(exc)


@router.get("/dishes/{dish_id}")
def get_dish(dish_id: str, db: Session = Depends(get_db)):
    dish = db.query(Dish).filter(Dish.id == dish_id.strip()).first()
    if not dish:
        raise HTTPException(status_code=404, detail=f"Dish '{dish_id}' not found.")
    rest = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    return {
        "dish": commerce._serialize_dish(dish),
        "restaurant": commerce._serialize_restaurant(rest) if rest else None,
    }


@router.get("/cart")
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.view_cart(db=db, user=user)


@router.post("/cart/items")
def add_cart_item(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.add_to_cart(
            db=db,
            user=user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            clear_existing=payload.clear_existing,
        )
    except CommerceError as exc:
        _handle_error(exc)


@router.patch("/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.update_cart_item(db=db, user=user, dish_id=dish_id, quantity=payload.quantity)
    except CommerceError as exc:
        _handle_error(exc)


@router.delete("/cart/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.remove_from_cart(db=db, user=user, dish_id=dish_id)
    except CommerceError as exc:
        _handle_error(exc)


@router.delete("/cart")
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.clear_cart(db=db, user=user)


@router.post("/orders/preview")
def preview_order(
    payload: PreviewOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.preview_order(
            db=db,
            user=user,
            address_id=payload.address_id,
            max_total=payload.max_total,
        )
    except CommerceError as exc:
        _handle_error(exc)


@router.post("/orders")
def place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.place_order(
            db=db,
            user=user,
            confirmation_token=payload.confirmation_token,
            confirm_high_value=payload.confirm_high_value,
            payment_method=payload.payment_method,
        )
    except CommerceError as exc:
        _handle_error(exc)


@router.get("/orders")
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"orders": commerce.list_orders(db=db, user=user)}


@router.get("/orders/{order_id}")
def track_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.track_order(db=db, user=user, order_id=order_id)
    except CommerceError as exc:
        _handle_error(exc)


@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    payload: CancelOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.cancel_order(db=db, user=user, order_id=order_id, reason=payload.reason)
    except CommerceError as exc:
        _handle_error(exc)
