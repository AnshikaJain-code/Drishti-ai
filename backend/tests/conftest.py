import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from sqlalchemy.engine import make_url


def _test_database_url() -> str:
    explicit_test_url = os.environ.get("TEST_DATABASE_URL")
    if explicit_test_url:
        test_url = make_url(explicit_test_url)
    else:
        configured_url = os.environ.get("DATABASE_URL")
        if configured_url is None:
            backend_env = Path(__file__).resolve().parents[1] / ".env"
            configured_url = dotenv_values(backend_env).get("DATABASE_URL")
        if configured_url is None:
            configured_url = (
                "postgresql+psycopg://test:test@localhost:5432/drishti_test"
            )
        test_url = make_url(configured_url).set(database="drishti_test")

    if test_url.database != "drishti_test":
        raise RuntimeError(
            "Backend tests may connect only to the drishti_test database."
        )
    return test_url.render_as_string(hide_password=False)


os.environ["DATABASE_URL"] = _test_database_url()

import pytest

from app.models.enums import UserRole
from app.models.user import User


@pytest.fixture
def admin_user() -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        name="Test Administrator",
        email="admin@example.com",
        role=UserRole.ADMIN,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
