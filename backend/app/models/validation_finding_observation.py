from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class ValidationFindingObservation(Base):
    __tablename__ = "validation_finding_observations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["finding_id", "task_id"],
            ["validation_findings.id", "validation_findings.task_id"],
            name="fk_finding_observations_finding_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["observation_id", "task_id"],
            ["observations.id", "observations.task_id"],
            name="fk_finding_observations_observation_task",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "finding_id",
            "observation_id",
            name="uq_finding_observations_finding_observation",
        ),
        Index(
            "ix_finding_observations_task_id",
            "task_id",
        ),
        Index(
            "ix_finding_observations_observation_id",
            "observation_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(nullable=False)
    finding_id: Mapped[UUID] = mapped_column(nullable=False)
    observation_id: Mapped[UUID] = mapped_column(nullable=False)
    relationship_type: Mapped[str] = mapped_column(
        String(255),
        default="supports",
        nullable=False,
    )
    relationship_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB,
        default=dict,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    finding: Mapped["ValidationFinding"] = relationship(
        back_populates="observation_associations",
        foreign_keys=[finding_id, task_id],
        overlaps="finding_associations",
    )
    observation: Mapped["Observation"] = relationship(
        back_populates="finding_associations",
        foreign_keys=[observation_id, task_id],
        overlaps="finding,observation_associations",
    )

    def __repr__(self) -> str:
        return (
            f"ValidationFindingObservation(id={self.id!r}, "
            f"finding_id={self.finding_id!r}, "
            f"observation_id={self.observation_id!r})"
        )
