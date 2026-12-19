"""Campaigns get a main Approver and helping hands (extra Creators and Approvers).

Older campaigns have no Approver; their posts go to the Managers until one is assigned.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-19
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("campaigns", schema=None) as batch_op:
        batch_op.add_column(sa.Column("approver_id", sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f("ix_campaigns_approver_id"), ["approver_id"], unique=False)
        batch_op.create_foreign_key("fk_campaigns_approver_id_users", "users", ["approver_id"], ["id"],
                                    ondelete="SET NULL")

    op.create_table(
        "campaign_helpers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('creator', 'approver')", name="ck_campaign_helpers_role"),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "user_id"),
    )
    op.create_index(op.f("ix_campaign_helpers_campaign_id"), "campaign_helpers", ["campaign_id"], unique=False)
    op.create_index(op.f("ix_campaign_helpers_user_id"), "campaign_helpers", ["user_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_campaign_helpers_user_id"), table_name="campaign_helpers")
    op.drop_index(op.f("ix_campaign_helpers_campaign_id"), table_name="campaign_helpers")
    op.drop_table("campaign_helpers")
    with op.batch_alter_table("campaigns", schema=None) as batch_op:
        batch_op.drop_constraint("fk_campaigns_approver_id_users", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_campaigns_approver_id"))
        batch_op.drop_column("approver_id")
