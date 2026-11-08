"""FastAPI authentication and authorization dependencies."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from nexusai.auth.security import decode_access_token
from nexusai.config import get_settings
from nexusai.db.repository import get_repository

logger = logging.getLogger(__name__)

security_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
) -> Dict[str, Any]:
    """Validate JWT bearer token or Developer API key and retrieve authenticated user account."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token or API key.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()
    repo = get_repository()

    # 1. Developer API Key Authentication (nx_live_...)
    if token.startswith("nx_live_"):
        api_user = repo.verify_api_key(token)
        if not api_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked API key.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        # An API key must never grant administrator privileges
        return {
            "id": api_user["user_id"],
            "email": api_user["email"],
            "name": api_user["name"],
            "role": "user",
            "auth_type": "api_key",
            "key_id": api_user["key_id"],
        }

    # 2. JWT Bearer Token Authentication
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check if token JTI was revoked
    jti = payload.get("jti")
    if jti and repo.is_token_revoked(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked or logged out.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims.")

    user = repo.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found.")

    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
) -> Optional[Dict[str, Any]]:
    """Retrieve user if valid Bearer token is provided; returns None otherwise."""
    if not credentials or not credentials.credentials:
        return None
    try:
        return get_current_user(credentials)
    except HTTPException:
        return None


def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key"),
) -> Dict[str, Any]:
    """Authorize administrator access via user role ('admin') or administrative secret header."""
    settings = get_settings()

    # 1. Authorize via valid X-Admin-Key header
    if x_admin_key and x_admin_key.strip() == settings.admin_api_key.strip():
        if credentials and credentials.credentials:
            try:
                return get_current_user(credentials)
            except HTTPException:
                pass
        return {"id": "admin", "email": "admin@nexusai.local", "role": "admin", "name": "System Admin"}

    # 2. Authorize via authenticated admin account
    if credentials and credentials.credentials:
        user = get_current_user(credentials)
        if user.get("auth_type") == "api_key":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: API keys cannot access administrative resources.",
            )
        if user.get("role") != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Administrative privileges required.",
            )
        return user

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Forbidden: Administrative privileges or valid X-Admin-Key required.",
    )
