from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_observation_confidence_range",
        ),
        Index("ix_observations_task_id", "task_id"),
        Index("ix_observations_evidence_id", "evidence_id"),
        Index("ix_observations_observation_type", "observation_type"),
        UniqueConstraint(
            "id",
            "task_id",
            name="uq_observations_id_task_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("evidence.id", ondelete="SET NULL"),
        nullable=True,
    )
    observation_type: Mapped[str] = mapped_column(String(255), nullable=False)
    extracted_value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    extraction_source: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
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

    task: Mapped["Task"] = relationship(back_populates="observations")
    evidence: Mapped["Evidence | None"] = relationship(
        back_populates="observations",
    )
    evidence_relationships: Mapped[list["EvidenceRelationship"]] = relationship(
        back_populates="target_observation",
        cascade="all, delete-orphan",
    )
    finding_associations: Mapped[
        list["ValidationFindingObservation"]
    ] = relationship(
        back_populates="observation",
        cascade="all, delete-orphan",
        foreign_keys="[ValidationFindingObservation.observation_id, "
        "ValidationFindingObservation.task_id]",
        overlaps="finding,observation_associations",
    )

    def __repr__(self) -> str:
        return (
            f"Observation(id={self.id!r}, task_id={self.task_id!r}, "
            f"type={self.observation_type!r})"
        )
