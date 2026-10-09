from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow
from .user import new_id


def default_context() -> dict:
    return {"summary": "", "pinned_facts": [], "turns": []}


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(255))
    brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    objectives: Mapped[str | None] = mapped_column(Text, nullable=True)
    channels: Mapped[Any] = mapped_column(JSON, default=list)
    brand_kit_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("brand_kits.id"), nullable=True
    )
    context: Mapped[Any] = mapped_column(JSON, default=default_context)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
