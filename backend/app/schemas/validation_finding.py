from uuid import UUID

from pydantic import AwareDatetime, Field

from app.models.enums import FindingStatus, FindingType
from app.schemas.common import (
    InputSchema,
    JsonObject,
    ORMResponseSchema,
    PartialUpdateSchema,
)


class ValidationFindingBase(InputSchema):
    task_id: UUID
    rule_id: UUID | None = None
    finding_type: FindingType
    details: JsonObject = Field(default_factory=dict)
    status: FindingStatus = FindingStatus.OPEN


class ValidationFindingCreate(ValidationFindingBase):
    pass


class ValidationFindingUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"details", "finding_type", "status"})

    finding_type: FindingType | None = None
    details: JsonObject | None = None
    status: FindingStatus | None = None


class ValidationFindingResponse(ORMResponseSchema):
    id: UUID
    task_id: UUID
    rule_id: UUID | None
    finding_type: FindingType
    details: JsonObject
    status: FindingStatus
    created_at: AwareDatetime
    updated_at: AwareDatetime
