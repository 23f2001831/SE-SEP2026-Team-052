"""Post images: every image made for a post, the image critic's verdict on it, and the one the post uses.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('post_images',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('piece_id', sa.Integer(), nullable=False),
    sa.Column('number', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('prompt', sa.Text(), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('model', sa.String(length=120), nullable=False),
    sa.Column('spec', sa.JSON(), nullable=True),
    sa.Column('critique', sa.JSON(), nullable=True),
    sa.Column('content_type', sa.String(length=64), nullable=False),
    sa.Column('size_bytes', sa.Integer(), nullable=False),
    sa.Column('storage_key', sa.String(length=255), nullable=False),
    sa.Column('created_by_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("kind IN ('ai', 'gradient', 'template')", name=op.f('ck_post_images_kind')),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], name=op.f('fk_post_images_created_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['piece_id'], ['content_pieces.id'], name=op.f('fk_post_images_piece_id_content_pieces'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_post_images')),
    sa.UniqueConstraint('piece_id', 'number', name='uq_post_images_piece_number'),
    sa.UniqueConstraint('storage_key', name=op.f('uq_post_images_storage_key'))
    )
    with op.batch_alter_table('post_images', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_post_images_piece_id'), ['piece_id'], unique=False)
    with op.batch_alter_table('content_pieces', schema=None) as batch_op:
        batch_op.add_column(sa.Column('current_image_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_content_pieces_current_image_id_post_images'), 'post_images',
                                    ['current_image_id'], ['id'], ondelete='SET NULL', use_alter=True)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('content_pieces', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_content_pieces_current_image_id_post_images'), type_='foreignkey')
        batch_op.drop_column('current_image_id')
    with op.batch_alter_table('post_images', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_post_images_piece_id'))
    op.drop_table('post_images')
