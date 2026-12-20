import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, NAMESPACE_URL, uuid5

from sqlalchemy.orm import Session

from app.models.evidence import Evidence
from app.models.evidence_relationship import EvidenceRelationship
from app.models.observation import Observation
from app.models.validation_finding import ValidationFinding
from app.models.validation_finding_observation import (
    ValidationFindingObservation,
)
from app.schemas.evidence_graph import (
    EvidenceGraphEvidenceNode,
    EvidenceGraphFindingNode,
    EvidenceGraphObservationNode,
    EvidenceObservationGraphEdge,
    FindingObservationGraphEdge,
    TaskEvidenceGraphResponse,
)

_PRIVATE_KEY_NAMES = {
    "credential",
    "credentials",
    "secret",
    "secrets",
    "connectionstring",
    "connection",
    "authorization",
    "auth",
    "password",
    "token",
    "tokens",
    "path",
    "filepath",
    "reference",
    "references",
    "ref",
    "refs",
}
_OMIT = object()
_DIRECT_EDGE_TYPE = "direct_evidence_association"
_STORAGE_SCHEMES = {"az", "file", "gs", "s3", "s3a", "s3n"}
_CREDENTIAL_QUERY_NAMES = {
    "access_key",
    "access_token",
    "awsaccesskeyid",
    "api_key",
    "auth",
    "credential",
    "key",
    "password",
    "secret",
    "sig",
    "signature",
    "token",
    "x-amz-credential",
    "x-amz-signature",
    "x-amz-security-token",
    "x-goog-credential",
    "x-goog-signature",
}


def _is_private_key(key: str) -> bool:
    tokens = set(
        re.findall(
            r"[a-z0-9]+",
            re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", key).lower(),
        )
    )
    if tokens & _PRIVATE_KEY_NAMES:
        return True
    if "api" in tokens and "key" in tokens:
        return True
    if "key" in tokens and tokens & {"access", "aws", "private", "s3"}:
        return True
    if tokens & {"evidence", "file", "storage"} and tokens & {
        "key",
        "ref",
        "reference",
        "uri",
        "url",
    }:
        return True
    if tokens & {"blob", "bucket", "object"} and tokens & {
        "id",
        "key",
        "ref",
        "reference",
    }:
        return True
    return False


def _is_absolute_path(value: str) -> bool:
    candidate = value.strip()
    parsed = urlsplit(candidate)
    if parsed.scheme.lower() in _STORAGE_SCHEMES:
        return True
    if parsed.scheme.lower() in {"http", "https"}:
        hostname = (parsed.hostname or "").lower()
        if (
            "storage.googleapis.com" in hostname
            or "blob.core.windows.net" in hostname
            or ".s3." in hostname
            or any(
                name.casefold() in _CREDENTIAL_QUERY_NAMES
                for name, _ in parse_qsl(parsed.query)
            )
        ):
            return True
    return (
        candidate.lower().startswith("file://")
        or bool(
            re.fullmatch(
                r"[0-9a-f]{32}\.(?:jpg|jpeg|png|mp3|wav|mp4|pdf)",
                candidate,
                re.IGNORECASE,
            )
        )
        or PurePosixPath(candidate).is_absolute()
        or PureWindowsPath(candidate).is_absolute()
        or (
            not parsed.scheme
            and ("/" in candidate or "\\" in candidate)
            and bool(
                re.search(
                    r"(?:^|[\\/])[^\\/]+\.[a-z0-9]{1,12}$",
                    candidate,
                    re.IGNORECASE,
                )
            )
        )
    )


def _sanitize_json(value: Any) -> Any:
    if isinstance(value, dict):
        sanitized = {}
        for key, child in value.items():
            if not isinstance(key, str) or _is_private_key(key):
                continue
            safe_child = _sanitize_json(child)
            if safe_child is not _OMIT:
                sanitized[key] = safe_child
        return sanitized
    if isinstance(value, list):
        return [
            safe_child
            for child in value
            if (safe_child := _sanitize_json(child)) is not _OMIT
        ]
    if isinstance(value, str) and _is_absolute_path(value):
        return _OMIT
    return value


def _safe_object(value: dict[str, Any]) -> dict[str, Any]:
    sanitized = _sanitize_json(value)
    return sanitized if isinstance(sanitized, dict) else {}


def _safe_json_value(value: Any) -> Any:
    sanitized = _sanitize_json(value)
    return None if sanitized is _OMIT else sanitized


def _safe_text(value: str | None, fallback: str | None = None) -> str | None:
    if value is None:
        return None
    sanitized = _sanitize_json(value)
    if sanitized is _OMIT or not isinstance(sanitized, str):
        return fallback
    return sanitized


