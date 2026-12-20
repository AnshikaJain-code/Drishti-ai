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
from app.database.session import get_db
from app.main import app
from app.models.task_protocol import TaskProtocol


@pytest.fixture
def db_session() -> MagicMock:
    session = MagicMock(spec=Session)
    query = session.query.return_value
    query.filter.return_value = query
    query.order_by.return_value = query
    query.offset.return_value = query
    query.limit.return_value = query
    query.first.return_value = None
    query.all.return_value = []

    def refresh_protocol(protocol: TaskProtocol) -> None:
        now = datetime.now(timezone.utc)
        protocol.id = protocol.id or uuid4()
        if protocol.is_active is None:
            protocol.is_active = True
        protocol.created_at = protocol.created_at or now
        protocol.updated_at = protocol.updated_at or now

    session.refresh.side_effect = refresh_protocol
    return session


@pytest.fixture
def client(
    db_session: MagicMock,
    admin_user: object,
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


def make_protocol(
    *,
    name: str = "Equipment Inspection",
    version: str = "1.0",
    is_active: bool = True,
) -> TaskProtocol:
    now = datetime.now(timezone.utc)
    return TaskProtocol(
        id=uuid4(),
        name=name,
        version=version,
        description="Inspection protocol",
        source_reference="organiser://equipment-inspection",
        protocol_data={"sections": ["visual_check"]},
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )


def protocol_payload(
    *,
    name: str = "Equipment Inspection",
    version: str = "1.0",
) -> dict[str, object]:
    return {
        "name": name,
        "version": version,
        "description": "Inspection protocol",
        "source_reference": "organiser://equipment-inspection",
        "protocol_data": {"sections": ["visual_check"]},
    }


def test_create_protocol_returns_expected_fields(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    response = client.post(
        "/api/v1/protocols/",
        json=protocol_payload(),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Equipment Inspection"
    assert body["version"] == "1.0"
    assert body["is_active"] is True
    assert body["protocol_data"] == {"sections": ["visual_check"]}
    assert set(body) == {
        "id",
        "name",
        "version",
        "description",
        "source_reference",
        "protocol_data",
        "is_active",
        "created_at",
        "updated_at",
    }
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


def test_create_duplicate_name_and_version_returns_conflict(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    db_session.query.return_value.first.return_value = make_protocol()

    response = client.post(
        "/api/v1/protocols/",
        json=protocol_payload(),
    )

    assert response.status_code == 409
    db_session.add.assert_not_called()
    db_session.commit.assert_not_called()


def test_create_allows_same_name_with_different_version(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    response = client.post(
        "/api/v1/protocols/",
        json=protocol_payload(version="2.0"),
    )

    assert response.status_code == 201
    assert response.json()["version"] == "2.0"
    criteria = db_session.query.return_value.filter.call_args.args
    assert criteria[0].right.value == "Equipment Inspection"
    assert criteria[1].right.value == "2.0"
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


def test_create_maps_unique_constraint_race_and_rolls_back(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    db_session.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        SimpleNamespace(
            diag=SimpleNamespace(
                constraint_name="uq_task_protocol_name_version"
            )
        ),
    )

    response = client.post(
        "/api/v1/protocols/",
        json=protocol_payload(),
    )

    assert response.status_code == 409
    db_session.rollback.assert_called_once()


def test_list_protocols_paginates_without_hiding_inactive(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    protocols = [
        make_protocol(version="1.0", is_active=True),
        make_protocol(version="2.0", is_active=False),
    ]
    query = db_session.query.return_value
    query.all.return_value = protocols

    response = client.get("/api/v1/protocols/?skip=1&limit=2")

    assert response.status_code == 200
    assert [item["is_active"] for item in response.json()] == [True, False]
    query.filter.assert_not_called()
    query.offset.assert_called_once_with(1)
    query.limit.assert_called_once_with(2)


@pytest.mark.parametrize("is_active", [True, False])
def test_list_protocols_can_filter_active_state(
    client: TestClient,
    db_session: MagicMock,
    is_active: bool,
) -> None:
    protocol = make_protocol(is_active=is_active)
    query = db_session.query.return_value
    query.all.return_value = [protocol]

    response = client.get(f"/api/v1/protocols/?is_active={str(is_active).lower()}")

    assert response.status_code == 200
    assert response.json()[0]["is_active"] is is_active
    query.filter.assert_called_once()
    criterion = query.filter.call_args.args[0]
    assert criterion.left.name == "is_active"
    assert criterion.left.table.name == "task_protocols"
    compiled = str(criterion.compile(compile_kwargs={"literal_binds": True}))
    assert compiled.lower().endswith(f"is {str(is_active).lower()}")


@pytest.mark.parametrize("is_active", [True, False])
def test_get_protocol_returns_active_and_inactive_versions(
    client: TestClient,
    db_session: MagicMock,
    is_active: bool,
) -> None:
    protocol = make_protocol(is_active=is_active)
    db_session.query.return_value.first.return_value = protocol

    response = client.get(f"/api/v1/protocols/{protocol.id}")

    assert response.status_code == 200
    assert response.json()["is_active"] is is_active
    assert response.json()["id"] == str(protocol.id)


def test_get_nonexistent_protocol_returns_404(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    response = client.get(f"/api/v1/protocols/{uuid4()}")

    assert response.status_code == 404


@pytest.mark.parametrize("is_active", [True, False])
def test_patch_changes_only_activation_state(
    client: TestClient,
    db_session: MagicMock,
    is_active: bool,
) -> None:
    protocol = make_protocol(is_active=not is_active)
    db_session.query.return_value.first.return_value = protocol

    response = client.patch(
        f"/api/v1/protocols/{protocol.id}",
        json={"is_active": is_active},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is is_active
    assert protocol.name == "Equipment Inspection"
    assert protocol.version == "1.0"
    db_session.commit.assert_called_once()
    db_session.refresh.assert_called_once_with(protocol)


def test_patch_nonexistent_protocol_returns_404(
    client: TestClient,
    db_session: MagicMock,
) -> None:
    response = client.patch(
        f"/api/v1/protocols/{uuid4()}",
        json={"is_active": False},
    )

    assert response.status_code == 404
    db_session.commit.assert_not_called()


@pytest.mark.parametrize(
    "immutable_field, value",
    [
        ("name", "Changed name"),
        ("version", "2.0"),
        ("source_reference", "changed"),
        ("description", "Changed description"),
        ("protocol_data", {"changed": True}),
    ],
)
def test_patch_rejects_immutable_protocol_fields(
    client: TestClient,
    db_session: MagicMock,
    immutable_field: str,
    value: object,
) -> None:
    response = client.patch(
        f"/api/v1/protocols/{uuid4()}",
        json={immutable_field: value},
    )

    assert response.status_code == 422
    db_session.query.assert_not_called()
