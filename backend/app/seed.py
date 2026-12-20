"""Demo data: the same world the frontend's demo mode shows.

Two active workspaces (Vibe Studio and Harbor Coffee) and a suspended one,
eight people, three brand kits, four campaigns and eleven posts at every stage
of review (including one waiting for a Manager's sign-off and a suggested edit), with the notifications, model calls and publish attempts they would
have made. Times are relative to now, so the data always looks current.

    alembic upgrade head          # create the tables first
    python -m app.seed            # add the demo data to an empty database
    python -m app.seed --reset    # delete everything and start again

Every demo account's password is ``123456``.
"""

from __future__ import annotations

import argparse
import hashlib
import secrets
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.passwords import hash_password
from app.models import (
    AuditLog,
    Base,
    BrandKit,
    CalendarEvent,
    Campaign,
    CampaignHelper,
    ChatMessage,
    ContentPiece,
    ContentVersion,
    Invite,
    LLMCall,
    Membership,
    Notification,
    PublishAttempt,
    ReviewComment,
    User,
    Workspace,
    WorkspaceIntegration,
    utcnow,
)
from app.services.publishing import PUBLISHER, RECORDED

DEMO_PASSWORD = "123456"

# (key, email, name, role, workspace key); role "platform_admin" has no workspace
PEOPLE = [
    ("creator", "creator@demo.dev", "Creator", "creator", "vibe"),
    ("approver", "approver@demo.dev", "Approver", "approver", "vibe"),
    ("manager", "manager@demo.dev", "Manager", "manager", "vibe"),
    ("platform", "platform@demo.dev", "Platform Admin", "platform_admin", None),
    ("maya", "maya@demo.dev", "Maya", "creator", "vibe"),
    ("dev", "dev@demo.dev", "Dev", "approver", "vibe"),
    ("lena", "lena@harbor.dev", "Lena", "manager", "harbor"),
    ("omar", "omar@harbor.dev", "Omar", "creator", "harbor"),
]


@dataclass
class SeedRefs:
    """Ids of the rows the seed made, by name, for tests and scripts."""

    users: dict[str, int] = field(default_factory=dict)
    workspaces: dict[str, int] = field(default_factory=dict)
    brand_kits: dict[str, int] = field(default_factory=dict)
    campaigns: dict[str, int] = field(default_factory=dict)
    pieces: dict[str, int] = field(default_factory=dict)


@lru_cache(maxsize=1)
def _demo_hash() -> str:
    # Argon2 is slow on purpose; hash the shared demo password once per process.
    return hash_password(DEMO_PASSWORD)


