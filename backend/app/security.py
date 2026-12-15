import asyncio
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import settings

if len(settings.JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be set to a random string of at least 32 characters (see .env.example)")

_ALGORITHM = "HS256"
_hasher = PasswordHasher()
# Checked against when a login names an email that has no password, so those
# attempts take as long as a real one and the response time does not give the
# account away.
_DUMMY_HASH = _hasher.hash("not-a-real-password")


# Hashing is CPU heavy on purpose, so it runs off the event loop.
async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_hasher.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    try:
        return await asyncio.to_thread(_hasher.verify, password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


async def burn_password_check(password: str) -> None:
    await verify_password(password, _DUMMY_HASH)


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    token = jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + lifetime, "typ": "access"},
        settings.JWT_SECRET,
        algorithm=_ALGORITHM,
    )
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "access":
        return None
    return payload
