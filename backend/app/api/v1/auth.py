from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core import security
from ...core.config import settings
from ...core.deps import get_current_user, get_db
from ...core.limiter import limiter
from ...models.user import User
from ...schemas.auth import (
    AccessOut,
    LoginIn,
    RefreshIn,
    RegisterIn,
    TokenPair,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens(user: User) -> TokenPair:
    return TokenPair(
        access_token=security.create_access_token(user.id),
        refresh_token=security.create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenPair, status_code=201)
@limiter.limit("50/minute")
async def register(
    request: Request,
    payload: RegisterIn,
    db: AsyncSession = Depends(get_db),
):
    existing = (
        (
            await db.execute(select(User).where(User.email == payload.email))
        ).scalar_one_or_none()
    )
    if existing is not None:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=payload.email,
        hashed_password=security.hash_password(payload.password),
        role=payload.role if settings.OPEN_ROLE_SIGNUP else "creator",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return _tokens(user)


@router.post("/login", response_model=TokenPair)
@limiter.limit("50/minute")
async def login(request: Request, db: AsyncSession = Depends(get_db)):
    """Accepts OAuth2 password form (username/password) and JSON {email|username, password}."""
    content_type = request.headers.get("content-type", "")
    email: str | None = None
    password: str | None = None
    if "application/json" in content_type:
        try:
            data = LoginIn.model_validate(await request.json())
        except Exception:
            raise HTTPException(status_code=422, detail="Invalid login payload")
        email = data.email or data.username
        password = data.password
    else:
        form = await request.form()
        email = form.get("username") or form.get("email")
        password = form.get("password")
    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    query = select(User).where(
        (User.email == email)
        | (User.email == f"{email}@demo.dev")
        | (User.email == f"{email}@gmail.com")
    )
    user = (await db.execute(query)).scalars().first()
    if user is None or not security.verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return _tokens(user)


@router.post("/refresh", response_model=AccessOut)
async def refresh(payload: RefreshIn, db: AsyncSession = Depends(get_db)):
    try:
        data = security.decode_token(payload.refresh_token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    if data.get("type") != "refresh" or not data.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user = await db.get(User, data["sub"])
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    return AccessOut(access_token=security.create_access_token(user.id))


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)
