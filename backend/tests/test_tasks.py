from collections.abc import Generator
from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.main import app
from app.models.enums import ReviewDecision, TaskStatus, UserRole
from app.models.evidence import Evidence
from app.models.review import Review
from app.models.task import Task
from app.models.task_protocol import TaskProtocol
from app.models.user import User


def new_query() -> MagicMock:
    query = MagicMock()
    query.filter.return_value = query
    query.order_by.return_value = query
    query.offset.return_value = query
    query.limit.return_value = query
    query.first.return_value = None
    query.all.return_value = []
    return query


@pytest.fixture
def queries() -> dict[type[object], MagicMock]:
    return {
        Task: new_query(),
        TaskProtocol: new_query(),
        User: new_query(),
        Evidence: new_query(),
        Review: new_query(),
    }


@pytest.fixture
def db_session(queries: dict[type[object], MagicMock]) -> MagicMock:
    session = MagicMock(spec=Session)
    session.query.side_effect = lambda model: queries[model]

    def refresh_task(task: Task) -> None:
        now = datetime.now(timezone.utc)
        task.id = task.id or uuid4()
        task.status = task.status or TaskStatus.PENDING
        task.created_at = task.created_at or now
        task.updated_at = task.updated_at or now

    session.refresh.side_effect = refresh_task
    return session


