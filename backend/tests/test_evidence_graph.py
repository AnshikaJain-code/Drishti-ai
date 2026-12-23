from collections.abc import Generator
from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.evidence_graph.service import get_task_evidence_graph
from app.main import app
from app.models.enums import (
    EvidenceType,
    FindingStatus,
    FindingType,
    TaskStatus,
    UserRole,
)
from app.models.evidence import Evidence
from app.models.evidence_relationship import EvidenceRelationship
from app.models.observation import Observation
from app.models.task import Task
from app.models.user import User
from app.models.validation_finding import ValidationFinding
from app.models.validation_finding_observation import (
    ValidationFindingObservation,
)


def new_query() -> MagicMock:
    query = MagicMock()
    query.filter.return_value = query
    query.join.return_value = query
    query.order_by.return_value = query
    query.all.return_value = []
    query.first.return_value = None
    return query


@pytest.fixture
def queries() -> dict[type[object], MagicMock]:
    return {
        Task: new_query(),
        Evidence: new_query(),
        Observation: new_query(),
        EvidenceRelationship: new_query(),
        ValidationFinding: new_query(),
        ValidationFindingObservation: new_query(),
        User: new_query(),
    }


@pytest.fixture
def db_session(queries: dict[type[object], MagicMock]) -> MagicMock:
    session = MagicMock(spec=Session)
    session.query.side_effect = lambda model: queries[model]
    return session


