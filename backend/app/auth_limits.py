import hashlib
import time

from app.config import settings
from app.redis_client import get_redis


async def hit(key: str, limit: int, window_seconds: int = 60) -> bool:
    """Count one attempt in a fixed window. True while the caller is under the limit."""
    r = get_redis()
    redis_key = f"authlimit:{key}:{int(time.time() // window_seconds)}"
    count = await r.incr(redis_key)
    if count == 1:
        await r.expire(redis_key, window_seconds)
    return count <= limit


def _failure_key(email: str) -> str:
    return f"loginfail:{hashlib.sha256(email.encode()).hexdigest()}"


async def too_many_failures(email: str) -> bool:
    value = await get_redis().get(_failure_key(email))
    return value is not None and int(value) >= settings.LOGIN_MAX_FAILURES


async def record_failure(email: str) -> None:
    r = get_redis()
    key = _failure_key(email)
    if await r.incr(key) == 1:
        await r.expire(key, settings.LOGIN_LOCKOUT_SECONDS)


async def clear_failures(email: str) -> None:
    await get_redis().delete(_failure_key(email))
