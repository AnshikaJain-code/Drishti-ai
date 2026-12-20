from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, JsonValue

from app.models.enums import EvidenceType, FindingStatus, FindingType
from app.schemas.common import JsonObject


class EvidenceGraphEvidenceNode(BaseModel):
    node_type: Literal["evidence"] = "evidence"
    id: UUID
    evidence_type: EvidenceType
    mime_type: str | None
    captured_at: AwareDatetime | None
    created_at: AwareDatetime


class EvidenceGraphObservationNode(BaseModel):
    node_type: Literal["observation"] = "observation"
    id: UUID
    observation_type: str
    extracted_value: JsonValue
    confidence: float | None
    extraction_source: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class EvidenceGraphFindingNode(BaseModel):
    node_type: Literal["validation_finding"] = "validation_finding"
    id: UUID
    finding_type: FindingType
    status: FindingStatus
    rule_id: UUID | None
    details: JsonObject
    created_at: AwareDatetime
    updated_at: AwareDatetime


class EvidenceObservationGraphEdge(BaseModel):
    id: UUID
    source_evidence_id: UUID
    target_observation_id: UUID
    relationship_type: str
    relationship_metadata: JsonObject
    created_at: AwareDatetime


class FindingObservationGraphEdge(BaseModel):
    id: UUID
    source_finding_id: UUID
    target_observation_id: UUID
    relationship_type: str
    relationship_metadata: JsonObject
    created_at: AwareDatetime


class TaskEvidenceGraphResponse(BaseModel):
    task_id: UUID
    evidence: list[EvidenceGraphEvidenceNode]
    observations: list[EvidenceGraphObservationNode]
    findings: list[EvidenceGraphFindingNode]
    evidence_observation_edges: list[EvidenceObservationGraphEdge]
    finding_observation_edges: list[FindingObservationGraphEdge]
