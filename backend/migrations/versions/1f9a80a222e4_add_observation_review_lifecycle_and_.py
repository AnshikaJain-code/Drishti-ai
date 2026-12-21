
"""add observation review lifecycle and extraction metadata

Revision ID: 1f9a80a222e4
Revises: b71e26c4a039
Create Date: 2026-12-20 23:27:30.430523
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "1f9a80a222e4"
down_revision: Union[str, Sequence[str], None] = "b71e26c4a039"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


observation_review_status = postgresql.ENUM(
    "proposed",
    "accepted",
    "rejected",
    "needs_revision",
    "needs_review",
    name="observation_review_status",
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""

    observation_review_status.create(
        op.get_bind(),
        checkfirst=True,
    )

    op.add_column(
        "observations",
        sa.Column(
            "review_status",
            observation_review_status,
            server_default="needs_review",
            nullable=False,
        ),
    )

    op.add_column(
        "observations",
        sa.Column(
            "extraction_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_observations_review_status",
        "observations",
        ["review_status"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        "ix_observations_review_status",
        table_name="observations",
    )

    op.drop_column("observations", "extraction_metadata")
    op.drop_column("observations", "review_status")

    observation_review_status.drop(
        op.get_bind(),
        checkfirst=True,
    )
