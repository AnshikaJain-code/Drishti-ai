from collections.abc import Generator
from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.v1.endpoints.extraction import get_extraction_service
from app.database.session import get_db
from app.extraction.schemas import (
    ExtractionModality,
    ExtractionRequest,
    ExtractionResponse,
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
    ImageRegion,
    ObservationProposal,
    SourceReference,
)
from app.extraction.service import (
    ExtractionEvidenceNotFoundError,
    ExtractionRequestError,
    ExtractionService,
)
from app.main import app
from app.models.enums import TaskStatus, UserRole
from app.models.task import Task
from app.models.user import User


def new_query() -> MagicMock:
    query = MagicMock()
    query.filter.return_value = query
    query.first.return_value = None
    return query


@pytest.fixture
def worker() -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        name="Field Worker",
        email="worker@example.com",
        role=UserRole.WORKER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def task(worker: User) -> Task:
    now = datetime.now(timezone.utc)
    return Task(
        id=uuid4(),
        title="Inspect equipment",
        description=None,
        assigned_worker_id=worker.id,
        protocol_id=uuid4(),
        status=TaskStatus.IN_PROGRESS,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def db_session(task: Task) -> MagicMock:
    session = MagicMock(spec=Session)
    task_query = new_query()
    task_query.first.return_value = task
    session.query.side_effect = lambda model: (
        task_query if model is Task else new_query()
    )
    return session


@pytest.fixture
def extraction_service() -> MagicMock:
    service = MagicMock(spec=ExtractionService)
    service.extract.side_effect = lambda request: make_response(request)
    service.persist_proposals.return_value = []
    return service


@pytest.fixture
def client(
    db_session: MagicMock,
    extraction_service: MagicMock,
    worker: User,
) -> Generator[TestClient, None, None]:
    overrides = {
        get_db: app.dependency_overrides.get(get_db),
        get_current_user: app.dependency_overrides.get(get_current_user),
        get_extraction_service: app.dependency_overrides.get(
            get_extraction_service
        ),
    }

    def override_get_db() -> Generator[MagicMock, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: worker
    app.dependency_overrides[get_extraction_service] = (
        lambda: extraction_service
    )
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        for dependency, previous in overrides.items():
            if previous is None:
                app.dependency_overrides.pop(dependency, None)
            else:
                app.dependency_overrides[dependency] = previous


def make_response(request: ExtractionRequest) -> ExtractionResponse:
    evidence_id = request.evidence_ids[0]
    return ExtractionResponse(
        task_id=request.task_id,
        evidence_ids=request.evidence_ids,
        proposed_observations=[
            ObservationProposal(
                observation_type="visible_condition",
                extracted_value={"condition": "intact"},
                confidence=0.9,
                source_references=[
                    SourceReference(
                        evidence_id=evidence_id,
                        modality=ExtractionModality.IMAGE,
                        image_region=ImageRegion(
                            x=0.1,
                            y=0.1,
                            width=0.5,
                            height=0.5,
                        ),
                    )
                ],
            )
        ],
    )


def make_payload(
    task_id: UUID,
    evidence_id: UUID | None = None,
) -> dict[str, object]:
    return {
        "task_id": str(task_id),
        "evidence_ids": [str(evidence_id or uuid4())],
    }


def test_worker_can_trigger_extraction_for_assigned_task(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    payload = make_payload(task.id)

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=payload,
    )

    assert response.status_code == 200
    assert response.json()["task_id"] == str(task.id)
    extraction_service.extract.assert_called_once()


def test_admin_can_trigger_extraction(
    client: TestClient,
    worker: User,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    worker.role = UserRole.ADMIN

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 200
    extraction_service.extract.assert_called_once()


def test_expert_is_forbidden(
    client: TestClient,
    worker: User,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    worker.role = UserRole.EXPERT

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 403
    extraction_service.extract.assert_not_called()


def test_worker_cannot_extract_another_workers_task(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    task.assigned_worker_id = uuid4()

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 404
    extraction_service.extract.assert_not_called()


def test_evidence_from_another_task_is_rejected(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    extraction_service.extract.side_effect = ExtractionEvidenceNotFoundError

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 404
    assert "evidence records were not found" in response.json()["detail"]
    extraction_service.persist_proposals.assert_not_called()


def test_successful_extraction_persists_proposals(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    payload = make_payload(task.id)

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=payload,
    )

    assert response.status_code == 200
    request = extraction_service.extract.call_args.args[0]
    extraction_service.persist_proposals.assert_called_once()
    persisted_request, persisted_response = (
        extraction_service.persist_proposals.call_args.args
    )
    assert persisted_request == request
    assert isinstance(persisted_response, ExtractionResponse)
    assert response.json()["proposed_observations"][0]["review_status"] == (
        "proposed"
    )


def test_no_proposals_returns_uncertainties_successfully(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    extraction_service.extract.side_effect = lambda request: ExtractionResponse(
        task_id=request.task_id,
        evidence_ids=request.evidence_ids,
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                message="Provider credentials are not configured.",
                source_evidence_ids=request.evidence_ids,
            )
        ],
    )

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 200
    assert response.json()["proposed_observations"] == []
    assert response.json()["uncertainties"][0]["code"] == (
        "provider_unavailable"
    )
    extraction_service.persist_proposals.assert_called_once()


def test_invalid_evidence_type_returns_unprocessable_entity(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    extraction_service.extract.side_effect = ExtractionRequestError

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 422
    extraction_service.persist_proposals.assert_not_called()


def test_persistence_failure_does_not_return_success(
    client: TestClient,
    task: Task,
    db_session: MagicMock,
    extraction_service: MagicMock,
) -> None:
    extraction_service.persist_proposals.side_effect = SQLAlchemyError(
        "database details"
    )

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=make_payload(task.id),
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Extraction results could not be saved."
    db_session.rollback.assert_called_once()


def test_request_body_cannot_override_url_task_id(
    client: TestClient,
    task: Task,
    extraction_service: MagicMock,
) -> None:
    payload = make_payload(uuid4())

    response = client.post(
        f"/api/v1/tasks/{task.id}/extract",
        json=payload,
    )

    assert response.status_code == 200
    request = extraction_service.extract.call_args.args[0]
    assert request.task_id == task.id
    assert response.json()["task_id"] == str(task.id)
