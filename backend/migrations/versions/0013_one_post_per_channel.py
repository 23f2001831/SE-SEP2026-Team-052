"""Posts no longer keep generated options: the AI writes one post per channel, and each post is a version.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-19
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0013"
down_revision: Union[str, Sequence[str], None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("content_pieces", schema=None) as batch_op:
        batch_op.drop_column("selected_option")
        batch_op.drop_column("options")


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("content_pieces", schema=None) as batch_op:
        batch_op.add_column(sa.Column("options", sa.JSON(), nullable=False, server_default="[]"))
        batch_op.add_column(sa.Column("selected_option", sa.Integer(), nullable=True))