def seed(db: Session, now: datetime | None = None) -> SeedRefs:
    """Add the demo world to ``db`` and commit. The database must be empty."""
    now = now or utcnow()
    ago = lambda hours: now - timedelta(hours=hours)  # noqa: E731
    refs = SeedRefs()

    workspaces = {
        "vibe": Workspace(
            name="Vibe Studio", plan="pro", generation_quota=500, generations_used=184, created_at=ago(24 * 40),
            socials=[
                {"id": "linkedin", "handle": "@vibestudio", "connected": True},
                {"id": "instagram", "handle": "@vibe.studio", "connected": True},
                {"id": "facebook", "handle": "Vibe Studio", "connected": False},
                {"id": "bluesky", "handle": "", "connected": False},
            ],
        ),
        "harbor": Workspace(name="Harbor Coffee", generations_used=61, created_at=ago(24 * 21), socials=_no_socials()),
        "northwind": Workspace(
            name="Northwind Outdoors", status="suspended", generations_used=150, created_at=ago(24 * 33),
            socials=_no_socials(),
        ),
    }
    db.add_all(workspaces.values())
    db.flush()
    db.add_all([
        WorkspaceIntegration(
            workspace=workspaces["vibe"], platform="instavibe", name="Instavibe",
            handle="@alex.mercer", endpoint_url="http://localhost:3000", api_key="vibe-ig-dev-key", connected=True,
        ),
        WorkspaceIntegration(
            workspace=workspaces["vibe"], platform="instagram", name="Instagram",
            handle="@vibe.studio", endpoint_url="", api_key="", connected=True,
        ),
        WorkspaceIntegration(
            workspace=workspaces["vibe"], platform="linkedin", name="LinkedIn Page",
            handle="@vibestudio", endpoint_url="", api_key="", connected=True,
        ),
        WorkspaceIntegration(
            workspace=workspaces["vibe"], platform="facebook", name="Facebook Page",
            handle="Vibe Studio", endpoint_url="", api_key="", connected=False,
        ),
        WorkspaceIntegration(  # not connected: a Manager adds the account's handle and app password
            workspace=workspaces["vibe"], platform="bluesky", name="Bluesky",
            handle="", endpoint_url="", api_key="", connected=False,
        ),
        WorkspaceIntegration(
            workspace=workspaces["vibe"], platform="blog", name="Company Blog",
            handle="blog.vibestudio", endpoint_url="", api_key="", connected=False,
        ),
    ])

    users: dict[str, User] = {}
    for i, (key, email, name, role, ws) in enumerate(PEOPLE):
        user = User(
            email=email, name=name, hashed_password=_demo_hash(),
            is_platform_admin=role == "platform_admin", created_at=ago(24 * (40 - i * 3)),
        )
        users[key] = user
        db.add(user)
        if ws:
            db.add(Membership(user=user, workspace=workspaces[ws], role=role, created_at=user.created_at))

    kits = {
        "vibe": BrandKit(
            workspace=workspaces["vibe"], name="Vibe Studio", tone="playful, confident, no corporate speak",
            hashtags=["#vibestudio", "#shipit", "#genz"], banned_words=["synergy", "leverage"],
            palette=["#6D4AFF", "#C6FF3D", "#FF4FA3", "#4FC3FF", "#FF8A3D"],
            fonts=[{"name": "Space Grotesk", "usage": "headings"}, {"name": "Inter", "usage": "body"}],
            cta_style="One punchy imperative", glossary=["drop: a product release, never a price cut"],
        ),
        "partner": BrandKit(
            workspace=workspaces["vibe"], name="Partner co-marketing", tone="warm, credible, lightly technical",
            hashtags=["#customerstories", "#builtwithvibe"], banned_words=["disrupt", "game-changer"],
            palette=["#16122B", "#3EC5FF", "#F6F4FF"], fonts=[{"name": "Inter", "usage": "body"}],
            cta_style="Soft invitation",
        ),
        "harbor": BrandKit(
            workspace=workspaces["harbor"], name="Harbor Coffee", tone="calm, warm, plain-spoken",
            hashtags=["#harborcoffee"], banned_words=["premium"], palette=["#3B2A20", "#E8D8C3"],
            cta_style="Gentle invitation",
        ),
    }
    db.add_all(kits.values())

    campaigns = {
        "spring": Campaign(
            workspace=workspaces["vibe"], owner=users["creator"], approver=users["approver"], brand_kit=kits["vibe"],
            title="Spring launch",
            brief="Announce the new spring collection across every channel.",
            objectives="Drive pre-orders in launch week and grow the newsletter list.",
            audience="Existing customers and 20–30 year-old first-time buyers",
            offer="Pre-orders ship first", cta="Pre-order the spring drop",
            notes="Keep it upbeat. Legal asked us not to promise delivery dates.",
            channels=["blog", "linkedin", "instagram", "facebook", "bluesky"],
            core_message={
                "headline": "The spring collection is here",
                "key_points": ["Lighter fabrics, bolder colours", "Made in small batches", "Pre-orders ship first"],
                "audience": "Existing customers and first-time buyers",
                "cta": "Pre-order the spring drop",
            },
            pinned=["Every piece mentions small-batch production"], created_at=ago(72),
        ),
        "stories": Campaign(
            workspace=workspaces["vibe"], owner=users["creator"], approver=users["approver"], brand_kit=kits["partner"],
            title="Customer stories",
            brief="Monthly spotlight on how teams use the studio.",
            objectives="Show real outcomes from customers to build trust with prospects.",
            audience="Marketing leads at small and mid-size teams", cta="Read the full story",
            channels=["linkedin", "blog", "bluesky"],
            core_message={
                "headline": "How Acme ships content 3x faster",
                "key_points": ["One brief, every channel", "Reviews in hours, not days", "Brand rules checked automatically"],
                "audience": "Marketing leads",
                "cta": "Read the full story",
            },
            created_at=ago(240),
        ),
        "campus": Campaign(
            workspace=workspaces["vibe"], owner=users["maya"], approver=users["approver"], brand_kit=kits["vibe"],
            title="Back-to-campus", helpers=[CampaignHelper(user=users["dev"], role="approver")],
            brief="Student discount week with a creator collab.", objectives="Sign up 500 students for the discount.",
            audience="University students", offer="20% off for students all week", cta="Grab your student code",
            notes="Campus Club approves the collab wording, so name them exactly as @campusclub.",
            channels=["instagram", "facebook", "linkedin", "bluesky"], pinned=["Mention that a student ID is needed"],
            created_at=ago(20),
        ),
        "winter": Campaign(
            workspace=workspaces["harbor"], owner=users["omar"], brand_kit=kits["harbor"], title="Winter blend",
            brief="Seasonal coffee blend launch.", objectives="Sell out the first roast.", audience="Regulars",
            cta="Order a bag", channels=["instagram"], created_at=ago(50),
        ),
    }
    db.add_all(campaigns.values())
    db.flush()
    db.add_all([
        ChatMessage(campaign=campaigns["spring"], role="user", author_id=users["creator"].id,
                    content="Keep it fun but mention the small-batch angle.", created_at=ago(30)),
        ChatMessage(campaign=campaigns["spring"], role="assistant",
                    content="Got it. I'll lead with the colours and close every variant on small batches. "
                            "Pinned it so later drafts keep it.", created_at=ago(30)),
    ])

    pieces = _seed_pieces(db, ago, users, campaigns)
    _seed_invites(db, now, users, workspaces)
    _seed_events(db, now, users, workspaces)
    _seed_activity(db, ago, users, workspaces, campaigns, pieces)
    db.add(AuditLog(
        workspace_id=None, actor=users["platform"], verb="suspended workspace", target="Northwind Outdoors",
        from_status="active", to_status="suspended", created_at=ago(100),
    ))
    db.commit()

    refs.users = {key: user.id for key, user in users.items()}
    refs.workspaces = {key: ws.id for key, ws in workspaces.items()}
    refs.brand_kits = {key: kit.id for key, kit in kits.items()}
    refs.campaigns = {key: c.id for key, c in campaigns.items()}
    refs.pieces = {key: p.id for key, p in pieces.items()}
    db.expire_all()  # tests query through the HTTP client; don't serve stale seeded rows from the fixture session
    return refs


