from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow
from .user import new_id


class BrandKit(Base):
    __tablename__ = "brand_kits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255))
    tone: Mapped[str | None] = mapped_column(Text, nullable=True)
    banned_words: Mapped[Any] = mapped_column(JSON, default=list)
    glossary: Mapped[Any] = mapped_column(JSON, default=dict)
    hashtags: Mapped[Any | None] = mapped_column(JSON, nullable=True, default=list)
    cta_style: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
