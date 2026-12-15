import uuid
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crypto import hash_gateway_key
from app.database import get_db
from app.models import ApiKey, User
from app.security import decode_access_token


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


async def _user_from_api_key(raw_key: str, db: AsyncSession) -> User:
    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == hash_gateway_key(raw_key), ApiKey.status == "active")
    )
    api_key = result.scalar_one_or_none()
    if api_key is None:
        raise _unauthorized("Invalid or revoked API key")

    api_key.last_used_at = datetime.now(timezone.utc)
    await db.commit()

    user = await db.get(User, api_key.user_id)
    if user is None:
        raise _unauthorized("Key belongs to a user that no longer exists")
    return user


async def _user_from_session_token(token: str, db: AsyncSession) -> User:
    payload = decode_access_token(token)
    if payload is None:
        raise _unauthorized("Invalid or expired session, sign in again")

    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        raise _unauthorized("Invalid session")

    user = await db.get(User, user_id)
    if user is None:
        raise _unauthorized("Invalid session")

    
    if user.password_changed_at and payload["iat"] < int(user.password_changed_at.timestamp()):
        raise _unauthorized("Session expired, sign in again")
    return user


async def get_current_user(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    
    if not authorization or not authorization.startswith("Bearer "):
        raise _unauthorized("Missing or malformed Authorization header")

    credential = authorization.removeprefix("Bearer ").strip()
    if credential.startswith("gw_"):
        return await _user_from_api_key(credential, db)
    return await _user_from_session_token(credential, db)
