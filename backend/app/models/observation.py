
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import ObservationReviewStatus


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
        Index("ix_observations_review_status", "review_status"),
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

    observation_type: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    extracted_value: Mapped[Any] = mapped_column(
        JSONB,
        nullable=False,
    )

    confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    extraction_source: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    review_status: Mapped[ObservationReviewStatus] = mapped_column(
        SAEnum(
            ObservationReviewStatus,
            name="observation_review_status",
            values_callable=lambda enum_cls: [
                member.value for member in enum_cls
            ],
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default=ObservationReviewStatus.NEEDS_REVIEW,
        server_default=ObservationReviewStatus.NEEDS_REVIEW.value,
    )

    extraction_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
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

    task: Mapped["Task"] = relationship(
        back_populates="observations",
    )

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
            f"type={self.observation_type!r}, "
            f"review_status={self.review_status!r})"
        )