@pytest.fixture
def client(
    db_session: MagicMock,
    admin_user: User,
) -> Generator[TestClient, None, None]:
    previous_override = app.dependency_overrides.get(get_db)
    previous_auth_override = app.dependency_overrides.get(get_current_user)

    def override_get_db() -> Generator[MagicMock, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: admin_user
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override
        if previous_auth_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_auth_override


def make_protocol(*, is_active: bool = True) -> TaskProtocol:
    now = datetime.now(timezone.utc)
    return TaskProtocol(
        id=uuid4(),
        name="Equipment Inspection",
        version="1.0",
        description="Inspection protocol",
        source_reference="organiser://equipment-inspection",
        protocol_data={"sections": ["visual_check"]},
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )


def make_user(*, role: UserRole = UserRole.WORKER) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        name="Field Worker",
        email="worker@example.com",
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def make_task(
    *,
    protocol_id: UUID | None = None,
    status: TaskStatus = TaskStatus.PENDING,
    assigned_worker_id: UUID | None = None,
) -> Task:
    now = datetime.now(timezone.utc)
    return Task(
        id=uuid4(),
        title="Inspect equipment",
        description=None,
        assigned_worker_id=assigned_worker_id,
        protocol_id=protocol_id or uuid4(),
        status=status,
        created_at=now,
        updated_at=now,
    )


def task_payload(
    protocol_id: UUID,
    *,
    assigned_worker_id: UUID | None = None,
) -> dict[str, object]:
    return {
        "title": "Inspect equipment",
        "description": "Check the exterior condition.",
        "protocol_id": str(protocol_id),
        "assigned_worker_id": (
            str(assigned_worker_id) if assigned_worker_id is not None else None
        ),
    }


def test_create_task_defaults_to_pending_and_returns_response_fields(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    protocol = make_protocol()
    queries[TaskProtocol].first.return_value = protocol

    response = client.post(
        "/api/v1/tasks/",
        json=task_payload(protocol.id),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Inspect equipment"
    assert body["protocol_id"] == str(protocol.id)
    assert body["assigned_worker_id"] is None
    assert body["status"] == "pending"
    assert set(body) == {
        "id",
        "title",
        "description",
        "assigned_worker_id",
        "protocol_id",
        "status",
        "created_at",
        "updated_at",
    }
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


def test_create_task_rejects_missing_protocol(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    response = client.post(
        "/api/v1/tasks/",
        json=task_payload(uuid4()),
    )

    assert response.status_code == 404
    db_session.add.assert_not_called()
    db_session.commit.assert_not_called()


def test_create_task_rejects_inactive_protocol(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    protocol = make_protocol(is_active=False)
    queries[TaskProtocol].first.return_value = protocol

    response = client.post(
        "/api/v1/tasks/",
        json=task_payload(protocol.id),
    )

    assert response.status_code == 409
    db_session.add.assert_not_called()


def test_create_task_rejects_missing_assigned_worker(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    protocol = make_protocol()
    queries[TaskProtocol].first.return_value = protocol

    response = client.post(
        "/api/v1/tasks/",
        json=task_payload(protocol.id, assigned_worker_id=uuid4()),
    )

    assert response.status_code == 404


def test_create_task_rejects_expert_assignment(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    protocol = make_protocol()
    expert = make_user(role=UserRole.EXPERT)
    queries[TaskProtocol].first.return_value = protocol
    queries[User].first.return_value = expert

    response = client.post(
        "/api/v1/tasks/",
        json=task_payload(protocol.id, assigned_worker_id=expert.id),
    )

    assert response.status_code == 409


def test_create_task_rolls_back_integrity_error(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    protocol = make_protocol()
    queries[TaskProtocol].first.return_value = protocol
    db_session.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        RuntimeError("foreign key conflict"),
    )

    response = client.post(
        "/api/v1/tasks/",
        json=task_payload(protocol.id),
    )

    assert response.status_code == 409
    db_session.rollback.assert_called_once()


def test_list_tasks_paginates_and_applies_status_worker_and_protocol_filters(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    worker_id = uuid4()
    protocol_id = uuid4()
    task = make_task(
        protocol_id=protocol_id,
        status=TaskStatus.IN_PROGRESS,
        assigned_worker_id=worker_id,
    )
    query = queries[Task]
    query.all.return_value = [task]

    response = client.get(
        "/api/v1/tasks/?skip=1&limit=5"
        f"&status={TaskStatus.IN_PROGRESS.value}"
        f"&assigned_worker_id={worker_id}&protocol_id={protocol_id}"
    )

    assert response.status_code == 200
    assert response.json()[0]["id"] == str(task.id)
    assert response.json()[0]["status"] == "in_progress"
    assert query.filter.call_count == 3
    assert [call.args[0].left.name for call in query.filter.call_args_list] == [
        "status",
        "assigned_worker_id",
        "protocol_id",
    ]
    query.order_by.assert_called_once()
    query.offset.assert_called_once_with(1)
    query.limit.assert_called_once_with(5)


def test_get_existing_task(client: TestClient, queries: dict[type[object], MagicMock]) -> None:
    task = make_task()
    queries[Task].first.return_value = task

    response = client.get(f"/api/v1/tasks/{task.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(task.id)
    assert response.json()["title"] == task.title


def test_get_missing_task_returns_404(client: TestClient) -> None:
    response = client.get(f"/api/v1/tasks/{uuid4()}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        (TaskStatus.PENDING, TaskStatus.IN_PROGRESS),
        (TaskStatus.IN_PROGRESS, TaskStatus.SUBMITTED),
        (TaskStatus.SUBMITTED, TaskStatus.UNDER_REVIEW),
        (TaskStatus.UNDER_REVIEW, TaskStatus.COMPLETED),
    ],
)
def test_valid_status_transitions(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
    current_status: TaskStatus,
    next_status: TaskStatus,
) -> None:
    task = make_task(status=current_status)
    queries[Task].first.return_value = task
    if next_status is TaskStatus.COMPLETED:
        queries[Review].first.return_value = Review(
            id=uuid4(),
            task_id=task.id,
            expert_id=uuid4(),
            decision=ReviewDecision.APPROVED_FOR_NEXT_STEP,
            comments=None,
            reviewed_at=datetime.now(timezone.utc),
        )

    response = client.patch(
        f"/api/v1/tasks/{task.id}",
        json={"status": next_status.value},
    )

    assert response.status_code == 200
    assert response.json()["status"] == next_status.value
    db_session.commit.assert_called_once()


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        (TaskStatus.PENDING, TaskStatus.SUBMITTED),
        (TaskStatus.IN_PROGRESS, TaskStatus.PENDING),
        (TaskStatus.SUBMITTED, TaskStatus.COMPLETED),
        (TaskStatus.UNDER_REVIEW, TaskStatus.SUBMITTED),
        (TaskStatus.COMPLETED, TaskStatus.IN_PROGRESS),
        (TaskStatus.COMPLETED, TaskStatus.PENDING),
    ],
)
def test_invalid_status_transitions_return_conflict(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
    current_status: TaskStatus,
    next_status: TaskStatus,
) -> None:
    task = make_task(status=current_status)
    queries[Task].first.return_value = task

    response = client.patch(
        f"/api/v1/tasks/{task.id}",
        json={"status": next_status.value},
    )

    assert response.status_code == 409
    db_session.commit.assert_not_called()


def test_task_cannot_be_completed_without_approved_expert_review(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task(status=TaskStatus.UNDER_REVIEW)
    queries[Task].first.return_value = task

    response = client.patch(
        f"/api/v1/tasks/{task.id}",
        json={"status": TaskStatus.COMPLETED.value},
    )

    assert response.status_code == 409
    db_session.commit.assert_not_called()


def test_protocol_reassignment_succeeds_without_evidence(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    new_protocol = make_protocol()
    queries[Task].first.return_value = task
    queries[TaskProtocol].first.return_value = new_protocol

    response = client.patch(
        f"/api/v1/tasks/{task.id}",
        json={"protocol_id": str(new_protocol.id)},
    )

    assert response.status_code == 200
    assert response.json()["protocol_id"] == str(new_protocol.id)
    queries[Evidence].first.assert_called_once()
    db_session.commit.assert_called_once()


def test_protocol_reassignment_is_rejected_when_evidence_exists(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    task = make_task()
    new_protocol = make_protocol()
    queries[Task].first.return_value = task
    queries[TaskProtocol].first.return_value = new_protocol
    queries[Evidence].first.return_value = object()

    response = client.patch(
        f"/api/v1/tasks/{task.id}",
        json={"protocol_id": str(new_protocol.id)},
    )

    assert response.status_code == 409
    db_session.commit.assert_not_called()


@pytest.mark.parametrize(
    "protocol_active",
    [False, None],
)
def test_protocol_reassignment_requires_active_existing_protocol(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
    protocol_active: bool | None,
) -> None:
    task = make_task()
    queries[Task].first.return_value = task
    queries[TaskProtocol].first.return_value = (
        make_protocol(is_active=protocol_active)
        if protocol_active is not None
        else None
    )

    response = client.patch(
        f"/api/v1/tasks/{task.id}",
        json={"protocol_id": str(uuid4())},
    )

    assert response.status_code == (409 if protocol_active is False else 404)
    db_session.commit.assert_not_called()
