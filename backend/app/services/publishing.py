"""Publishing posts to connected social integrations and running due scheduled posts."""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass

import httpx2
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.api.v1.integrations import ensure_integrations
from app.models import Campaign, ContentPiece, PublishAttempt, User, WorkspaceIntegration, utcnow
from app.schemas.campaigns import preview
from app.services import image_gen, notify
from app.services.audit import record

log = logging.getLogger("uvicorn.error")


@dataclass
class TargetResult:
    platform: str
    success: bool
    publisher: str
    message: str
    external_url: str | None = None


def _piece_image_data_url(piece: ContentPiece) -> str:
    """Return the piece's saved image as a data URL, or render a brand-palette PNG on demand."""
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
        elif integ.endpoint_url:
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
    return published_count
