"""add task-scoped validation finding provenance

Revision ID: b71e26c4a039
Revises: 9a4f6c2d81be
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "b71e26c4a039"
down_revision: Union[str, Sequence[str], None] = "9a4f6c2d81be"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_observations_id_task_id",
        "observations",
        ["id", "task_id"],
    )
    op.create_unique_constraint(
        "uq_validation_findings_id_task_id",
        "validation_findings",
        ["id", "task_id"],
    )
    op.create_table(
        "validation_finding_observations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "finding_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "observation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("relationship_type", sa.String(length=255), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["finding_id", "task_id"],
            ["validation_findings.id", "validation_findings.task_id"],
            name="fk_finding_observations_finding_task",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["observation_id", "task_id"],
            ["observations.id", "observations.task_id"],
            name="fk_finding_observations_observation_task",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
            name="pk_validation_finding_observations",
        ),
        sa.UniqueConstraint(
            "finding_id",
            "observation_id",
            name="uq_finding_observations_finding_observation",
        ),
    )
    op.create_index(
        "ix_finding_observations_task_id",
        "validation_finding_observations",
        ["task_id"],
        unique=False,
    )
    op.create_index(
        "ix_finding_observations_observation_id",
        "validation_finding_observations",
        ["observation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_finding_observations_observation_id",
        table_name="validation_finding_observations",
    )
    op.drop_index(
        "ix_finding_observations_task_id",
        table_name="validation_finding_observations",
    )
    op.drop_table("validation_finding_observations")
    op.drop_constraint(
        "uq_validation_findings_id_task_id",
        "validation_findings",
        type_="unique",
    )
    op.drop_constraint(
        "uq_observations_id_task_id",
        "observations",
        type_="unique",
    )