@pytest.fixture
def client(
    db_session: MagicMock,
    admin_user: User,
) -> Generator[TestClient, None, None]:
    previous_db_override = app.dependency_overrides.get(get_db)
    previous_user_override = app.dependency_overrides.get(get_current_user)

    def override_get_db() -> Generator[MagicMock, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: admin_user
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous_db_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_db_override
        if previous_user_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_user_override


def make_task(
    *,
    assigned_worker_id: UUID | None = None,
    status: TaskStatus = TaskStatus.PENDING,
) -> Task:
    now = datetime.now(timezone.utc)
    return Task(
        id=uuid4(),
        title="Inspect equipment",
        assigned_worker_id=assigned_worker_id,
        protocol_id=uuid4(),
        status=status,
        created_at=now,
        updated_at=now,
    )


def make_evidence(task_id: UUID) -> Evidence:
    now = datetime.now(timezone.utc)
    return Evidence(
        id=uuid4(),
        task_id=task_id,
        evidence_type=EvidenceType.IMAGE,
        file_path="private/storage/reference.png",
        original_filename="inspection.png",
        mime_type="image/png",
        captured_at=now,
        evidence_metadata={
            "storage_backend": "local",
            "storage_reference": "private/storage/reference.png",
        },
        created_at=now,
    )


def make_observation(
    task_id: UUID,
    *,
    evidence_id: UUID | None = None,
    extracted_value: object = None,
) -> Observation:
    now = datetime.now(timezone.utc)
    return Observation(
        id=uuid4(),
        task_id=task_id,
        evidence_id=evidence_id,
        observation_type="equipment_condition",
        extracted_value=(
            {"condition": "intact"}
            if extracted_value is None
            else extracted_value
        ),
        confidence=0.93,
        extraction_source="vision",
        created_at=now,
        updated_at=now,
    )


def make_finding(task_id: UUID) -> ValidationFinding:
    now = datetime.now(timezone.utc)
    return ValidationFinding(
        id=uuid4(),
        task_id=task_id,
        rule_id=None,
        finding_type=FindingType.MISSING_INFORMATION,
        details={"missing": "serial_number"},
        status=FindingStatus.OPEN,
        created_at=now,
        updated_at=now,
    )


def make_evidence_relationship(
    evidence_id: UUID,
    observation_id: UUID,
    *,
    relationship_metadata: dict[str, object] | None = None,
) -> EvidenceRelationship:
    return EvidenceRelationship(
        id=uuid4(),
        source_evidence_id=evidence_id,
        target_observation_id=observation_id,
        relationship_type="supports",
        relationship_metadata=relationship_metadata or {"note": "visual match"},
        created_at=datetime.now(timezone.utc),
    )


def make_finding_association(
    task_id: UUID,
    finding_id: UUID,
    observation_id: UUID,
) -> ValidationFindingObservation:
    return ValidationFindingObservation(
        id=uuid4(),
        task_id=task_id,
        finding_id=finding_id,
        observation_id=observation_id,
        relationship_type="evidences_missing_value",
        relationship_metadata={"source": "rule_engine"},
        created_at=datetime.now(timezone.utc),
    )


def build_graph(db_session: MagicMock, task_id: UUID):
    return get_task_evidence_graph(db_session, task_id)


def test_empty_graph_returns_empty_collections(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    queries[Task].first.return_value = task

    response = client.get(f"/api/v1/tasks/{task.id}/evidence-graph")

    assert response.status_code == 200
    assert response.json() == {
        "task_id": str(task.id),
        "evidence": [],
        "observations": [],
        "findings": [],
        "evidence_observation_edges": [],
        "finding_observation_edges": [],
    }


def test_evidence_graph_route_requires_authentication(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    app.dependency_overrides.pop(get_current_user, None)

    response = client.get(
        f"/api/v1/tasks/{uuid4()}/evidence-graph"
    )

    assert response.status_code == 401
    db_session.query.assert_not_called()


def test_evidence_only_graph_omits_storage_details(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    evidence.mime_type = "C:\\private\\storage\\reference.png"
    queries[Evidence].all.return_value = [evidence]

    graph = build_graph(db_session, task_id)
    serialized = graph.model_dump(mode="json")

    assert serialized["evidence"][0]["id"] == str(evidence.id)
    assert serialized["evidence"][0]["node_type"] == "evidence"
    assert serialized["evidence"][0]["mime_type"] is None
    assert "file_path" not in serialized["evidence"][0]
    assert "original_filename" not in serialized["evidence"][0]
    assert "private/storage/reference.png" not in str(serialized)


def test_evidence_graph_api_does_not_expose_storage_reference(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    evidence = make_evidence(task.id)
    queries[Task].first.return_value = task
    queries[Evidence].all.return_value = [evidence]

    response = client.get(f"/api/v1/tasks/{task.id}/evidence-graph")

    assert response.status_code == 200
    assert "private/storage/reference.png" not in response.text
    assert "file_path" not in response.json()["evidence"][0]


def test_observation_only_task_is_returned_without_edges(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    observation = make_observation(
        task_id,
        extracted_value={
            "condition": "intact",
            "private_path": "private/evidence.png",
        },
    )
    observation.extraction_source = "C:\\private\\extractor.py"
    queries[Observation].all.return_value = [observation]

    graph = build_graph(db_session, task_id)

    assert len(graph.observations) == 1
    assert graph.observations[0].id == observation.id
    assert graph.observations[0].extracted_value == {"condition": "intact"}
    assert graph.observations[0].extraction_source is None
    assert graph.evidence_observation_edges == []
    assert graph.finding_observation_edges == []


def test_direct_observation_evidence_association_has_stable_edge_id(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    observation = make_observation(task_id, evidence_id=evidence.id)
    queries[Evidence].all.return_value = [evidence]
    queries[Observation].all.return_value = [observation]

    first_graph = build_graph(db_session, task_id)
    second_graph = build_graph(db_session, task_id)

    assert len(first_graph.evidence_observation_edges) == 1
    edge = first_graph.evidence_observation_edges[0]
    assert edge.source_evidence_id == evidence.id
    assert edge.target_observation_id == observation.id
    assert edge.relationship_type == "direct_evidence_association"
    assert edge.id == second_graph.evidence_observation_edges[0].id


def test_explicit_relationship_preserves_metadata_and_timestamp(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    observation = make_observation(task_id)
    relation = make_evidence_relationship(
        evidence.id,
        observation.id,
        relationship_metadata={
            "note": "serial label visible",
            "storage_reference": "private/storage/reference.png",
            "download_url": (
                "https://bucket.s3.us-east-1.amazonaws.com/evidence.png"
                "?X-Amz-Signature=private"
            ),
        },
    )
    queries[Evidence].all.return_value = [evidence]
    queries[Observation].all.return_value = [observation]
    queries[EvidenceRelationship].all.return_value = [relation]

    graph = build_graph(db_session, task_id)

    assert len(graph.evidence_observation_edges) == 1
    edge = graph.evidence_observation_edges[0]
    assert edge.id == relation.id
    assert edge.relationship_metadata == {"note": "serial label visible"}
    assert edge.created_at == relation.created_at


def test_explicit_and_direct_associations_do_not_duplicate_an_edge(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    observation = make_observation(task_id, evidence_id=evidence.id)
    relation = make_evidence_relationship(evidence.id, observation.id)
    queries[Evidence].all.return_value = [evidence]
    queries[Observation].all.return_value = [observation]
    queries[EvidenceRelationship].all.return_value = [relation]

    graph = build_graph(db_session, task_id)

    assert len(graph.evidence_observation_edges) == 1
    assert graph.evidence_observation_edges[0].id == relation.id


def test_api_preserves_repeated_relationship_records_and_image_regions(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    evidence = make_evidence(task.id)
    observation = make_observation(task.id, evidence_id=evidence.id)
    region = {
        "x": 0.125,
        "y": 0.25,
        "width": 0.5,
        "height": 0.625,
    }
    relationships = [
        make_evidence_relationship(
            evidence.id,
            observation.id,
            relationship_metadata={
                "modality": "image",
                "image_region": region,
            },
        ),
        make_evidence_relationship(
            evidence.id,
            observation.id,
            relationship_metadata={
                "modality": "image",
                "image_region": region,
            },
        ),
    ]
    queries[Task].first.return_value = task
    queries[Evidence].all.return_value = [evidence]
    queries[Observation].all.return_value = [observation]
    queries[EvidenceRelationship].all.return_value = relationships

    response = client.get(
        f"/api/v1/tasks/{task.id}/evidence-graph"
    )

    assert response.status_code == 200
    edges = response.json()["evidence_observation_edges"]
    assert len(edges) == 2
    assert {edge["id"] for edge in edges} == {
        str(relationship.id) for relationship in relationships
    }
    assert all(
        edge["relationship_metadata"]["image_region"] == region
        for edge in edges
    )


def test_multiple_evidence_sources_can_support_one_observation(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    direct_evidence = make_evidence(task_id)
    related_evidence = make_evidence(task_id)
    observation = make_observation(
        task_id,
        evidence_id=direct_evidence.id,
    )
    relation = make_evidence_relationship(related_evidence.id, observation.id)
    queries[Evidence].all.return_value = [direct_evidence, related_evidence]
    queries[Observation].all.return_value = [observation]
    queries[EvidenceRelationship].all.return_value = [relation]

    graph = build_graph(db_session, task_id)

    assert len(graph.evidence_observation_edges) == 2
    assert {
        edge.source_evidence_id for edge in graph.evidence_observation_edges
    } == {direct_evidence.id, related_evidence.id}
    assert db_session.query.call_count == 5


def test_finding_provenance_is_returned_with_safe_metadata(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    observation = make_observation(task_id)
    finding = make_finding(task_id)
    association = make_finding_association(
        task_id,
        finding.id,
        observation.id,
    )
    association.relationship_metadata = {
        "source": "rule_engine",
        "local_path": "C:\\private\\evidence.png",
    }
    queries[Observation].all.return_value = [observation]
    queries[ValidationFinding].all.return_value = [finding]
    queries[ValidationFindingObservation].all.return_value = [association]

    graph = build_graph(db_session, task_id)

    assert len(graph.findings) == 1
    assert graph.findings[0].id == finding.id
    assert len(graph.finding_observation_edges) == 1
    edge = graph.finding_observation_edges[0]
    assert edge.source_finding_id == finding.id
    assert edge.target_observation_id == observation.id
    assert edge.relationship_metadata == {"source": "rule_engine"}


def test_cross_task_and_orphan_relationships_are_excluded(
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    foreign_evidence = make_evidence(uuid4())
    foreign_observation = make_observation(uuid4())
    observation = make_observation(
        task_id,
        evidence_id=foreign_evidence.id,
    )
    finding = make_finding(task_id)
    foreign_finding = make_finding(uuid4())
    queries[Evidence].all.return_value = [evidence]
    queries[Observation].all.return_value = [observation]
    queries[ValidationFinding].all.return_value = [finding]
    queries[EvidenceRelationship].all.return_value = [
        make_evidence_relationship(foreign_evidence.id, observation.id),
        make_evidence_relationship(evidence.id, foreign_observation.id),
    ]
    queries[ValidationFindingObservation].all.return_value = [
        make_finding_association(uuid4(), finding.id, observation.id),
        make_finding_association(task_id, foreign_finding.id, observation.id),
        make_finding_association(task_id, finding.id, foreign_observation.id),
    ]

    graph = build_graph(db_session, task_id)

    assert graph.evidence_observation_edges == []
    assert graph.finding_observation_edges == []
    for model in (
        Evidence,
        Observation,
        ValidationFinding,
        EvidenceRelationship,
        ValidationFindingObservation,
    ):
        conditions = queries[model].filter.call_args.args
        assert any(
            getattr(condition.left, "name", None) == "task_id"
            and condition.right.value == task_id
            for condition in conditions
        )


def test_finding_observation_constraints_enforce_same_task() -> None:
    table = ValidationFindingObservation.__table__
    foreign_keys = {
        frozenset(constraint.column_keys): {
            element.target_fullname for element in constraint.elements
        }
        for constraint in table.foreign_key_constraints
    }

    assert foreign_keys[frozenset({"finding_id", "task_id"})] == {
        "validation_findings.id",
        "validation_findings.task_id",
    }
    assert foreign_keys[frozenset({"observation_id", "task_id"})] == {
        "observations.id",
        "observations.task_id",
    }
    unique_constraints = {
        frozenset(constraint.columns.keys())
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert frozenset({"finding_id", "observation_id"}) in unique_constraints


def test_worker_can_read_graph_for_owned_task_but_not_another(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = User(
        id=uuid4(),
        name="Worker",
        email="worker@example.com",
        role=UserRole.WORKER,
        is_active=True,
    )
    task = make_task(assigned_worker_id=worker.id)
    queries[Task].first.return_value = task
    app.dependency_overrides[get_current_user] = lambda: worker

    own_task = client.get(f"/api/v1/tasks/{task.id}/evidence-graph")
    task.assigned_worker_id = uuid4()
    other_task = client.get(f"/api/v1/tasks/{task.id}/evidence-graph")

    assert own_task.status_code == 200
    assert other_task.status_code == 404


@pytest.mark.parametrize(
    "task_status",
    [
        TaskStatus.SUBMITTED,
        TaskStatus.UNDER_REVIEW,
        TaskStatus.COMPLETED,
    ],
)
def test_expert_can_read_review_stage_task_graph(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    task_status: TaskStatus,
) -> None:
    expert = User(
        id=uuid4(),
        name="Expert",
        email="expert@example.com",
        role=UserRole.EXPERT,
        is_active=True,
    )
    task = make_task(
        assigned_worker_id=uuid4(),
        status=task_status,
    )
    queries[Task].first.return_value = task
    app.dependency_overrides[get_current_user] = lambda: expert

    response = client.get(f"/api/v1/tasks/{task.id}/evidence-graph")

    assert response.status_code == 200


def test_admin_can_read_any_task_graph(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    queries[Task].first.return_value = task

    response = client.get(f"/api/v1/tasks/{task.id}/evidence-graph")

    assert response.status_code == 200


def test_expert_cannot_read_non_review_visible_or_missing_task_graph(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    expert = User(
        id=uuid4(),
        name="Expert",
        email="expert@example.com",
        role=UserRole.EXPERT,
        is_active=True,
    )
    pending_task = make_task(status=TaskStatus.PENDING)
    queries[Task].first.return_value = pending_task
    app.dependency_overrides[get_current_user] = lambda: expert

    inaccessible = client.get(
        f"/api/v1/tasks/{pending_task.id}/evidence-graph"
    )
    queries[Task].first.return_value = None
    nonexistent = client.get(
        f"/api/v1/tasks/{uuid4()}/evidence-graph"
    )

    assert inaccessible.status_code == 404
    assert nonexistent.status_code == 404


def test_existing_task_detail_route_is_not_shadowed_by_graph_route(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    queries[Task].first.return_value = task

    response = client.get(f"/api/v1/tasks/{task.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(task.id)
