"""Publishing posts to connected social integrations and running due scheduled posts.

When a scheduled post's time comes, the scheduler publishes it to its target platforms: for real to
Bluesky, Mastodon, LinkedIn and Facebook once their login is saved (app.services.social), over HTTP to a
network with an endpoint URL (such as Instavibe), or else through the built-in simulator.
Each post is claimed with a conditional update so two API processes never publish the same post twice.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from dataclasses import dataclass
from datetime import datetime

import httpx2
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.api.v1.integrations import ensure_integrations
from app.models import Campaign, ContentPiece, PublishAttempt, User, WorkspaceIntegration, utcnow
from app.schemas.campaigns import preview
from app.services import image_gen, images, notify, social
from app.services.audit import record

log = logging.getLogger("uvicorn.error")

PUBLISHER = "vibe studio"
# Audit verbs recorded by the scheduler, which has no user; feeds name it "scheduler".
SCHEDULER_VERBS = ("published", "failed to publish", "scheduler published", "publish failed")
RECORDED = "recorded as published in Vibe Studio; no social network account is connected"

# When the scheduler last looked for due posts in this process (the platform's health page shows it).
last_run: datetime | None = None


@dataclass
class TargetResult:
    platform: str
    success: bool
    publisher: str
    message: str
    external_url: str | None = None


def _picture(piece: ContentPiece) -> social.Picture | None:
    """The image the post uses (picked on the post's image versions), or None for a text-only post."""
    current = piece.current_image
    if current is None:
        return None
    try:
        data = images.path_for(current.storage_key).read_bytes()
    except (OSError, ValueError):
        return None
    return social.Picture(data, current.content_type, alt=f"Image for {piece.campaign.title}")


def _post_live(integration: WorkspaceIntegration, piece: ContentPiece, caption: str) -> TargetResult:
    """Publish to the real network; a refusal fails this target only, with the network's reason."""
    network = social.NAMES[integration.platform]
    publisher = f"{integration.platform}:live"
    if gap := social.missing(integration):
        return TargetResult(integration.platform, False, publisher, f"{network}: {gap} on the Integrations page")
    try:
        posted = social.post(integration, caption, _picture(piece))
    except social.SocialError as exc:
        return TargetResult(integration.platform, False, publisher, str(exc))
    note = f" ({posted.note})" if posted.note else ""
    return TargetResult(integration.platform, True, publisher, f"Posted to {network}{note}", posted.url)


def _piece_image_data_url(piece: ContentPiece) -> str:
    """Return the piece's image as a data URL, or render a brand-palette PNG on demand."""
    if picture := _picture(piece):
        return f"data:{picture.content_type};base64,{base64.b64encode(picture.data).decode('ascii')}"
    existing = image_gen.to_data_url(piece.image_key)
    if existing:
        return existing
    raw = image_gen.render_brand_png(piece)
    return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}"


def _dispatch_to_endpoint(
    integration: WorkspaceIntegration,
    piece: ContentPiece,
    caption: str,
) -> TargetResult:
    url = integration.endpoint_url.rstrip("/")
    target_url = f"{url}/api/posts" if integration.platform in ("instavibe", "instagram") else url
    headers = {"Content-Type": "application/json"}
    if integration.api_key:
        headers["Authorization"] = f"Bearer {integration.api_key}"
        headers["X-API-Key"] = integration.api_key

    payload = {
        "caption": caption,
        "text": caption,
        "platform": integration.platform,
        "username": (integration.handle or "creator").lstrip("@"),
        "image_data_url": _piece_image_data_url(piece),
        "external_id": f"post-{piece.id}",
    }
    try:
        res = httpx2.post(target_url, json=payload, headers=headers, timeout=15.0)
    except httpx2.HTTPError as exc:
        return TargetResult(
            platform=integration.platform,
            success=False,
            publisher=f"{integration.platform}:{url}",
            message=f"Network error calling {target_url}: {type(exc).__name__}",
        )

    if res.status_code not in (200, 201):
        detail = res.text[:200]
        try:
            body = res.json()
            detail = str(body.get("error") or body.get("detail") or detail)
        except Exception:
            pass
        return TargetResult(
            platform=integration.platform,
            success=False,
            publisher=f"{integration.platform}:{url}",
            message=f"HTTP {res.status_code}: {detail}",
        )

    ext_url: str | None = None
    try:
        body = res.json()
        if isinstance(body, dict) and isinstance(body.get("url"), str):
            ext_url = body["url"]
    except Exception:
        pass
    return TargetResult(
        platform=integration.platform,
        success=True,
        publisher=f"{integration.platform}:{url}",
        message=f"Published to {integration.name or integration.platform}" + (f" ({ext_url})" if ext_url else ""),
        external_url=ext_url,
    )


