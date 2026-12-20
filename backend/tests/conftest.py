import os
from datetime import datetime, timezone
from uuid import uuid4

# Health tests do not connect to PostgreSQL; provide a syntactically valid test URL.
os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://test:test@localhost:5432/drishti_test"
)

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
