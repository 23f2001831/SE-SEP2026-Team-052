from datetime import datetime
from typing import Literal

from .types import UTCDatetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["creator", "reviewer", "admin"]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    role: Role = "creator"


class LoginIn(BaseModel):
    email: str | None = None
    username: str | None = None
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    role: str
    created_at: UTCDatetime


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class RefreshIn(BaseModel):
    refresh_token: str


class AccessOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
