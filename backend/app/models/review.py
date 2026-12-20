from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import ReviewDecision


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("ix_reviews_task_id", "task_id"),
        Index("ix_reviews_expert_id", "expert_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    expert_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    decision: Mapped[ReviewDecision] = mapped_column(
        SAEnum(
            ReviewDecision,
            name="review_decision",
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    task: Mapped["Task"] = relationship(back_populates="reviews")
    expert: Mapped["User"] = relationship(
        back_populates="reviews",
        foreign_keys=[expert_id],
    )

    def __repr__(self) -> str:
        return (
            f"Review(id={self.id!r}, task_id={self.task_id!r}, "
            f"decision={self.decision!r})"
        )