def get_task_evidence_graph(
    db: Session,
    task_id: UUID,
) -> TaskEvidenceGraphResponse:
    evidence_records = (
        db.query(Evidence)
        .filter(Evidence.task_id == task_id)
        .order_by(Evidence.id)
        .all()
    )
    observation_records = (
        db.query(Observation)
        .filter(Observation.task_id == task_id)
        .order_by(Observation.id)
        .all()
    )
    finding_records = (
        db.query(ValidationFinding)
        .filter(ValidationFinding.task_id == task_id)
        .order_by(ValidationFinding.id)
        .all()
    )
    relationship_records = (
        db.query(EvidenceRelationship)
        .join(
            Evidence,
            EvidenceRelationship.source_evidence_id == Evidence.id,
        )
        .join(
            Observation,
            EvidenceRelationship.target_observation_id == Observation.id,
        )
        .filter(
            Evidence.task_id == task_id,
            Observation.task_id == task_id,
        )
        .order_by(EvidenceRelationship.id)
        .all()
    )
    finding_associations = (
        db.query(ValidationFindingObservation)
        .join(
            ValidationFinding,
            ValidationFindingObservation.finding_id == ValidationFinding.id,
        )
        .join(
            Observation,
            ValidationFindingObservation.observation_id == Observation.id,
        )
        .filter(
            ValidationFindingObservation.task_id == task_id,
            ValidationFinding.task_id == task_id,
            Observation.task_id == task_id,
        )
        .order_by(ValidationFindingObservation.id)
        .all()
    )

    evidence_by_id = {record.id: record for record in evidence_records}
    observations_by_id = {record.id: record for record in observation_records}
    findings_by_id = {record.id: record for record in finding_records}
    evidence_edges: list[EvidenceObservationGraphEdge] = []
    explicit_pairs: set[tuple[UUID, UUID]] = set()

    for relationship in relationship_records:
        pair = (
            relationship.source_evidence_id,
            relationship.target_observation_id,
        )
        if pair[0] not in evidence_by_id or pair[1] not in observations_by_id:
            continue
        explicit_pairs.add(pair)
        evidence_edges.append(
            EvidenceObservationGraphEdge(
                id=relationship.id,
                source_evidence_id=pair[0],
                target_observation_id=pair[1],
                relationship_type=(
                    _safe_text(relationship.relationship_type, "[redacted]")
                    or "[redacted]"
                ),
                relationship_metadata=_safe_object(
                    relationship.relationship_metadata
                ),
                created_at=relationship.created_at,
            )
        )

    for observation in observation_records:
        evidence_id = observation.evidence_id
        if evidence_id is None or evidence_id not in evidence_by_id:
            continue
        pair = (evidence_id, observation.id)
        if pair in explicit_pairs:
            continue
        evidence_edges.append(
            EvidenceObservationGraphEdge(
                id=uuid5(
                    NAMESPACE_URL,
                    f"drishti-ai:evidence-observation:{evidence_id}:{observation.id}",
                ),
                source_evidence_id=evidence_id,
                target_observation_id=observation.id,
                relationship_type=_DIRECT_EDGE_TYPE,
                relationship_metadata={},
                created_at=observation.created_at,
            )
        )

    finding_edges = [
        FindingObservationGraphEdge(
            id=association.id,
            source_finding_id=association.finding_id,
            target_observation_id=association.observation_id,
            relationship_type=(
                _safe_text(association.relationship_type, "[redacted]")
                or "[redacted]"
            ),
            relationship_metadata=_safe_object(
                association.relationship_metadata
            ),
            created_at=association.created_at,
        )
        for association in finding_associations
        if association.task_id == task_id
        and association.finding_id in findings_by_id
        and association.observation_id in observations_by_id
    ]

    return TaskEvidenceGraphResponse(
        task_id=task_id,
        evidence=[
            EvidenceGraphEvidenceNode(
                node_type="evidence",
                id=record.id,
                evidence_type=record.evidence_type,
                mime_type=_safe_text(record.mime_type),
                captured_at=record.captured_at,
                created_at=record.created_at,
            )
            for record in evidence_records
        ],
        observations=[
            EvidenceGraphObservationNode(
                node_type="observation",
                id=record.id,
                observation_type=(
                    _safe_text(record.observation_type, "[redacted]")
                    or "[redacted]"
                ),
                extracted_value=_safe_json_value(record.extracted_value),
                confidence=record.confidence,
                extraction_source=_safe_text(record.extraction_source),
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
            for record in observation_records
        ],
        findings=[
            EvidenceGraphFindingNode(
                node_type="validation_finding",
                id=record.id,
                finding_type=record.finding_type,
                status=record.status,
                rule_id=record.rule_id,
                details=_safe_object(record.details),
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
            for record in finding_records
        ],
        evidence_observation_edges=evidence_edges,
        finding_observation_edges=finding_edges,
    )
