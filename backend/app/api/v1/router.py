from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, EmailStr, Field

from app import store

router = APIRouter(prefix="/api/v1")


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)


def current_user(authorization: str = Header(default="")) -> dict:
    token = authorization.removeprefix("Bearer ").strip()
    user_id = store.TOKENS.get(token)
    if not user_id or not store.USERS[user_id]["is_active"]:
        raise HTTPException(401, "Not authenticated")
    return store.USERS[user_id]


@router.post("/auth/login")
def login(body: LoginIn):
    user = store.find_by_email(body.email)
    if not user or store.PASSWORDS.get(body.email.lower()) != body.password:
        raise HTTPException(401, "Invalid email or password")
    if not user["is_active"]:
        raise HTTPException(403, "This account is deactivated")
    return store.issue_tokens(user)


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn):
    if store.find_by_email(body.email):
        raise HTTPException(409, "Email already registered")
    # Self-registration is always creator; roles are granted by an admin later.
    return store.issue_tokens(store.add_user(body.email, "creator", password=body.password))


@router.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return user


@router.get("/campaigns")
def list_campaigns(_: dict = Depends(current_user)):
    return store.CAMPAIGNS


@router.get("/content")
def list_content(campaign_id: str | None = None, status: str | None = None, _: dict = Depends(current_user)):
    return [
        p for p in store.PIECES
        if (campaign_id is None or p["campaign_id"] == campaign_id) and (status is None or p["status"] == status)
    ]
