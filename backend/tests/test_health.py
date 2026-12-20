import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError
from fastapi.testclient import TestClient

from app.main import app
from app.database import session as database_session


def test_application_starts_and_exposes_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_versioned_health_route() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_errors_return_service_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SessionStub:
        rolled_back = False
        closed = False

        def rollback(self) -> None:
            self.rolled_back = True

        def close(self) -> None:
            self.closed = True

    session = SessionStub()
    monkeypatch.setattr(database_session, "SessionLocal", lambda: session)
    dependency = database_session.get_db()
    assert next(dependency) is session

    with pytest.raises(HTTPException) as raised:
        dependency.throw(OperationalError("SELECT 1", {}, RuntimeError("offline")))

    assert raised.value.status_code == 503
    assert raised.value.detail == "Database service is unavailable."
    assert session.rolled_back
    assert session.closed