def _no_socials() -> list[dict]:
    return [{"id": channel, "handle": "", "connected": False} for channel in ("linkedin", "instagram", "facebook", "bluesky")]


def _seed_pieces(db: Session, ago, users: dict[str, User], campaigns: dict[str, Campaign]) -> dict[str, ContentPiece]:
    """Posts at every stage: draft, in review, awaiting sign-off, sent back, rejected, approved, scheduled,
    published. An Approver's approval waits for a Manager's sign-off; a Manager's approval is the sign-off."""
    creator, maya = users["creator"], users["maya"]
    spring, stories, campus = campaigns["spring"], campaigns["stories"], campaigns["campus"]
    blog_draft = ("# The spring collection is here\n\nLighter fabrics, bolder colours, and every piece made in small "
                  "batches. Here's what's new and why pre-orders ship first.")
    # key: (campaign, channel, status, versions [(body, note, author, hours ago)], submitted h, decisions, extra)
    plan = {
        "blog_draft": (spring, "blog", "draft", [(blog_draft, "written by AI", creator, 26)], None, [],
                       {}),
        "linkedin_review": (spring, "linkedin", "in_review", [
            ("We're thrilled to unveil our spring line. Lighter fabrics, bolder colours, small batches. "
             "#vibestudio #shipit", "written by AI", creator, 28),
            ("Our spring line is live. Lighter fabrics, bolder colours, and every piece made in small batches "
             "so nothing goes to waste.\n\nPre-order the spring drop: link in comments. #vibestudio #shipit",
             "edited", creator, 6),
        ], 5, [], {}),
        "instagram_changes": (spring, "instagram", "changes_requested", [
            ("Spring drop incoming 🌸 Lighter fits, louder colours. Small batches only, so don't sleep on it. "
             "Link in bio. #vibestudio #genz #shipit #spring #fashion #newdrop", "written by AI", creator, 40),
        ], 36, [("request_changes", "Too many hashtags for our brand rules; keep it to three.", "approver", 30)], {}),
        "facebook_scheduled": (spring, "facebook", "scheduled", [
            ("Our spring collection drops this week. Lighter fabrics, bolder colours, made in small batches. "
             "Pre-order the spring drop today.", "written by AI", creator, 60),
        ], 55, [("signoff", "Clear and on-brand.", "manager", 50)], {"scheduled_in_hours": 72}),
        "stories_linkedin_approved": (stories, "linkedin", "approved", [
            ("How Acme ships content 3x faster: one brief, every channel, reviews in hours instead of days. "
             "Read the full story.", "written by AI", creator, 90),
        ], 80, [("approve", "Strong proof point, ready to go.", "approver", 70),
                ("signoff", "Signed off for the newsletter week.", "manager", 66)], {}),
        "stories_blog_published": (stories, "blog", "published", [
            ("# How Acme ships content 3x faster\n\nAcme's four-person team used to spend a week per campaign. "
             "Here's how they cut that to two days.", "written by AI", creator, 200),
        ], 190, [("approve", "Great story.", "approver", 180), ("signoff", "Good to publish.", "manager", 176)],
            {"scheduled_in_hours": -96}),
        "stories_linkedin_published": (stories, "linkedin", "published", [
            ("Spotlight: how Nimbus plans a quarter of content in one afternoon.", "written by AI", creator, 150),
        ], 140, [("signoff", "On brand.", "manager", 130)], {"scheduled_in_hours": -48}),
        "campus_instagram_review": (campus, "instagram", "in_review", [
            ("Students, this one's for you: 20% off all week with your student code. Collab drop with @campusclub. "
             "#vibestudio #shipit", "written by AI", maya, 9),
        ], 8, [], {}),
        "campus_facebook_rejected": (campus, "facebook", "rejected", [
            ("Leverage our synergy with campus clubs for maximum student engagement.", "written by AI", maya, 30),
        ], 29, [("reject", "Uses two banned words and reads like a press release.", "manager", 26)], {}),
        "spring_linkedin_scheduled": (spring, "linkedin", "scheduled", [
            ("Launch day is close. Here's a first look at the spring palette.", "written by AI", creator, 80),
        ], 75, [("approve", "Nice teaser.", "approver", 70), ("signoff", "Go.", "manager", 68)],
            {"scheduled_in_hours": 150}),
        # Bluesky: short like a post on X (300 characters, at most 2 hashtags)
        "spring_bluesky_review": (spring, "bluesky", "in_review", [
            ("Spring is here. Lighter fabrics, bolder colours, all made in small batches. Pre-order now and yours "
             "ships first. #vibestudio #spring #newdrop #fashion", "written by AI", creator, 20),
            ("Spring is here 🌸 Lighter fabrics, bolder colours, every piece made in small batches. "
             "Pre-orders ship first. #vibestudio #spring", "edited", creator, 7),
        ], 6, [], {}),
        "stories_bluesky_published": (stories, "bluesky", "published", [
            ("Acme's four-person team cut a week of campaign work to two days: one brief, every channel, reviews "
             "in hours. Read the full story. #vibestudio", "written by AI", creator, 120),
        ], 110, [("approve", "Short and clear.", "approver", 100), ("signoff", "Good to go.", "manager", 98)],
            {"scheduled_in_hours": -24}),
        "campus_bluesky_draft": (campus, "bluesky", "draft", [
            ("Students: 20% off all week with your student code, plus a collab drop with @campusclub. "
             "Bring your student ID. #vibestudio", "written by AI", maya, 10),
        ], None, [], {}),
        "campus_linkedin_signoff": (campus, "linkedin", "awaiting_signoff", [
            ("Back-to-campus week: 20% off with your student code, plus a collab drop with @campusclub. "
             "Bring your student ID in store or use the code online. #vibestudio", "written by AI", maya, 14),
        ], 12, [("approve", "Clear offer and the right tone for students.", "approver", 4)], {}),
    }
    # "approve" is an Approver's approval (it then waits for sign-off); "signoff" is a Manager's.
    verbs = {"approve": "approved", "signoff": "signed off", "reject": "rejected",
             "request_changes": "requested changes on"}
    outcome = {"approve": "awaiting_signoff", "signoff": "approved", "reject": "rejected",
               "request_changes": "changes_requested"}
    now = ago(0)
    pieces: dict[str, ContentPiece] = {}
    for key, (campaign, channel, status, versions, submitted, decisions, extra) in plan.items():
        piece = ContentPiece(
            campaign=campaign, channel=channel, status=status, created_at=ago(versions[0][3]),
            submitted_at=ago(submitted) if submitted is not None else None,
            scheduled_at=now + timedelta(hours=extra["scheduled_in_hours"]) if "scheduled_in_hours" in extra else None,
        )
        db.add(piece)
        for number, (body, note, author, hours) in enumerate(versions, start=1):
            piece.versions.append(ContentVersion(
                number=number, body=body, note=note, created_by=author, created_at=ago(hours),
                core_message=campaign.core_message,
            ))
        db.flush()
        piece.current_version = piece.versions[-1]
        title = _title(versions[0][0])
        first, last = piece.versions[0], piece.versions[-1]
        author = versions[0][2]
        db.add(AuditLog(
            workspace_id=campaign.workspace.id, actor=author, verb="drafted", target=title, campaign_id=campaign.id,
            piece_id=piece.id, version_id=first.id, channel=channel, to_status="draft", created_at=first.created_at,
        ))
        if submitted is not None:
            db.add(AuditLog(
                workspace_id=campaign.workspace.id, actor=author, verb="sent for review", target=title,
                campaign_id=campaign.id, piece_id=piece.id, version_id=last.id, channel=channel, from_status="draft",
                to_status="in_review", created_at=ago(submitted),
            ))
        stage = "in_review"
        for action, reason, reviewer, hours in decisions:
            db.add(AuditLog(
                workspace_id=campaign.workspace.id, actor=users[reviewer], verb=verbs[action], target=title,
                campaign_id=campaign.id, piece_id=piece.id, version_id=last.id, channel=channel, from_status=stage,
                to_status=outcome[action], comment=reason, created_at=ago(hours),
            ))
            stage = outcome[action]
        if status == "scheduled" or status == "published":
            db.add(AuditLog(
                workspace_id=campaign.workspace.id, actor=author, verb="scheduled", target=title, campaign_id=campaign.id,
                piece_id=piece.id, version_id=last.id, channel=channel, from_status="approved", to_status="scheduled",
                created_at=ago(decisions[-1][3] - 1),
            ))
        pieces[key] = piece

    linkedin = pieces["linkedin_review"]
    db.add(ReviewComment(
        piece=linkedin, version=linkedin.versions[-1], author=users["approver"],
        body="Love the waste angle. Can we name one fabric?", created_at=ago(3),
    ))
    instagram = pieces["instagram_changes"]
    db.add(ReviewComment(
        piece=instagram, version=instagram.versions[-1], author=users["approver"],
        body="Here it is with our three brand hashtags.", created_at=ago(30),
        suggestion="Spring drop incoming 🌸 Lighter fits, louder colours. Small batches only, so don't sleep on it. "
                   "Link in bio. #vibestudio #genz #shipit",
    ))
    return pieces


