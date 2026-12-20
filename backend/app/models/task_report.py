from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import ReadinessStatus


class TaskReport(Base):
    __tablename__ = "task_reports"
    __table_args__ = (
        Index("ix_task_reports_task_id", "task_id"),
        Index("ix_task_reports_readiness_status", "readiness_status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    readiness_status: Mapped[ReadinessStatus] = mapped_column(
        SAEnum(
            ReadinessStatus,
            name="readiness_status",
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    task: Mapped["Task"] = relationship(back_populates="reports")

    def __repr__(self) -> str:
        return (
            f"TaskReport(id={self.id!r}, task_id={self.task_id!r}, "
            f"status={self.readiness_status!r})"
        )