def resolve_targets(db: Session, piece: ContentPiece, *, all_socials: bool = False,
                    platforms: list[str] | None = None) -> list[str]:
    """Choose which platforms to publish to: explicit list, all connected integrations, or the post's own channel."""
    if platforms:
        return list(dict.fromkeys(platforms))
    integrations = ensure_integrations(db, piece.campaign.workspace)
    if all_socials:
        connected = [r.platform for r in integrations if r.connected]
        return connected or [piece.channel]
    if piece.publish_targets:
        return list(dict.fromkeys(piece.publish_targets))
    return [piece.channel]


def publish_piece(
    db: Session,
    piece: ContentPiece,
    *,
    targets: list[str] | None = None,
    actor_user: User | None = None,
    from_status: str | None = None,
) -> list[TargetResult]:
    """Deliver ``piece`` to every target integration, record PublishAttempts, update status, and notify."""
    workspace = piece.campaign.workspace
    integrations = {r.platform: r for r in ensure_integrations(db, workspace)}
    chosen = targets or piece.publish_targets or [piece.channel]
    caption = piece.current_version.body if piece.current_version else piece.campaign.title

    results: list[TargetResult] = []
    for platform in chosen:
        integ = integrations.get(platform)
        if integ is None or not integ.connected:
            res = TargetResult(
                platform=platform,
                success=False,
                publisher=platform,
                message=f"{platform} integration is not connected in Integrations settings",
            )
        elif social.is_live(integ):
            res = _post_live(integ, piece, caption)
        elif integ.endpoint_url and platform not in social.LIVE:  # a real network's URL isn't a webhook
            res = _dispatch_to_endpoint(integ, piece, caption)
        else:
            res = TargetResult(
                platform=platform,
                success=True,
                publisher=f"{platform}:studio",
                message=f"Published to {integ.handle or platform} (built-in simulator)",
            )
        db.add(PublishAttempt(
            piece_id=piece.id,
            publisher=res.publisher[:32],
            success=res.success,
            response=res.message,
            attempted_at=utcnow(),
        ))
        results.append(res)

    any_ok = any(r.success for r in results)
    prev_status = from_status or piece.status
    piece.status = "published" if any_ok else "failed"
    piece.publish_targets = list(chosen)
    if piece.scheduled_at is None:
        piece.scheduled_at = utcnow()

    verb = ("published" if actor_user else "scheduler published") if any_ok else "publish failed"
    summary = "; ".join(f"{r.platform}: {'ok' if r.success else r.message}" for r in results)
    record(
        db, actor_user, verb, workspace_id=workspace.id, piece=piece, version=piece.current_version,
        target=preview(caption), from_status=prev_status, to_status=piece.status, comment=summary[:500],
    )

    author_id = notify.author_id(piece)
    recipients = [uid for uid in {author_id, *notify.managers(db, workspace.id)} if uid is not None]
    if any_ok:
        note = f"{notify.post_name(piece)} was published to {', '.join(r.platform for r in results if r.success)}"
    else:
        note = f"Publishing failed for {notify.post_name(piece)}: {results[0].message if results else 'unknown error'}"
    notify.send(db, recipients, note, link=f"/campaigns/{piece.campaign_id}?post={piece.id}")
    return results


