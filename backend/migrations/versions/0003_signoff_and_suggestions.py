"""Manager sign-off after review, notes for the Creator, and suggested edits on review comments.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BEFORE = ('draft', 'in_review', 'changes_requested', 'rejected', 'approved', 'scheduled', 'published', 'failed')
AFTER = ('draft', 'in_review', 'awaiting_signoff', 'changes_requested', 'rejected', 'approved', 'scheduled',
         'published', 'failed')


def _status_check(values: tuple[str, ...]) -> str:
    return "status IN (" + ", ".join(f"'{v}'" for v in values) + ")"


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('campaigns', schema=None) as batch_op:
        batch_op.add_column(sa.Column('notes', sa.Text(), nullable=False, server_default=''))

    with op.batch_alter_table('review_comments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('suggestion', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('applied_in', sa.Integer(), nullable=True))

    with op.batch_alter_table('content_pieces', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_content_pieces_status'), type_='check')
        batch_op.create_check_constraint(op.f('ck_content_pieces_status'), _status_check(AFTER))


def downgrade() -> None:
    """Downgrade schema."""
    # Posts waiting for sign-off go back to review, the closest state the old schema has.
    op.execute("UPDATE content_pieces SET status = 'in_review' WHERE status = 'awaiting_signoff'")
    with op.batch_alter_table('content_pieces', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_content_pieces_status'), type_='check')
        batch_op.create_check_constraint(op.f('ck_content_pieces_status'), _status_check(BEFORE))

    with op.batch_alter_table('review_comments', schema=None) as batch_op:
        batch_op.drop_column('applied_in')
        batch_op.drop_column('suggestion')

    with op.batch_alter_table('campaigns', schema=None) as batch_op:
        batch_op.drop_column('notes')
