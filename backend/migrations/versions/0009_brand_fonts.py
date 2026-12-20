"""Brand kits can keep their own font files.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "brand_fonts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("brand_kit_id", sa.Integer(), nullable=False),
        sa.Column("family", sa.String(length=60), nullable=False),
        sa.Column("usage", sa.String(length=40), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["brand_kit_id"], ["brand_kits.id"],
                                name=op.f("fk_brand_fonts_brand_kit_id_brand_kits"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_brand_fonts")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_brand_fonts_storage_key")),
    )
    with op.batch_alter_table("brand_fonts", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_brand_fonts_brand_kit_id"), ["brand_kit_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("brand_fonts", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_brand_fonts_brand_kit_id"))
    op.drop_table("brand_fonts")
