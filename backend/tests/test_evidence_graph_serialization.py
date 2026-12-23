from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import uuid4

from app.evidence_graph.service import get_task_evidence_graph
from app.models.enums import EvidenceType
from app.models.evidence import Evidence
from app.models.evidence_relationship import EvidenceRelationship
from app.models.observation import Observation
from app.models.validation_finding import ValidationFinding
from app.models.validation_finding_observation import (
    ValidationFindingObservation,
)


def test_serialization_preserves_repeated_relationships_and_image_regions():
    task_id = uuid4()
    evidence_id = uuid4()
    observation_id = uuid4()
    now = datetime.now(timezone.utc)
    region = {
        "x": 0.125,
        "y": 0.25,
        "width": 0.5,
        "height": 0.625,
    }
    evidence = Evidence(
        id=evidence_id,
        task_id=task_id,
        evidence_type=EvidenceType.IMAGE,
        file_path="private/storage/reference.png",
        original_filename="inspection.png",
        mime_type="image/png",
        created_at=now,
    )
    observation = Observation(
        id=observation_id,
        task_id=task_id,
        evidence_id=evidence_id,
        observation_type="safety_sign",
        extracted_value={"visible": True},
        confidence=0.9,
        extraction_source="vision",
        created_at=now,
        updated_at=now,
    )
    relationships = [
        EvidenceRelationship(
            id=uuid4(),
            source_evidence_id=evidence_id,
            target_observation_id=observation_id,
            relationship_type="supports",
            relationship_metadata={
                "modality": "image",
                "image_region": region,
            },
            created_at=now,
        )
        for _ in range(2)
    ]
    results = {
        Evidence: [evidence],
        Observation: [observation],
        ValidationFinding: [],
        EvidenceRelationship: relationships,
        ValidationFindingObservation: [],
    }
    queries = {}
    for model, records in results.items():
        query = MagicMock()
        query.filter.return_value = query
        query.join.return_value = query
        query.order_by.return_value = query
        query.all.return_value = records
        queries[model] = query

    db = MagicMock()
    db.query.side_effect = lambda model: queries[model]
    payload = get_task_evidence_graph(db, task_id).model_dump(mode="json")

    edges = payload["evidence_observation_edges"]
    assert len(edges) == 2
    assert {edge["id"] for edge in edges} == {
        str(relationship.id) for relationship in relationships
    }
    assert all(
        edge["relationship_metadata"]["image_region"] == region
        for edge in edges
    )