def _seed_activity(db: Session, ago, users: dict[str, User], workspaces: dict[str, Workspace],
                   campaigns: dict[str, Campaign], pieces: dict[str, ContentPiece]) -> None:
    """What the seeded posts would have left behind: notifications, model calls and publish attempts."""
    spring, campus = campaigns["spring"].id, campaigns["campus"].id
    notes = [
        (key, text, link, hours, read)
        for key in ("approver", "dev")
        for text, link, hours, read in [
            ("creator@demo.dev sent the Linkedin post in Spring launch for review",
             f"/review?post={pieces['linkedin_review'].id}", 5, False),
            ("maya@demo.dev sent the Instagram post in Back-to-campus for review",
             f"/review?post={pieces['campus_instagram_review'].id}", 8, key == "dev"),
        ]
    ] + [
        ("creator", "approver@demo.dev requested changes on your Instagram post in Spring launch with a suggested "
                    "edit: “Too many hashtags for our brand rules; keep it to three.”",
         f"/campaigns/{spring}?post={pieces['instagram_changes'].id}", 30, False),
        ("creator", "approver@demo.dev commented on your Linkedin post in Spring launch",
         f"/campaigns/{spring}?post={pieces['linkedin_review'].id}", 3, False),
        ("maya", "manager@demo.dev dropped your Facebook post in Back-to-campus: “Uses two banned words and reads "
                 "like a press release.”", f"/campaigns/{campus}?post={pieces['campus_facebook_rejected'].id}", 26,
         False),
        ("maya", "manager@demo.dev assigned you the campaign Back-to-campus", f"/campaigns/{campus}", 20, True),
        ("maya", "approver@demo.dev approved your Linkedin post in Back-to-campus; it's waiting for a Manager's "
                 "sign-off", f"/campaigns/{campus}?post={pieces['campus_linkedin_signoff'].id}", 4, False),
        ("manager", "approver@demo.dev approved the Linkedin post in Back-to-campus. It's ready for your sign-off",
         f"/review?post={pieces['campus_linkedin_signoff'].id}", 4, False),
    ]
    for key, text, link, hours, read in notes:
        db.add(Notification(user_id=users[key].id, text=text, link=link, created_at=ago(hours), read=read))
    # Model calls as the offline model answered them (no keys in the demo), spread over the last days.
    calls = [("vibe", spring, "copilot", 30), ("vibe", spring, "core_message", 70), ("vibe", spring, "draft", 70),
             ("vibe", campaigns["stories"].id, "core_message", 230), ("vibe", campus, "draft", 10),
             ("vibe", campus, "copilot", 9), ("harbor", campaigns["winter"].id, "copilot", 40)]
    for ws, campaign_id, purpose, hours in calls:
        db.add(LLMCall(workspace_id=workspaces[ws].id, campaign_id=campaign_id, purpose=purpose, provider="fake",
                       model="offline", prompt_tokens=420, completion_tokens=95, latency_ms=3, created_at=ago(hours)))
    for key in ("stories_blog_published", "stories_linkedin_published", "stories_bluesky_published"):
        piece = pieces[key]
        db.add(PublishAttempt(piece_id=piece.id, publisher=PUBLISHER, success=True, response=RECORDED,
                              attempted_at=piece.scheduled_at))


