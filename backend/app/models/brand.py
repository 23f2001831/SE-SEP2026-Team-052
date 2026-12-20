"""Brand kits: guidelines, logo and font files, and saved corrections."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, utcnow

if TYPE_CHECKING:
    from app.models.identity import User, Workspace


class BrandKit(CreatedAt, Base):
    """A brand's text guidelines, colours, fonts and logos, owned by a workspace.

    JSON columns are replaced whole (``kit.hashtags = [...]``), never changed in place,
    so SQLAlchemy notices the change.
    """

    __tablename__ = "brand_kits"

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    tone: Mapped[str] = mapped_column(Text, default="")
    cta_style: Mapped[str] = mapped_column(String(120), default="")
    glossary: Mapped[list] = mapped_column(default=list)  # ["term: how to use it", ...]
    banned_words: Mapped[list] = mapped_column(default=list)
    hashtags: Mapped[list] = mapped_column(default=list)
    palette: Mapped[list] = mapped_column(default=list)  # ["#RRGGBB", ...]
    fonts: Mapped[list] = mapped_column(default=list)  # [{"name": "Inter", "usage": "body"}, ...]
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    workspace: Mapped[Workspace] = relationship(back_populates="brand_kits")
    logos: Mapped[list[BrandLogo]] = relationship(
        back_populates="brand_kit", cascade="all, delete-orphan", order_by="BrandLogo.id"
    )
    font_files: Mapped[list[BrandFont]] = relationship(
        back_populates="brand_kit", cascade="all, delete-orphan", order_by="BrandFont.id"
    )
    corrections: Mapped[list[BrandCorrection]] = relationship(
        back_populates="brand_kit", cascade="all, delete-orphan", order_by="BrandCorrection.id"
    )


class BrandLogo(CreatedAt, Base):
    """An uploaded logo file. Logos are reused exactly as uploaded, never generated."""

    __tablename__ = "brand_logos"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_kit_id: Mapped[int] = mapped_column(ForeignKey("brand_kits.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(80))  # e.g. "Primary", "Monochrome"
    filename: Mapped[str] = mapped_column(String(255))  # the name it was uploaded with
    content_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)  # file name inside UPLOAD_DIR

    brand_kit: Mapped[BrandKit] = relationship(back_populates="logos")


class BrandFont(CreatedAt, Base):
    """An uploaded font file, for a brand font that isn't on Google Fonts. Used exactly as uploaded."""

    __tablename__ = "brand_fonts"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_kit_id: Mapped[int] = mapped_column(ForeignKey("brand_kits.id", ondelete="CASCADE"), index=True)
    family: Mapped[str] = mapped_column(String(60))  # the name it's picked by, e.g. "Vibe Display"
    usage: Mapped[str] = mapped_column(String(40), default="")  # "headings", "body", or empty
    filename: Mapped[str] = mapped_column(String(255))  # the name it was uploaded with
    content_type: Mapped[str] = mapped_column(String(32))
    size_bytes: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)  # file name inside UPLOAD_DIR/fonts

    brand_kit: Mapped[BrandKit] = relationship(back_populates="font_files")


class BrandCorrection(CreatedAt, Base):
    """A correction saved for the whole brand, reused in every later generation (US12)."""

    __tablename__ = "brand_corrections"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_kit_id: Mapped[int] = mapped_column(ForeignKey("brand_kits.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(300))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    brand_kit: Mapped[BrandKit] = relationship(back_populates="corrections")
    created_by: Mapped[User | None] = relationship()
