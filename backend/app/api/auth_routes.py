"""Authentication and user profile routes for CYVORA Sprint 3."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_token_payload, revoke_token_jti
from app.core.config import get_settings
from app.core.limiter import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User, UserPreferences
from app.db.session import get_db
from app.schemas.models import (
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    TokenResponse,
    UserProfile,
)

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def serialize_user(user: User) -> UserProfile:
    return UserProfile(
        id=str(user.id),
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at.isoformat(),
    )


@auth_router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().auth_rate_limit)
def register_user(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    _ = request
    normalized_email = str(payload.email).strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    try:
        pw_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        password_hash=pw_hash,
        role="user",
        is_active=True,
    )
    user.preferences = UserPreferences(
        theme="obsidian",
        highlight_enabled=True,
        show_explanations=True,
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while creating account.",
        ) from exc

    token, _jti, expires_in, _exp = create_access_token(str(user.id), user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=serialize_user(user),
    )


@auth_router.post("/login", response_model=TokenResponse)
@limiter.limit(lambda: get_settings().auth_rate_limit)
def login_user(request: Request, payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    _ = request
    normalized_email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    token, _jti, expires_in, _exp = create_access_token(str(user.id), user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=serialize_user(user),
    )


@auth_router.get("/me", response_model=UserProfile)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfile:
    return serialize_user(current_user)


@auth_router.post("/logout", response_model=LogoutResponse)
def logout_user(
    payload: dict = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    revoke_token_jti(db, payload)
    return LogoutResponse(message="Signed out and token revoked.")
