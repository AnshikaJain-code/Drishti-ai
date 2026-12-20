from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.enums import EvidenceType, ReadinessStatus, UserRole
from app.models.user import User
from app.schemas import (
    EvidenceResponse,
    ObservationCreate,
    TaskReportCreate,
    UserCreate,
    UserResponse,
    UserUpdate,
    ValidationFindingCreate,
)


def test_user_response_converts_orm_object_and_serializes_uuid_and_datetimes() -> None:
    user_id = uuid4()
    created_at = datetime.now(timezone.utc)
    user = User(
        id=user_id,
        name="Field Worker",
        email="worker@example.com",
        role=UserRole.WORKER,
        is_active=True,
        created_at=created_at,
        updated_at=created_at,
    )

    response = UserResponse.model_validate(user)
    serialized = response.model_dump(mode="json")

    assert response.id == user_id
    assert serialized["id"] == str(user_id)
    assert serialized["created_at"].endswith(("Z", "+00:00"))
    assert serialized["updated_at"].endswith(("Z", "+00:00"))
    assert serialized["role"] == "worker"


def test_evidence_response_uses_public_metadata_name_and_hides_storage_path() -> None:
    from app.models.evidence import Evidence

    evidence = Evidence(
        id=uuid4(),
        task_id=uuid4(),
        evidence_type=EvidenceType.IMAGE,
        file_path="private/storage/reference",
        evidence_metadata={"capture": {"device": "camera"}},
        created_at=datetime.now(timezone.utc),
    )

    response = EvidenceResponse.model_validate(evidence)
    serialized = response.model_dump(mode="json")

    assert serialized["evidence_metadata"] == {"capture": {"device": "camera"}}
    assert "file_path" not in serialized


def test_creation_inputs_validate_enums_json_and_readiness_semantics() -> None:
    report = TaskReportCreate(
        task_id=uuid4(),
        readiness_status=ReadinessStatus.READY_FOR_REVIEW,
        report_data={"observations": [{"value": "present"}]},
    )
    finding = ValidationFindingCreate(
        task_id=uuid4(),
        finding_type="uncertainty",
        details={"reason": "limited visibility"},
    )

    assert report.readiness_status is ReadinessStatus.READY_FOR_REVIEW
    assert finding.finding_type.value == "uncertainty"


def test_user_creation_defaults_to_worker_and_rejects_expert_role() -> None:
    user = UserCreate(
        name="Worker",
        email="worker@example.com",
        password="a-strong-password-123",
    )

    assert user.role is UserRole.WORKER
    with pytest.raises(ValidationError):
        UserCreate(
            name="Expert",
            email="expert@example.com",
            password="a-strong-password-123",
            role=UserRole.EXPERT,
        )


def test_invalid_email_enum_and_naive_datetime_are_rejected() -> None:
    with pytest.raises(ValidationError):
        UserCreate(
            name="Worker",
            email="not-an-email",
            password="a-strong-password-123",
        )

    with pytest.raises(ValidationError):
        ValidationFindingCreate(
            task_id=uuid4(),
            finding_type="not_a_finding_type",
        )

    with pytest.raises(ValidationError):
        ObservationCreate(
            task_id=uuid4(),
            observation_type="measurement",
            extracted_value={"value": 12},
            confidence=1.1,
        )

    timestamp = datetime.now()
    with pytest.raises(ValidationError):
        UserResponse(
            id=uuid4(),
            name="Worker",
            email="worker@example.com",
            role=UserRole.WORKER,
            is_active=True,
            created_at=timestamp,
            updated_at=timestamp,
        )

    with pytest.raises(ValidationError):
        TaskReportCreate(
            task_id=uuid4(),
            readiness_status=ReadinessStatus.INCOMPLETE,
            generated_at=datetime.now(timezone.utc),
        )


def test_update_schemas_allow_partial_values_but_reject_explicit_nulls() -> None:
    update = UserUpdate(name="Updated name")

    assert update.model_dump(exclude_unset=True) == {"name": "Updated name"}

    with pytest.raises(ValidationError):
        UserUpdate(name=None)
