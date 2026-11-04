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
    workspace_name: str | None = Field(default=None, min_length=1, max_length=80)


def current_user(authorization: str = Header(default="")) -> dict:
    token = authorization.removeprefix("Bearer ").strip()
    user_id = store.TOKENS.get(token)
    if not user_id or not store.USERS[user_id]["is_active"]:
        raise HTTPException(401, "Not authenticated")
    return store.USERS[user_id]


def require_member(user: dict = Depends(current_user)) -> dict:
    """Workspace content is for workspace members only; the platform admin gets 403."""
    if not user["workspace_id"]:
        raise HTTPException(403, "Only workspace members can access workspace content")
    return user


def require_roles(*roles: str):
    """Dependency factory: a workspace member holding one of ``roles``."""
    def checker(user: dict = Depends(require_member)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Your role can't do this")
        return user
    return checker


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
    # Signing up creates a new workspace and makes you its Manager.
    # Approvers and creators join an existing workspace through a Manager's invite.
    workspace = store.add_workspace(body.workspace_name or f"{body.email.split('@')[0]}'s workspace")
    return store.issue_tokens(store.add_user(body.email, "manager", workspace["id"], body.password))


@router.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return user


def _workspace_campaigns(user: dict) -> list[dict]:
    return [c for c in store.CAMPAIGNS if c["workspace_id"] == user["workspace_id"]]


@router.get("/campaigns")
def list_campaigns(user: dict = Depends(require_member)):
    return _workspace_campaigns(user)


@router.get("/content")
def list_content(campaign_id: str | None = None, status: str | None = None, user: dict = Depends(require_member)):
    visible = {c["id"] for c in _workspace_campaigns(user)}
    return [
        p for p in store.PIECES
        if p["campaign_id"] in visible
        and (campaign_id is None or p["campaign_id"] == campaign_id) and (status is None or p["status"] == status)
    ]
