"""Initial schema: users, brand kits, campaigns, content, review, audit, llm.

Revision ID: 0001_initial
Revises:
Create Date: 2026-10-10
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False, index=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="creator"),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "brand_kits",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("tone", sa.Text, nullable=True),
        sa.Column("banned_words", sa.JSON, nullable=False),
        sa.Column("glossary", sa.JSON, nullable=False),
        sa.Column("hashtags", sa.JSON, nullable=True),
        sa.Column("cta_style", sa.Text, nullable=True),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "campaigns",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("brief", sa.Text, nullable=True),
        sa.Column("objectives", sa.Text, nullable=True),
        sa.Column("channels", sa.JSON, nullable=False),
        sa.Column("brand_kit_id", sa.String(36), sa.ForeignKey("brand_kits.id"), nullable=True),
        sa.Column("context", sa.JSON, nullable=False),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("campaigns.id"), nullable=False, index=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "content_pieces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("campaigns.id"), nullable=False, index=True),
        sa.Column("channel", sa.String(50), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="draft", index=True),
        sa.Column("current_version_id", sa.String(36), nullable=True),
        sa.Column("scheduled_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "content_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("piece_id", sa.String(36), sa.ForeignKey("content_pieces.id"), nullable=False, index=True),
        sa.Column("version_number", sa.Integer, nullable=False, server_default="1"),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("core_message", sa.JSON, nullable=True),
        sa.Column("grounding", sa.JSON, nullable=True),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "review_comments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("piece_id", sa.String(36), sa.ForeignKey("content_pieces.id"), nullable=False, index=True),
        sa.Column("author_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("piece_id", sa.String(36), sa.ForeignKey("content_pieces.id"), nullable=True, index=True),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("campaigns.id"), nullable=True, index=True),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("from_status", sa.String(30), nullable=True),
        sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "publish_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("piece_id", sa.String(36), sa.ForeignKey("content_pieces.id"), nullable=False, index=True),
        sa.Column("publisher", sa.String(50), nullable=False),
        sa.Column("success", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("response", sa.Text, nullable=True),
        sa.Column("attempted_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "llm_calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("model", sa.String(255), nullable=False),
        sa.Column("tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer, nullable=False, server_default="0"),
        sa.Column("fallback_used", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("campaign_id", sa.String(36), sa.ForeignKey("campaigns.id"), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )


def downgrade() -> None:
    for table in (
        "llm_calls",
        "publish_attempts",
        "audit_log",
        "review_comments",
        "content_versions",
        "content_pieces",
        "chat_messages",
        "campaigns",
        "brand_kits",
        "users",
    ):
        op.drop_table(table)
