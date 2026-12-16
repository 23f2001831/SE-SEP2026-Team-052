"""Post images, multi-platform publish targets and workspace social integrations.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("content_pieces", schema=None) as batch_op:
        batch_op.add_column(sa.Column("image_key", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("publish_targets", sa.JSON(), nullable=True))

    op.create_table(
        "workspace_integrations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("handle", sa.String(length=80), nullable=False),
        sa.Column("endpoint_url", sa.String(length=500), nullable=False),
        sa.Column("api_key", sa.String(length=500), nullable=False),
        sa.Column("connected", sa.Boolean(), nullable=False),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=300), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_workspace_integrations_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspace_integrations")),
        sa.UniqueConstraint("workspace_id", "platform", name="uq_workspace_integrations_ws_platform"),
    )
    with op.batch_alter_table("workspace_integrations", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_workspace_integrations_workspace_id"), ["workspace_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("workspace_integrations", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_workspace_integrations_workspace_id"))
    op.drop_table("workspace_integrations")

    with op.batch_alter_table("content_pieces", schema=None) as batch_op:
        batch_op.drop_column("publish_targets")
        batch_op.drop_column("image_key")
