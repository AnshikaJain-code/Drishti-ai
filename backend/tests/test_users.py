from collections.abc import Generator
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.security import verify_password
from app.database.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.user import User


@pytest.fixture
def db_session() -> MagicMock:
    session = MagicMock(spec=Session)
    session.query.return_value.filter.return_value.first.return_value = None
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


def make_user(
    *,
    name: str = "Field Worker",
    email: str = "worker@example.com",
    role: UserRole = UserRole.WORKER,
) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        name=name,
        email=email,
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def test_create_user_returns_worker_without_sensitive_fields(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    def refresh_user(user: User) -> None:
        now = datetime.now(timezone.utc)
        user.id = uuid4()
        user.is_active = True
        user.created_at = now
        user.updated_at = now

    db_session.refresh.side_effect = refresh_user

    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Field Worker",
            "email": "worker@example.com",
            "password": "a-strong-password-123",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Field Worker"
    assert body["email"] == "worker@example.com"
    assert body["role"] == "worker"
    assert set(body) == {
        "id",
        "name",
        "email",
        "role",
        "is_active",
        "created_at",
        "updated_at",
    }
    assert "password" not in body
    assert "password_hash" not in body
    created_user = db_session.add.call_args.args[0]
    assert created_user.password_hash != "a-strong-password-123"
    assert created_user.password_hash is not None
    assert created_user.password_hash.startswith("$argon2id$")
    assert verify_password("a-strong-password-123", created_user.password_hash)
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


def test_create_user_rejects_duplicate_email(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = make_user()

    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Another Worker",
            "email": "worker@example.com",
            "password": "a-strong-password-123",
        },
    )

    assert response.status_code == 409
    db_session.add.assert_not_called()
    db_session.commit.assert_not_called()


def test_create_user_handles_duplicate_email_race(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    db_session.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        SimpleNamespace(
            diag=SimpleNamespace(constraint_name="ix_users_email")
        ),
    )

    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Field Worker",
            "email": "worker@example.com",
            "password": "a-strong-password-123",
        },
    )

    assert response.status_code == 409
    db_session.rollback.assert_called_once()


def test_get_existing_user(client: TestClient, db_session: MagicMock) -> None:
    user = make_user()
    db_session.query.return_value.filter.return_value.first.return_value = user

    response = client.get(f"/api/v1/users/{user.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(user.id)
    assert response.json()["email"] == user.email


def test_get_nonexistent_user_returns_404(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = None

    response = client.get(f"/api/v1/users/{uuid4()}")

    assert response.status_code == 404


def test_list_users_supports_pagination(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    users = [make_user(email="second@example.com")]
    query = db_session.query.return_value
    query.offset.return_value.limit.return_value.all.return_value = users

    response = client.get("/api/v1/users/?skip=1&limit=1")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["email"] == "second@example.com"
    query.offset.assert_called_once_with(1)
    query.offset.return_value.limit.assert_called_once_with(1)


@pytest.mark.parametrize("role", ["expert", "admin"])
def test_public_registration_cannot_assign_privileged_role(
    client: TestClient,
    db_session: MagicMock,
    role: str,
) -> None:
    response = client.post(
        "/api/v1/users/",
        json={
            "name": "Expert",
            "email": "expert@example.com",
            "password": "a-strong-password-123",
            "role": role,
        },
    )

    assert response.status_code == 422
    db_session.query.assert_not_called()


def test_registration_requires_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/users/",
        json={"name": "Field Worker", "email": "worker@example.com"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/users/not-a-uuid",
        "/api/v1/users/?skip=-1",
        "/api/v1/users/?limit=101",
    ],
)
def test_invalid_uuid_and_pagination_are_rejected(
    client: TestClient,
    path: str,
) -> None:
    response = client.get(path)

    assert response.status_code == 422
