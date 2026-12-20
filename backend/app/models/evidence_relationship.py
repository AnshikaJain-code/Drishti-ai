from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class EvidenceRelationship(Base):
    __tablename__ = "evidence_relationships"
    __table_args__ = (
        Index("ix_evidence_relationships_source_evidence_id", "source_evidence_id"),
        Index(
            "ix_evidence_relationships_target_observation_id",
            "target_observation_id",
        ),
        Index("ix_evidence_relationships_relationship_type", "relationship_type"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_evidence_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_observation_id: Mapped[UUID] = mapped_column(
        ForeignKey("observations.id", ondelete="CASCADE"),
        nullable=False,
    )
    relationship_type: Mapped[str] = mapped_column(String(255), nullable=False)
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

    source_evidence: Mapped["Evidence"] = relationship(
        back_populates="relationships",
    )
    target_observation: Mapped["Observation"] = relationship(
        back_populates="evidence_relationships",
    )

    def __repr__(self) -> str:
        return (
            f"EvidenceRelationship(id={self.id!r}, "
            f"type={self.relationship_type!r})"
        )
