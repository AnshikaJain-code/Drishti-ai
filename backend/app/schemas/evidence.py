from uuid import UUID

from pydantic import AwareDatetime, Field

from app.models.enums import EvidenceType
from app.schemas.common import (
    InputSchema,
    JsonObject,
    ORMResponseSchema,
    PartialUpdateSchema,
)


class EvidenceBase(InputSchema):
    task_id: UUID
    evidence_type: EvidenceType
    file_path: str = Field(
        min_length=1,
        max_length=2048,
        description="Opaque storage reference; upload binary content separately.",
    )
    original_filename: str | None = Field(default=None, max_length=1024)
    mime_type: str | None = Field(default=None, max_length=255)
    captured_at: AwareDatetime | None = None
    evidence_metadata: JsonObject = Field(default_factory=dict)


class EvidenceCreate(EvidenceBase):
    pass


class EvidenceUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"evidence_metadata", "evidence_type"})

    evidence_type: EvidenceType | None = None
    original_filename: str | None = Field(default=None, max_length=1024)
    mime_type: str | None = Field(default=None, max_length=255)
    captured_at: AwareDatetime | None = None
    evidence_metadata: JsonObject | None = None


class EvidenceResponse(ORMResponseSchema):
    id: UUID
    task_id: UUID
    evidence_type: EvidenceType
    original_filename: str | None
    mime_type: str | None
    captured_at: AwareDatetime | None
    evidence_metadata: JsonObject
    created_at: AwareDatetime
