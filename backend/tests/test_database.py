"""The schema: migrations, constraints, cascades and the demo seed."""

from __future__ import annotations

from datetime import timedelta

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR
from app.core.passwords import verify_password
from app.db import make_engine
from app.models import (
    AuditLog,
    Base,
    BrandKit,
    Campaign,
    ChatMessage,
    ContentPiece,
    ContentVersion,
    Membership,
    ReviewComment,
    User,
    Workspace,
    utcnow,
)
from app.seed import DEMO_PASSWORD, reset, seed

pytestmark = pytest.mark.api("database schema and seed")


def _alembic(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["database_url"] = url
    config.attributes["configure_logger"] = False
    return config


def test_migration_matches_the_models(tmp_path):
    """alembic upgrade head builds exactly the tables the models describe, and downgrade removes them."""
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    command.upgrade(_alembic(url), "head")
    engine = make_engine(url)
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []
    command.downgrade(_alembic(url), "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()


def test_migrations_keep_existing_content_on_sqlite(tmp_path):
    """Rebuilding a table on SQLite (batch mode) must not cascade-delete the rows that point at it.

    0003 rebuilds content_pieces; with foreign keys on, dropping the old table used to delete every
    version and review comment and blank each post's current version.
    """
    url = f"sqlite:///{tmp_path / 'upgraded.db'}"
    command.upgrade(_alembic(url), "head")
    engine = make_engine(url)
    with Session(engine) as db:
        seed(db)

    def counts():
        with Session(engine) as db:
            # Bluesky posts are left out: going below 0014 deletes them on purpose (no Bluesky channel before it)
            older = select(ContentPiece.id).where(ContentPiece.channel != "bluesky")
            return (db.scalar(select(func.count(ContentVersion.id)).where(ContentVersion.piece_id.in_(older))),
                    db.scalar(select(func.count(ReviewComment.id)).where(ReviewComment.piece_id.in_(older))),
                    db.scalar(select(func.count(ContentPiece.id)).where(ContentPiece.current_version_id.is_not(None),
                                                                         ContentPiece.id.in_(older))))

    before = counts()
    assert all(before)
    command.downgrade(_alembic(url), "0002")
    command.upgrade(_alembic(url), "head")
    assert counts() == before
    engine.dispose()


def test_one_membership_per_user_and_workspace(db):
    """Adding a second membership for the same user and workspace is rejected by the database."""
    workspace = Workspace(name="Acme")
    user = User(email="a@acme.dev", name="A", hashed_password="x")
    db.add_all([workspace, user, Membership(user=user, workspace=workspace, role="creator")])
    db.commit()
    db.add(Membership(user=user, workspace=workspace, role="manager"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_unknown_role_is_rejected(db):
    """A membership role outside manager, approver and creator is rejected by the database."""
    workspace = Workspace(name="Acme")
    user = User(email="a@acme.dev", name="A", hashed_password="x")
    db.add_all([workspace, user, Membership(user=user, workspace=workspace, role="owner")])
    with pytest.raises(IntegrityError):
        db.commit()


def test_version_numbers_are_unique_per_piece(db, refs):
    """A second version 1 for the same piece is rejected, so versions can't be overwritten."""
    db.add(ContentVersion(piece_id=refs.pieces["blog_draft"], number=1, body="again"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_a_campaign_removes_its_content_but_keeps_the_audit_log(db, refs):
    """Deleting a campaign deletes its posts, versions, comments and chat; its audit rows stay with the link cleared."""
    campaign = db.get(Campaign, refs.campaigns["spring"])
    audit_before = db.scalar(select(func.count(AuditLog.id)).where(AuditLog.campaign_id == campaign.id))
    assert audit_before > 0
    db.delete(campaign)
    db.commit()
    for model in (ContentPiece, ChatMessage):
        assert db.scalar(select(func.count(model.id)).where(model.campaign_id == refs.campaigns["spring"])) == 0
    assert db.scalar(select(func.count(ReviewComment.id))) == 0
    assert db.scalar(select(func.count(AuditLog.id)).where(AuditLog.campaign_id.is_(None))) >= audit_before


def test_timestamps_come_back_in_utc(db, refs):
    """Timestamps read from the database are timezone-aware UTC."""
    piece = db.get(ContentPiece, refs.pieces["linkedin_review"])
    assert piece.created_at.utcoffset() == timedelta(0)
    assert piece.submitted_at < utcnow()


def test_seed_builds_the_demo_world(db, refs):
    """The seed makes 3 workspaces, 8 people, 3 brand kits, 4 campaigns and 14 posts (3 on Bluesky), each with a current version."""
    assert len(refs.workspaces) == 3 and len(refs.users) == 8
    assert db.scalar(select(func.count(BrandKit.id))) == 3
    assert db.scalar(select(func.count(Campaign.id))) == 4
    pieces = db.scalars(select(ContentPiece)).all()
    assert len(pieces) == 14 and sum(p.channel == "bluesky" for p in pieces) == 3
    assert all(p.current_version is not None and p.current_version == p.versions[-1] for p in pieces)
    platform = db.get(User, refs.users["platform"])
    assert platform.is_platform_admin and platform.memberships == []


def test_seed_passwords_are_hashed(db, refs):
    """Demo passwords are stored as Argon2 hashes that verify, never as plain text."""
    user = db.get(User, refs.users["creator"])
    assert user.hashed_password.startswith("$argon2id$")
    assert DEMO_PASSWORD not in user.hashed_password
    assert verify_password(DEMO_PASSWORD, user.hashed_password)
    assert not verify_password("wrong", user.hashed_password)


def test_seed_decisions_point_at_the_decided_version(db, refs):
    """Every seeded review decision in the audit log records the exact version that was decided."""
    verbs = ["approved", "signed off", "rejected", "requested changes on"]
    decisions = db.scalars(select(AuditLog).where(AuditLog.verb.in_(verbs))).all()
    assert len(decisions) == 13
    for row in decisions:
        version = db.get(ContentVersion, row.version_id)
        assert version.piece_id == row.piece_id and row.comment


def test_reset_empties_every_table(db, refs):
    """reset() removes every row, and the seed can run again afterwards."""
    reset(db)
    for table in Base.metadata.sorted_tables:
        assert db.execute(select(func.count()).select_from(table)).scalar() == 0
    assert seed(db).users["creator"]
