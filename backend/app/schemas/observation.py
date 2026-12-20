from uuid import UUID

from pydantic import AwareDatetime, Field, JsonValue

from app.schemas.common import InputSchema, ORMResponseSchema, PartialUpdateSchema


class ObservationBase(InputSchema):
    task_id: UUID
    evidence_id: UUID | None = None
    observation_type: str = Field(min_length=1, max_length=255)
    extracted_value: JsonValue
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    extraction_source: str | None = Field(default=None, max_length=255)


class ObservationCreate(ObservationBase):
    pass


class ObservationUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"extracted_value", "observation_type"})

    observation_type: str | None = Field(default=None, min_length=1, max_length=255)
    extracted_value: JsonValue | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    extraction_source: str | None = Field(default=None, max_length=255)


class ObservationResponse(ORMResponseSchema):
    id: UUID
    task_id: UUID
    evidence_id: UUID | None
    observation_type: str
    extracted_value: JsonValue
    confidence: float | None
    extraction_source: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
