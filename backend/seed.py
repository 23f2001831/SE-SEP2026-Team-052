"""Seed demo users, brand kit, and demo content for local testing.

Usage (from backend/):  python seed.py
Idempotent: updates existing users to password '123456' and ensures demo data.
"""

import asyncio
from datetime import datetime, timezone, timedelta

from sqlalchemy import select

from app.core.security import hash_password
from app.db import SessionLocal, engine
from app.models import Base
from app.models.brand_kit import BrandKit
from app.models.campaign import Campaign
from app.models.content import ContentPiece, ContentVersion
from app.models.user import User

SEED_PASSWORD = "123456"

SEED_USERS = [
    # Full email formats
    ("rishav+admin@demo.dev", "admin"),
    ("rishav+creator@demo.dev", "creator"),
    ("rishav+reviewer@demo.dev", "reviewer"),
    # Short username formats for testing
    ("rishav+admin", "admin"),
    ("rishav+creator", "creator"),
    ("rishav+reviewer", "reviewer"),
    # General demo users
    ("admin@demo.dev", "admin"),
    ("creator@demo.dev", "creator"),
    ("reviewer@demo.dev", "reviewer"),
    ("rishav@gmail.com", "creator"),
]


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        users: dict[str, User] = {}
        for email, role in SEED_USERS:
            user = (
                await db.execute(select(User).where(User.email == email))
            ).scalar_one_or_none()
            if user is None:
                user = User(
                    email=email,
                    hashed_password=hash_password(SEED_PASSWORD),
                    role=role,
                )
                db.add(user)
                await db.flush()
                print(f"Created {role:<8} {email}")
            else:
                user.hashed_password = hash_password(SEED_PASSWORD)
                user.role = role
                print(f"Updated password for {role:<8} {email}")
            users[email] = user

        kit = (
            await db.execute(select(BrandKit).where(BrandKit.name == "Demo — Playful"))
        ).scalar_one_or_none()
        admin_user = users["rishav+admin@demo.dev"]
        if kit is None:
            kit = BrandKit(
                name="Demo — Playful",
                tone="Upbeat, clear, a little cheeky. Short sentences.",
                banned_words=["synergy", "leverage", "paradigm"],
                glossary={"SE Studio": "Multi-channel content platform"},
                hashtags=["#buildinpublic", "#launchday", "#creators"],
                cta_style="One punchy imperative",
                created_by=admin_user.id,
            )
            db.add(kit)
            await db.flush()
            print("Created brand kit 'Demo — Playful'")

        # Seed sample campaign & content pieces if SE Studio Launch does not exist
        existing_campaign = (
            await db.execute(select(Campaign).where(Campaign.title == "SE Studio Launch"))
        ).scalar_one_or_none()

        creator_user = users["rishav+creator@demo.dev"]

        if existing_campaign is None:
            campaign = Campaign(
                title="SE Studio Launch",
                brief="Launching SE Studio v2 with multi-channel generation, calendar scheduling, and teammate review.",
                objectives="Drive early signups and gather user feedback",
                channels=["linkedin", "blog", "instagram", "facebook"],
                brand_kit_id=kit.id if kit else None,
                owner_id=creator_user.id,
            )
            db.add(campaign)
            await db.flush()

            # Piece 1: in_review (for reviewer to inspect)
            piece_review = ContentPiece(
                campaign_id=campaign.id,
                channel="linkedin",
                status="in_review",
            )
            db.add(piece_review)
            await db.flush()
            v1_review = ContentVersion(
                piece_id=piece_review.id,
                version_number=1,
                body=(
                    "🚀 Excited to introduce SE Studio!\n\n"
                    "Say goodbye to manual copy pasting across tabs. "
                    "Draft once with real AI models, get feedback from your team, and schedule everywhere.\n\n"
                    "👉 Check it out today: https://sestudio.dev\n\n#buildinpublic #creators"
                ),
                created_by=creator_user.id,
            )
            db.add(v1_review)
            await db.flush()
            piece_review.current_version_id = v1_review.id

            # Piece 2: approved & ready to schedule
            piece_approved = ContentPiece(
                campaign_id=campaign.id,
                channel="blog",
                status="approved",
            )
            db.add(piece_approved)
            await db.flush()
            v1_approved = ContentVersion(
                piece_id=piece_approved.id,
                version_number=1,
                body=(
                    "# Behind the Scenes: Building SE Studio\n\n"
                    "Creating content for multiple channels used to be fragmented. "
                    "We built SE Studio to streamline ideation, teammate review, and multi-channel publication."
                ),
                created_by=creator_user.id,
            )
            db.add(v1_approved)
            await db.flush()
            piece_approved.current_version_id = v1_approved.id

            # Piece 3: scheduled on calendar
            now_utc = datetime.now(timezone.utc)
            scheduled_time = now_utc + timedelta(days=2, hours=3)
            piece_scheduled = ContentPiece(
                campaign_id=campaign.id,
                channel="instagram",
                status="scheduled",
                scheduled_at=scheduled_time,
            )
            db.add(piece_scheduled)
            await db.flush()
            v1_scheduled = ContentVersion(
                piece_id=piece_scheduled.id,
                version_number=1,
                body="SE Studio is officially live! Link in bio ✨ #launchday #creators",
                created_by=creator_user.id,
            )
            db.add(v1_scheduled)
            await db.flush()
            piece_scheduled.current_version_id = v1_scheduled.id

            # Piece 4: draft
            piece_draft = ContentPiece(
                campaign_id=campaign.id,
                channel="facebook",
                status="draft",
            )
            db.add(piece_draft)
            await db.flush()
            v1_draft = ContentVersion(
                piece_id=piece_draft.id,
                version_number=1,
                body="Big news: We just dropped SE Studio! Give it a spin today.",
                created_by=creator_user.id,
            )
            db.add(v1_draft)
            await db.flush()
            piece_draft.current_version_id = v1_draft.id

            print("Created sample launch campaign with posts across draft, in_review, approved, and scheduled.")

        await db.commit()

    await engine.dispose()
    print(f"\nSeeding complete! Testing password for all accounts: {SEED_PASSWORD}")
    print("Demo accounts: rishav+admin, rishav+creator, rishav+reviewer (or @demo.dev)")


if __name__ == "__main__":
    asyncio.run(main())
