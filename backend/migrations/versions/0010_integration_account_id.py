"""Integrations remember which page or account to post as (a LinkedIn organization or a Facebook Page).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("workspace_integrations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("account_id", sa.String(length=120), nullable=False, server_default=""))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("workspace_integrations", schema=None) as batch_op:
        batch_op.drop_column("account_id")
