from uuid import UUID

from pydantic import AwareDatetime, Field

from app.schemas.common import (
    InputSchema,
    JsonObject,
    ORMResponseSchema,
    PartialUpdateSchema,
)


class TaskProtocolBase(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    version: str = Field(min_length=1, max_length=100)
    description: str | None = None
    source_reference: str | None = Field(default=None, max_length=1000)
    protocol_data: JsonObject = Field(default_factory=dict)


class TaskProtocolCreate(TaskProtocolBase):
    pass


class TaskProtocolUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"is_active"})

    is_active: bool | None = None


class TaskProtocolResponse(ORMResponseSchema):
    id: UUID
    name: str
    version: str
    description: str | None
    source_reference: str | None
    protocol_data: JsonObject
    is_active: bool
    created_at: AwareDatetime
    updated_at: AwareDatetime
