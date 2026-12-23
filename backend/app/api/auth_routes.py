"""Authentication and user profile/address routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.config import CITY_COORDS
from app.database import get_db
from app.models import Address, User
from app.schemas import (
    AddressCreate,
    AddressOut,
    AuthResponse,
    LoginRequest,
    ProfileUpdate,
    SignupRequest,
    UserOut,
)

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


def _user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        diet_preference=user.diet_preference,
        allergies=user.allergies,
        budget_limit=user.budget_limit,
        default_city=user.default_city,
        default_address_id=user.default_address_id,
        addresses=[AddressOut.model_validate(a) for a in user.addresses],
    )


@router.post("/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        diet_preference=payload.diet_preference,
        budget_limit=payload.budget_limit,
        default_city=payload.default_city.strip(),
    )
    user.allergies = payload.allergies
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return AuthResponse(access_token=token, user=_user_to_out(user))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user.id, user.email)
    return AuthResponse(access_token=token, user=_user_to_out(user))


@router.get("/auth/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return _user_to_out(user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.diet_preference is not None:
        user.diet_preference = payload.diet_preference
    if payload.allergies is not None:
        user.allergies = payload.allergies
    if payload.budget_limit is not None:
        user.budget_limit = None if payload.budget_limit == 0 else float(payload.budget_limit)
    if payload.default_city is not None:
        user.default_city = payload.default_city.strip()
    if payload.default_address_id is not None:
        addr = (
            db.query(Address)
            .filter(Address.id == payload.default_address_id, Address.user_id == user.id)
            .first()
        )
        if not addr:
            raise HTTPException(status_code=404, detail="Address not found for this user.")
        for a in user.addresses:
            a.is_default = a.id == addr.id
        user.default_address_id = addr.id

    db.commit()
    db.refresh(user)
    return _user_to_out(user)


@router.get("/profile/addresses", response_model=list[AddressOut])
def list_addresses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Address).filter(Address.user_id == user.id).order_by(Address.is_default.desc(), Address.id.asc()).all()
    return [AddressOut.model_validate(a) for a in rows]


@router.post("/profile/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def add_address(
    payload: AddressCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lat, lng = payload.lat, payload.lng
    if lat is None or lng is None:
        city_key = payload.city.strip().lower()
        coords = CITY_COORDS.get(city_key)
        if coords:
            lat, lng = coords

    has_existing = db.query(Address).filter(Address.user_id == user.id).count() > 0
    is_default = payload.is_default or not has_existing

    if is_default:
        db.query(Address).filter(Address.user_id == user.id).update({"is_default": False})

    addr = Address(
        user_id=user.id,
        label=payload.label.strip(),
        street_address=payload.street_address.strip(),
        city=payload.city.strip(),
        lat=lat,
        lng=lng,
        is_default=is_default,
    )
    db.add(addr)
    db.flush()
    if is_default:
        user.default_address_id = addr.id
    db.commit()
    db.refresh(addr)
    return AddressOut.model_validate(addr)


@router.delete("/profile/addresses/{address_id}", status_code=status.HTTP_200_OK)
def delete_address(
    address_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user.id).first()
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found.")
    db.delete(addr)
    if user.default_address_id == address_id:
        user.default_address_id = None
    db.commit()
    return {"deleted": True, "address_id": address_id}