def run_due_publications(session_factory) -> int:
    """Publish every scheduled piece whose scheduled_at <= now. Safe against duplicate claims."""
    global last_run
    now = utcnow()
    with session_factory() as db:
        due_ids = list(db.scalars(
            select(ContentPiece.id)
            .where(ContentPiece.status == "scheduled", ContentPiece.scheduled_at.is_not(None), ContentPiece.scheduled_at <= now)
            .order_by(ContentPiece.scheduled_at)
        ))
    published_count = 0
    for pid in due_ids:
        with session_factory() as db:
            # Atomic claim: flip scheduled -> failed temporarily so no second worker picks it up simultaneously.
            claimed = db.execute(
                update(ContentPiece)
                .where(ContentPiece.id == pid, ContentPiece.status == "scheduled")
                .values(status="failed")
            )
            db.commit()
            if claimed.rowcount != 1:
                continue
            piece = db.scalar(
                select(ContentPiece)
                .where(ContentPiece.id == pid)
                .options(
                    selectinload(ContentPiece.campaign).selectinload(Campaign.workspace),
                    selectinload(ContentPiece.campaign).selectinload(Campaign.brand_kit),
                    selectinload(ContentPiece.versions),
                )
            )
            if piece is None:
                continue
            try:
                results = publish_piece(db, piece, from_status="scheduled")
                db.commit()
                if any(r.success for r in results):
                    published_count += 1
            except Exception as exc:
                log.exception("Failed publishing scheduled piece %s: %s", pid, exc)
                db.rollback()
    last_run = now
    return published_count


def _send(piece: ContentPiece) -> tuple[bool, str]:
    """Hand the post to its channel. Without a connected account there is nothing to call."""
    return True, RECORDED


def publish_due(db: Session, now: datetime | None = None, limit: int = 50) -> int:
    """Publish up to ``limit`` posts whose time has come, oldest first. Returns how many were handled."""
    global last_run
    now = now or utcnow()
    due = db.scalars(
        select(ContentPiece)
        .where(ContentPiece.status == "scheduled", ContentPiece.scheduled_at <= now)
        .order_by(ContentPiece.scheduled_at, ContentPiece.id).limit(limit)
        .options(selectinload(ContentPiece.campaign), selectinload(ContentPiece.current_version))
    ).all()
    handled = 0
    for piece in due:
        try:
            ok, response = _send(piece)
        except Exception as exc:  # a channel error fails this post, not the whole run
            ok, response = False, f"failed: {exc}"[:500]
        status = "published" if ok else "failed"
        claimed = db.execute(
            update(ContentPiece).where(ContentPiece.id == piece.id, ContentPiece.status == "scheduled")
            .values(status=status)
        ).rowcount
        if not claimed:  # another process published it first
            continue
        db.add(PublishAttempt(piece_id=piece.id, publisher=PUBLISHER, success=ok, response=response, attempted_at=now))
        body = piece.current_version.body if piece.current_version else ""
        record(db, None, "published" if ok else "failed to publish", workspace_id=piece.campaign.workspace_id,
               piece=piece, version=piece.current_version, target=preview(body), from_status="scheduled",
               to_status=status)
        text = f"Your {notify.post_name(piece)} was published" if ok else f"Your {notify.post_name(piece)} failed to publish"
        notify.send(db, [piece.campaign.owner_id], text, notify.post_link(piece))
        handled += 1
    db.commit()
    last_run = now
    return handled


async def run_scheduler(session_factory, interval: int) -> None:
    """Publish due posts every ``interval`` seconds until the API stops."""
    def tick() -> None:
        count = run_due_publications(session_factory)
        if count:
            log.info("Scheduler: handled %d due post(s)", count)

    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("Scheduler run failed; trying again next interval")
        await asyncio.sleep(interval)
