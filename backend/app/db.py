from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.asyncio import AsyncSession

from .core.config import settings
from .models.base import Base  # noqa: F401  (ensures Base import path is stable)

engine = create_async_engine(settings.DATABASE_URL, future=True)

SessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)
