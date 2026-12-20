from uuid import UUID

from pydantic import AwareDatetime, Field

from app.schemas.common import InputSchema, JsonObject, ORMResponseSchema


class ValidationFindingObservationBase(InputSchema):
    task_id: UUID
    finding_id: UUID
    observation_id: UUID
    relationship_type: str = Field(
        default="supports",
        min_length=1,
        max_length=255,
    )
    relationship_metadata: JsonObject = Field(default_factory=dict)


class ValidationFindingObservationCreate(ValidationFindingObservationBase):
    pass


class ValidationFindingObservationResponse(ORMResponseSchema):
    id: UUID
    task_id: UUID
    finding_id: UUID
    observation_id: UUID
    relationship_type: str
    relationship_metadata: JsonObject
    created_at: AwareDatetime
