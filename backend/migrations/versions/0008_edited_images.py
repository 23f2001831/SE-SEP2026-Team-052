"""Images saved from the image editor (uploads included) get their own kind: edited.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Allow kind 'edited'. SQLite can't change a check in place, so the table is copied (batch mode)."""
    with op.batch_alter_table("post_images", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_post_images_kind"), type_="check")
        batch_op.create_check_constraint(op.f("ck_post_images_kind"), "kind IN ('ai', 'gradient', 'template', 'edited')")


def downgrade() -> None:
    """Edited images go first, then the old check comes back."""
    op.execute("DELETE FROM post_images WHERE kind = 'edited'")
    with op.batch_alter_table("post_images", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_post_images_kind"), type_="check")
        batch_op.create_check_constraint(op.f("ck_post_images_kind"), "kind IN ('ai', 'gradient', 'template')")
