from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import RuleSeverity


class ValidationRule(Base):
    __tablename__ = "validation_rules"
    __table_args__ = (
        UniqueConstraint(
            "protocol_id",
            "rule_code",
            name="uq_validation_rule_protocol_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    protocol_id: Mapped[UUID] = mapped_column(
        ForeignKey("task_protocols.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rule_code: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    rule_definition: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )
    severity: Mapped[RuleSeverity] = mapped_column(
        SAEnum(
            RuleSeverity,
            name="rule_severity",
            create_constraint=True,
            validate_strings=True,
        ),
        default=RuleSeverity.WARNING,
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

    protocol: Mapped["TaskProtocol"] = relationship(
        back_populates="validation_rules",
    )
    findings: Mapped[list["ValidationFinding"]] = relationship(
        back_populates="rule",
    )

    def __repr__(self) -> str:
        return (
            f"ValidationRule(id={self.id!r}, rule_code={self.rule_code!r}, "
            f"severity={self.severity!r})"
        )
