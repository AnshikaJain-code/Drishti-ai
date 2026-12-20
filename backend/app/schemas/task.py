from uuid import UUID

from pydantic import AwareDatetime, Field

from app.models.enums import TaskStatus
from app.schemas.common import InputSchema, ORMResponseSchema, PartialUpdateSchema


class TaskBase(InputSchema):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    assigned_worker_id: UUID | None = None
    protocol_id: UUID


class TaskCreate(TaskBase):
    pass


class TaskUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"title", "protocol_id", "status"})

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    assigned_worker_id: UUID | None = None
    protocol_id: UUID | None = None
    status: TaskStatus | None = None


class TaskResponse(ORMResponseSchema):
    id: UUID
    title: str
    description: str | None
    assigned_worker_id: UUID | None
    protocol_id: UUID
    status: TaskStatus
    created_at: AwareDatetime
    updated_at: AwareDatetime
