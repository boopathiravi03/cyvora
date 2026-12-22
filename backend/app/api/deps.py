"""FastAPI authentication dependencies for protected routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.models import RevokedToken, User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str = "Authentication required.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Missing or invalid Bearer token.")
    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError:
        raise _unauthorized("Invalid or expired token.")

    jti = payload.get("jti")
    if jti:
        revoked = db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
        if revoked is not None:
            raise _unauthorized("Token has been revoked. Please sign in again.")
    return payload


def get_current_user(
    payload: dict = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> User:
    sub = payload.get("sub")
    if not sub:
        raise _unauthorized("Invalid token subject.")
    try:
        user_uuid = uuid.UUID(str(sub))
    except ValueError:
        raise _unauthorized("Invalid user identifier in token.")

    user = db.scalar(select(User).where(User.id == user_uuid))
    if user is None or not user.is_active:
        raise _unauthorized("User account not found or inactive.")
    return user


def revoke_token_jti(db: Session, payload: dict) -> None:
    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti or not exp:
        return
    expires_at = datetime.fromtimestamp(float(exp), tz=timezone.utc)
    try:
        if db.scalar(select(RevokedToken).where(RevokedToken.jti == jti)) is None:
            db.add(RevokedToken(jti=str(jti), expires_at=expires_at))
            db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
