from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import EvidenceType


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (
        Index("ix_evidence_task_id", "task_id"),
        Index("ix_evidence_evidence_type", "evidence_type"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_type: Mapped[EvidenceType] = mapped_column(
        SAEnum(
            EvidenceType,
            name="evidence_type",
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(2048), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(
        String(1024),
        nullable=True,
    )
    mime_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    evidence_metadata: Mapped[dict[str, Any]] = mapped_column(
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

    task: Mapped["Task"] = relationship(back_populates="evidence")
    observations: Mapped[list["Observation"]] = relationship(
        back_populates="evidence",
    )
    relationships: Mapped[list["EvidenceRelationship"]] = relationship(
        back_populates="source_evidence",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"Evidence(id={self.id!r}, task_id={self.task_id!r}, "
            f"type={self.evidence_type!r})"
        )
