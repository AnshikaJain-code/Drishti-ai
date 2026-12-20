from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import secrets
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
import jwt
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import Settings, settings
from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.main import app
from app.models.enums import (
    EvidenceType,
    ReviewDecision,
    TaskStatus,
    UserRole,
)
from app.models.evidence import Evidence
from app.models.review import Review
from app.models.task import Task
from app.models.user import User


def new_query() -> MagicMock:
    query = MagicMock()
    query.filter.return_value = query
    query.join.return_value = query
    query.order_by.return_value = query
    query.offset.return_value = query
    query.limit.return_value = query
    query.first.return_value = None
    query.all.return_value = []
    return query


@pytest.fixture
def queries() -> dict[type[object], MagicMock]:
    return {
        User: new_query(),
        Task: new_query(),
        Evidence: new_query(),
        Review: new_query(),
    }


@pytest.fixture
def db_session(queries: dict[type[object], MagicMock]) -> MagicMock:
    session = MagicMock(spec=Session)
    session.query.side_effect = lambda model: queries[model]

    def refresh_review(review: Review) -> None:
        review.id = review.id or uuid4()
        review.reviewed_at = review.reviewed_at or datetime.now(timezone.utc)

    session.refresh.side_effect = refresh_review
    return session


@pytest.fixture
def auth_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        settings,
        "jwt_secret_key",
        SecretStr(secrets.token_urlsafe(48)),
    )
    monkeypatch.setattr(settings, "jwt_algorithm", "HS256")
    monkeypatch.setattr(settings, "access_token_expire_minutes", 30)


@pytest.fixture
def client(
    db_session: MagicMock,
    auth_settings: None,
) -> Generator[TestClient, None, None]:
    previous_db_override = app.dependency_overrides.get(get_db)
    previous_user_override = app.dependency_overrides.get(get_current_user)

    def override_get_db() -> Generator[MagicMock, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides.pop(get_current_user, None)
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


def make_user(
    role: UserRole = UserRole.WORKER,
    *,
    active: bool = True,
    password: str | None = "a-strong-password-123",
) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        name="Test User",
        email="user@example.com",
        password_hash=hash_password(password) if password is not None else None,
        role=role,
        is_active=active,
        created_at=now,
        updated_at=now,
    )


def bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.mark.parametrize("algorithm", ["HS256", "HS384", "HS512"])
def test_settings_accept_supported_jwt_algorithms(algorithm: str) -> None:
    configured = Settings(
        database_url="postgresql://user:password@localhost/test",
        jwt_algorithm=algorithm,
    )

    assert configured.jwt_algorithm == algorithm


@pytest.mark.parametrize("algorithm", ["none", "HS1024", "RS256"])
def test_settings_reject_unsupported_jwt_algorithms(algorithm: str) -> None:
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql://user:password@localhost/test",
            jwt_algorithm=algorithm,
        )


def test_login_returns_signed_token_for_valid_credentials(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    user = make_user()
    queries[User].first.return_value = user

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": user.email,
            "password": "a-strong-password-123",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert "password_hash" not in body
    assert "a-strong-password-123" not in body["access_token"]


@pytest.mark.parametrize(
    ("user_kwargs", "password"),
    [
        ({"password": "a-strong-password-123"}, "wrong-password-123"),
        ({"password": None}, "a-strong-password-123"),
        ({"active": False}, "a-strong-password-123"),
    ],
)
def test_login_rejects_invalid_inactive_or_unprovisioned_accounts(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    user_kwargs: dict[str, object],
    password: str,
) -> None:
    user = make_user(**user_kwargs)
    queries[User].first.return_value = user

    response = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": password},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_returns_service_unavailable_without_jwt_secret(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = make_user()
    queries[User].first.return_value = user
    monkeypatch.setattr(settings, "jwt_secret_key", None)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": user.email,
            "password": "a-strong-password-123",
        },
    )

    assert response.status_code == 503


