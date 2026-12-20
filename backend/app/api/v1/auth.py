"""Sign-up, sign-in, token refresh, sign-out and the current user (US11)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select, update

from app.core.config import settings
from app.core.deps import DB, CurrentUser, Member
from app.core.errors import errors
from app.core.passwords import hash_password, needs_rehash, verify_decoy, verify_password
from app.core.rate_limit import login_address_failures, login_failures, signup_attempts
from app.core.security import create_access_token, hash_token, new_secret_token, refresh_expiry
from app.models import BrandKit, Membership, RefreshToken, User, Workspace, utcnow
from app.schemas.auth import GoogleIn, LoginIn, RefreshIn, RegisterIn, TokenOut, UserOut, WorkspaceOut, user_out
from app.services import google_auth
from app.services.audit import record

router = APIRouter(prefix="/api/v1", tags=["auth"])

US11 = {"x-user-stories": ["US11"]}


def _issue(db, user: User) -> TokenOut:
    refresh = new_secret_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_token(refresh), expires_at=refresh_expiry()))
    db.commit()
    return TokenOut(
        access_token=create_access_token(user.id),
        refresh_token=refresh,
        expires_in=settings.access_token_minutes * 60,
        user=user_out(user),
    )


def _address(request: Request) -> str:
    return request.client.host if request.client else "-"


def _check_can_sign_in(user: User) -> None:
    if user.status != "active":
        raise HTTPException(403, "This account is suspended")
    if not user.is_platform_admin and user.memberships and all(
        m.workspace.status != "active" for m in user.memberships
    ):
        raise HTTPException(403, "This workspace is suspended")


@router.post(
    "/auth/register", status_code=201, response_model=TokenOut, responses=errors(409, 422, 429), openapi_extra=US11,
    summary="Create an account and a new workspace",
    description="Signing up creates a new workspace with you as its Manager, plus an empty brand kit. "
                "Approvers and creators join an existing workspace through a Manager's invite instead. "
                "One address can sign up 10 times an hour; after that, 429 says when to try again.",
)
def register(body: RegisterIn, request: Request, db: DB):
    address = _address(request)
    wait = signup_attempts.retry_after(address)
    if wait:
        raise HTTPException(429, f"Too many sign-ups from this address. Try again in {wait // 60 + 1} minutes.",
                            headers={"Retry-After": str(wait)})
    signup_attempts.fail(address)
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(409, "Email already registered")
    name = body.name or email.split("@")[0]
    workspace = Workspace(
        name=body.workspace_name or f"{name}'s workspace",
        socials=[{"id": c, "handle": "", "connected": False} for c in ("linkedin", "instagram", "facebook")],
    )
    user = User(email=email, name=name, hashed_password=hash_password(body.password))
    db.add_all([workspace, user])
    db.add(Membership(user=user, workspace=workspace, role="manager"))
    db.add(BrandKit(workspace=workspace, name=workspace.name))
    db.flush()
    record(db, user, "created workspace", workspace_id=workspace.id, target=workspace.name)
    return _issue(db, user)


@router.post(
    "/auth/login", response_model=TokenOut, responses=errors(401, 403, 429), openapi_extra=US11,
    summary="Sign in with email and password",
    description="Returns a short-lived access token and a refresh token. After 5 failed attempts for one "
                "email from one address, or 30 from one address across all emails, within 15 minutes, "
                "sign-in is refused with 429 until the window passes.",
)
def login(body: LoginIn, request: Request, db: DB):
    email = body.email.lower()
    address = _address(request)
    key = f"{email}|{address}"
    wait = max(login_failures.retry_after(key), login_address_failures.retry_after(address))
    if wait:
        raise HTTPException(429, f"Too many failed sign-ins. Try again in {wait} seconds.",
                            headers={"Retry-After": str(wait)})
    user = db.scalar(select(User).where(User.email == email))
    # An unknown email is checked against a decoy, so the reply takes as long as for a wrong password.
    if not (verify_password(body.password, user.hashed_password) if user else verify_decoy(body.password)):
        login_failures.fail(key)
        login_address_failures.fail(address)
        raise HTTPException(401, "Invalid email or password")
    _check_can_sign_in(user)
    login_failures.clear(key)
    if needs_rehash(user.hashed_password):
        user.hashed_password = hash_password(body.password)
    return _issue(db, user)


@router.post(
    "/auth/google", response_model=TokenOut, responses=errors(401, 403, 429), openapi_extra=US11,
    summary="Sign in with Google",
    description="For people who already have an account: the Google account's verified email must match it. "
                "Google never creates an account; someone new signs up or accepts an invite first.",
)
def google_login(body: GoogleIn, request: Request, db: DB):
    address = _address(request)
    wait = login_address_failures.retry_after(address)
    if wait:
        raise HTTPException(429, f"Too many failed sign-ins. Try again in {wait} seconds.",
                            headers={"Retry-After": str(wait)})
    try:
        email = google_auth.verified_email(body.credential)
    except google_auth.GoogleError as exc:
        login_address_failures.fail(address)
        raise HTTPException(401, str(exc)) from exc
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise HTTPException(403, f"No Vibe Studio account uses {email}. Sign up, or ask a Manager to invite you, "
                                 "then Google sign-in works too.")
    _check_can_sign_in(user)
    return _issue(db, user)


@router.post(
    "/auth/refresh", response_model=TokenOut, responses=errors(401, 403), openapi_extra=US11,
    summary="Swap a refresh token for new tokens",
    description="Each refresh token works once and is replaced. Presenting one that was already used "
                "signs the user out everywhere, because it may have been stolen.",
)
def refresh(body: RefreshIn, db: DB):
    now = utcnow()
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(body.refresh_token)))
    if row is None or row.expires_at <= now:
        raise HTTPException(401, "Your session has expired; sign in again")
    if row.revoked_at is not None:
        db.execute(update(RefreshToken).where(RefreshToken.user_id == row.user_id,
                                              RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
        db.commit()
        raise HTTPException(401, "This session was already used; sign in again")
    user = db.get(User, row.user_id)
    _check_can_sign_in(user)
    row.revoked_at = now
    return _issue(db, user)


@router.post(
    "/auth/logout", status_code=204, response_class=Response, openapi_extra=US11,
    summary="Sign out",
    description="Revokes the refresh token. The access token stops working when it expires. "
                "Always answers 204, so it can't be used to test whether a token exists.",
)
def logout(body: RefreshIn, db: DB):
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(body.refresh_token)))
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
        db.commit()
    return Response(status_code=204)


@router.get(
    "/auth/me", response_model=UserOut, responses=errors(401, 403), openapi_extra=US11,
    summary="The signed-in user, with their role and workspace",
)
def me(user: CurrentUser):
    return user_out(user)


@router.post(
    "/auth/me/guide-seen", response_model=UserOut, responses=errors(401, 403), openapi_extra=US11,
    summary="Note that you've taken or skipped the welcome guide",
    description="The app greets someone with the guide until this is called. Calling it again keeps the first "
                "date. The guide can still be replayed from the Guide page at any time.",
)
def guide_seen(user: CurrentUser, db: DB):
    if user.guide_seen_at is None:
        user.guide_seen_at = utcnow()
        db.commit()
    return user_out(user)


@router.get(
    "/workspace", response_model=WorkspaceOut, responses=errors(401, 403), openapi_extra=US11,
    summary="The caller's workspace and its generation quota",
)
def workspace(actor: Member):
    return actor.workspace
