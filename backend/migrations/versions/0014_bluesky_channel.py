"""Bluesky becomes a channel of its own: a campaign can have a Bluesky post, written for its 300 characters.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-20
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0014"
down_revision: Union[str, Sequence[str], None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BEFORE = ("blog", "linkedin", "instagram", "facebook")
AFTER = (*BEFORE, "bluesky")


def _channel_check(channels: tuple[str, ...]) -> str:
    return "channel IN (" + ", ".join(f"'{c}'" for c in channels) + ")"


def upgrade() -> None:
    """Allow 'bluesky' as a post's channel."""
    with op.batch_alter_table("content_pieces", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_content_pieces_channel"), type_="check")
        batch_op.create_check_constraint(op.f("ck_content_pieces_channel"), _channel_check(AFTER))


def downgrade() -> None:
    """Bluesky posts and everything of theirs go first, then four channels again.

    Each table is cleared by name: migrations run with SQLite's foreign keys off, so nothing cascades."""
    bluesky = "(SELECT id FROM content_pieces WHERE channel = 'bluesky')"
    for table in ("review_comments", "agent_steps", "publish_attempts", "post_images", "content_versions"):
        op.execute(f"DELETE FROM {table} WHERE piece_id IN {bluesky}")
    op.execute(f"UPDATE audit_log SET piece_id = NULL WHERE piece_id IN {bluesky}")
    op.execute("DELETE FROM content_pieces WHERE channel = 'bluesky'")
    with op.batch_alter_table("content_pieces", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_content_pieces_channel"), type_="check")
        batch_op.create_check_constraint(op.f("ck_content_pieces_channel"), _channel_check(BEFORE))