def _seed_invites(db: Session, now: datetime, users: dict[str, User], workspaces: dict[str, Workspace]) -> None:
    # Only a token's hash is stored. This one hashes random bytes that are thrown
    # away, so nobody can redeem the demo invite. (Hashing a known string would
    # let anyone who read this file redeem it.)
    digest = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
    db.add(Invite(
        workspace=workspaces["vibe"], email="sam@demo.dev", role="creator", token_hash=digest,
        invited_by=users["manager"], expires_at=now + timedelta(days=settings.invite_days),
        created_at=now - timedelta(hours=12),
    ))


def _seed_events(db: Session, now: datetime, users: dict[str, User], workspaces: dict[str, Workspace]) -> None:
    """Dates Vibe Studio plans around, relative to the seed day; Managers add their own on the calendar."""
    today = now.date()
    for days, title, kind in [(1, "Spring drop teaser", "product_drop"), (5, "Community meetup", "festival"),
                              (9, "Spring collection launch", "product_drop"), (-6, "Team offsite", "internal"),
                              (16, "Founders' day", "holiday"), (24, "Winter sale", "product_drop")]:
        db.add(CalendarEvent(workspace=workspaces["vibe"], date=today + timedelta(days=days), title=title, kind=kind,
                             created_by=users["manager"], created_at=now - timedelta(days=30)))


def _title(body: str, limit: int = 60) -> str:
    """The first line of a post, without a Markdown heading mark, cut at a word."""
    line = body.lstrip("# ").split("\n")[0].strip()
    if len(line) <= limit:
        return line
    cut = line.rfind(" ", 0, limit)
    return line[: cut if cut > 30 else limit].rstrip(",.;:!? ") + "…"


def reset(db: Session) -> None:
    """Delete every row, children first."""
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(table.delete())
    db.commit()
    db.expunge_all()  # forget objects for rows that no longer exist


def main(argv: list[str] | None = None) -> int:
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(prog="python -m app.seed", description=__doc__.split("\n\n")[0])
    parser.add_argument("--reset", action="store_true", help="delete every row first")
    args = parser.parse_args(argv)
    if settings.is_production:
        print("Refusing to seed demo accounts with APP_ENV=production.", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        if args.reset:
            reset(db)
        elif db.scalar(select(User.id).limit(1)) is not None:
            print("The database already has data. Run with --reset to replace it.", file=sys.stderr)
            return 1
        refs = seed(db)
    print(f"Seeded {len(refs.users)} people, {len(refs.campaigns)} campaigns and {len(refs.pieces)} posts. "
          f"Every demo password is {DEMO_PASSWORD}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
