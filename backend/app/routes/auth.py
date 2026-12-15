from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.auth_limits import clear_failures, hit, record_failure, too_many_failures
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import LoginIn, PasswordIn, SignupIn, TokenOut, UserOut
from app.security import (
    burn_password_check,
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

LOCKED_OUT = "Too many failed attempts for this account. Try again in a few minutes."


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=str(user.id), email=user.email,
        has_password=bool(user.password_hash), created_at=user.created_at,
    )


def _token_response(user: User) -> TokenOut:
    token, expires_in = create_access_token(user.id)
    return TokenOut(access_token=token, expires_in=expires_in, user=_user_out(user))


async def _limit_by_ip(request: Request, action: str) -> None:
    ip = request.client.host if request.client else "unknown"
    if not await hit(f"{action}:{ip}", settings.AUTH_RATE_LIMIT_PER_MINUTE):
        raise HTTPException(status_code=429, detail="Too many attempts, try again in a minute")


@router.post("/signup", response_model=TokenOut, status_code=201)
async def signup(body: SignupIn, request: Request, db: AsyncSession = Depends(get_db)):
    await _limit_by_ip(request, "signup")

    existing = await db.execute(select(User.id).where(func.lower(User.email) == body.email))
    if existing.first() is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(
        email=body.email,
        password_hash=await hash_password(body.password),
        password_changed_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    return _token_response(user)


@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, request: Request, db: AsyncSession = Depends(get_db)):
    await _limit_by_ip(request, "login")
    if await too_many_failures(body.email):
        raise HTTPException(status_code=429, detail=LOCKED_OUT)

    result = await db.execute(select(User).where(func.lower(User.email) == body.email))
    user = result.scalars().first()

    if user is None or not user.password_hash:
        await burn_password_check(body.password)
        valid = False
    else:
        valid = await verify_password(body.password, user.password_hash)

    if not valid:
        await record_failure(body.email)
        raise HTTPException(status_code=401, detail="Invalid email or password")

    await clear_failures(body.email)
    if needs_rehash(user.password_hash):
        user.password_hash = await hash_password(body.password)
        await db.commit()
    return _token_response(user)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return _user_out(user)


@router.post("/password", response_model=TokenOut)
async def set_password(
    body: PasswordIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
  

    if user.password_hash:
        if await too_many_failures(user.email):
            raise HTTPException(status_code=429, detail=LOCKED_OUT)
        if not body.current_password or not await verify_password(body.current_password, user.password_hash):
            await record_failure(user.email)
            raise HTTPException(status_code=403, detail="Current password is incorrect")
        await clear_failures(user.email)

    user.password_hash = await hash_password(body.new_password)
    user.password_changed_at = datetime.now(timezone.utc)
    await db.commit()
    return _token_response(user)
