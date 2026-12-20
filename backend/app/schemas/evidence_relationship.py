from uuid import UUID

from pydantic import AwareDatetime, Field

from app.schemas.common import (
    InputSchema,
    JsonObject,
    ORMResponseSchema,
    PartialUpdateSchema,
)


class EvidenceRelationshipBase(InputSchema):
    source_evidence_id: UUID
    target_observation_id: UUID
    relationship_type: str = Field(min_length=1, max_length=255)
    relationship_metadata: JsonObject = Field(default_factory=dict)


class EvidenceRelationshipCreate(EvidenceRelationshipBase):
    pass


class EvidenceRelationshipUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset(
        {"relationship_metadata", "relationship_type"}
    )

    relationship_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    relationship_metadata: JsonObject | None = None


class EvidenceRelationshipResponse(ORMResponseSchema):
    id: UUID
    source_evidence_id: UUID
    target_observation_id: UUID
    relationship_type: str
    relationship_metadata: JsonObject
    created_at: AwareDatetime
