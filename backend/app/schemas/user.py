from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, SecretStr

from app.models.enums import UserRole
from app.schemas.common import InputSchema, ORMResponseSchema, PartialUpdateSchema


class UserBase(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )


class UserCreate(UserBase):
    role: Literal[UserRole.WORKER] = UserRole.WORKER
    password: SecretStr = Field(min_length=12, max_length=128)


class UserUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"name", "email"})

    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: str | None = Field(
        default=None,
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )


class UserResponse(ORMResponseSchema):
    id: UUID
    name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: AwareDatetime
    updated_at: AwareDatetime
