from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import FindingStatus, FindingType


class ValidationFinding(Base):
    __tablename__ = "validation_findings"
    __table_args__ = (
        Index("ix_validation_findings_task_id", "task_id"),
        Index("ix_validation_findings_rule_id", "rule_id"),
        Index("ix_validation_findings_status", "status"),
        UniqueConstraint(
            "id",
            "task_id",
            name="uq_validation_findings_id_task_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    rule_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("validation_rules.id", ondelete="SET NULL"),
        nullable=True,
    )
    finding_type: Mapped[FindingType] = mapped_column(
        SAEnum(
            FindingType,
            name="finding_type",
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )
    status: Mapped[FindingStatus] = mapped_column(
        SAEnum(
            FindingStatus,
            name="finding_status",
            create_constraint=True,
            validate_strings=True,
        ),
        default=FindingStatus.OPEN,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    task: Mapped["Task"] = relationship(back_populates="findings")
    rule: Mapped["ValidationRule | None"] = relationship(
        back_populates="findings",
    )
    observation_associations: Mapped[
        list["ValidationFindingObservation"]
    ] = relationship(
        back_populates="finding",
        cascade="all, delete-orphan",
        foreign_keys="[ValidationFindingObservation.finding_id, "
        "ValidationFindingObservation.task_id]",
        overlaps="finding_associations,observation",
    )

    def __repr__(self) -> str:
        return (
            f"ValidationFinding(id={self.id!r}, task_id={self.task_id!r}, "
            f"type={self.finding_type!r}, status={self.status!r})"
        )