def test_missing_invalid_and_expired_tokens_are_rejected(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    missing = client.get("/api/v1/users/")
    wrong_signature_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "token_type": "access",
        },
        secrets.token_urlsafe(48),
        algorithm="HS256",
    )
    invalid = client.get(
        "/api/v1/users/",
        headers={"Authorization": f"Bearer {wrong_signature_token}"},
    )
    expired_token = create_access_token(
        uuid4(),
        expires_delta=timedelta(seconds=-1),
    )
    expired = client.get(
        "/api/v1/users/",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert expired.status_code == 401
    db_session.query.assert_not_called()
    assert queries[User].first.call_count == 0


def test_all_task_and_evidence_routes_require_authentication(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    task_id = uuid4()
    evidence_id = uuid4()
    task_payload = {
        "title": "Task",
        "protocol_id": str(uuid4()),
    }
    unauthenticated_requests = [
        ("POST", "/api/v1/tasks/", {"json": task_payload}),
        ("GET", "/api/v1/tasks/", {}),
        ("GET", f"/api/v1/tasks/{task_id}", {}),
        ("PATCH", f"/api/v1/tasks/{task_id}", {"json": {"title": "Updated"}}),
        (
            "POST",
            f"/api/v1/tasks/{task_id}/reviews",
            {"json": {"decision": "approved_for_next_step"}},
        ),
        ("GET", f"/api/v1/tasks/{task_id}/reviews", {}),
        ("POST", f"/api/v1/evidence/upload/{task_id}", {
            "data": {"evidence_type": "image"},
            "files": {
                "file": ("photo.jpg", b"\xff\xd8\xff\xe0JPEG", "image/jpeg")
            },
        }),
        ("GET", "/api/v1/evidence/", {}),
        ("GET", f"/api/v1/evidence/{evidence_id}", {}),
        (
            "PATCH",
            f"/api/v1/evidence/{evidence_id}",
            {"json": {"captured_at": None}},
        ),
    ]

    responses = [
        client.request(method, path, **kwargs)
        for method, path, kwargs in unauthenticated_requests
    ]

    assert [response.status_code for response in responses] == [401] * len(
        unauthenticated_requests
    )
    db_session.query.assert_not_called()


def test_current_user_rejects_inactive_accounts(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    inactive_user = make_user(active=False)
    queries[User].first.return_value = inactive_user

    response = client.get(
        "/api/v1/users/",
        headers=bearer(inactive_user),
    )

    assert response.status_code == 401


def test_user_list_requires_admin_and_user_can_access_self(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = make_user()
    queries[User].first.return_value = worker

    denied = client.get(
        "/api/v1/users/",
        headers=bearer(worker),
    )
    own_profile = client.get(
        f"/api/v1/users/{worker.id}",
        headers=bearer(worker),
    )
    other_profile = client.get(
        f"/api/v1/users/{uuid4()}",
        headers=bearer(worker),
    )

    assert denied.status_code == 403
    assert own_profile.status_code == 200
    assert other_profile.status_code == 404


def test_admin_can_list_users(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    admin = make_user(role=UserRole.ADMIN)
    queries[User].first.return_value = admin

    response = client.get(
        "/api/v1/users/",
        headers=bearer(admin),
    )

    assert response.status_code == 200
    queries[User].all.assert_called_once()


def test_worker_cannot_manage_protocols(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = make_user()
    queries[User].first.return_value = worker

    response = client.post(
        "/api/v1/protocols/",
        headers=bearer(worker),
        json={
            "name": "Protocol",
            "version": "1.0",
            "protocol_data": {},
        },
    )

    assert response.status_code == 403
    db_session.add.assert_not_called()


def test_worker_can_only_access_owned_tasks(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = make_user()
    task = Task(
        id=uuid4(),
        title="Assigned task",
        assigned_worker_id=worker.id,
        protocol_id=uuid4(),
        status=TaskStatus.IN_PROGRESS,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    queries[User].first.return_value = worker
    queries[Task].first.return_value = task

    own_task = client.get(
        f"/api/v1/tasks/{task.id}",
        headers=bearer(worker),
    )
    task.assigned_worker_id = uuid4()
    other_task = client.get(
        f"/api/v1/tasks/{task.id}",
        headers=bearer(worker),
    )
    other_task_update = client.patch(
        f"/api/v1/tasks/{task.id}",
        headers=bearer(worker),
        json={"title": "Unauthorized change"},
    )

    assert own_task.status_code == 200
    assert other_task.status_code == 404
    assert other_task_update.status_code == 404


@pytest.mark.parametrize(
    ("task_status", "expected_status"),
    [
        (TaskStatus.PENDING, 404),
        (TaskStatus.IN_PROGRESS, 404),
        (TaskStatus.SUBMITTED, 200),
        (TaskStatus.UNDER_REVIEW, 200),
        (TaskStatus.COMPLETED, 200),
    ],
)
def test_experts_can_access_all_review_visible_tasks(
    client: TestClient,
    queries: dict[type[object], MagicMock],
    task_status: TaskStatus,
    expected_status: int,
) -> None:
    expert = make_user(role=UserRole.EXPERT)
    task = Task(
        id=uuid4(),
        title="Review-visible task",
        assigned_worker_id=uuid4(),
        protocol_id=uuid4(),
        status=task_status,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    queries[User].first.return_value = expert
    queries[Task].first.return_value = task

    response = client.get(
        f"/api/v1/tasks/{task.id}",
        headers=bearer(expert),
    )

    assert response.status_code == expected_status


def test_evidence_access_is_scoped_through_its_task(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = make_user()
    evidence = Evidence(
        id=uuid4(),
        task_id=uuid4(),
        evidence_type=EvidenceType.IMAGE,
        file_path="private.png",
        original_filename="photo.png",
        mime_type="image/png",
        captured_at=None,
        evidence_metadata={"storage_backend": "local"},
        created_at=datetime.now(timezone.utc),
    )
    task = Task(
        id=evidence.task_id,
        title="Owned task",
        assigned_worker_id=worker.id,
        protocol_id=uuid4(),
        status=TaskStatus.IN_PROGRESS,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    queries[User].first.return_value = worker
    queries[Evidence].first.return_value = evidence
    queries[Task].first.return_value = task

    own_evidence = client.get(
        f"/api/v1/evidence/{evidence.id}",
        headers=bearer(worker),
    )
    task.assigned_worker_id = uuid4()
    other_evidence = client.get(
        f"/api/v1/evidence/{evidence.id}",
        headers=bearer(worker),
    )

    assert own_evidence.status_code == 200
    assert "file_path" not in own_evidence.json()
    assert other_evidence.status_code == 404


def test_worker_evidence_listing_is_scoped_to_assigned_tasks(
    client: TestClient,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = make_user()
    queries[User].first.return_value = worker

    response = client.get(
        "/api/v1/evidence/",
        headers=bearer(worker),
    )

    assert response.status_code == 200
    assert queries[Evidence].join.called
    filters = queries[Evidence].filter.call_args_list
    assert len(filters) == 1
    assert filters[0].args[0].left.name == "assigned_worker_id"


def test_only_experts_can_submit_reviews_for_review_stage_tasks(
    client: TestClient,
    db_session: MagicMock,
    queries: dict[type[object], MagicMock],
) -> None:
    worker = make_user()
    task = Task(
        id=uuid4(),
        title="Task under review",
        assigned_worker_id=worker.id,
        protocol_id=uuid4(),
        status=TaskStatus.UNDER_REVIEW,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    queries[User].first.return_value = worker
    queries[Task].first.return_value = task

    worker_response = client.post(
        f"/api/v1/tasks/{task.id}/reviews",
        headers=bearer(worker),
        json={"decision": ReviewDecision.APPROVED_FOR_NEXT_STEP.value},
    )
    assert worker_response.status_code == 403
    db_session.add.assert_not_called()

    expert = make_user(role=UserRole.EXPERT)
    queries[User].first.return_value = expert
    response = client.post(
        f"/api/v1/tasks/{task.id}/reviews",
        headers=bearer(expert),
        json={
            "decision": ReviewDecision.APPROVED_FOR_NEXT_STEP.value,
            "comments": "Reviewed for the next workflow step.",
        },
    )

    assert response.status_code == 201
    assert response.json()["expert_id"] == str(expert.id)
    assert response.json()["task_id"] == str(task.id)
    assert response.json()["decision"] == "approved_for_next_step"
    review = db_session.add.call_args.args[0]
    assert review.expert_id == expert.id
    assert review.task_id == task.id
