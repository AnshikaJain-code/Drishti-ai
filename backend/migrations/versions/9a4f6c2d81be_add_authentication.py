"""add authentication credentials and admin role

Revision ID: 9a4f6c2d81be
Revises: 5285460bd236
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "9a4f6c2d81be"
down_revision: Union[str, Sequence[str], None] = "5285460bd236"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE user_role ADD VALUE 'ADMIN'")
    op.add_column(
        "users",
        sa.Column("password_hash", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    connection = op.get_bind()
    has_admin_users = connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM users WHERE role = 'ADMIN')")
    ).scalar_one()
    if has_admin_users:
        raise RuntimeError(
            "Cannot remove the ADMIN role while administrator accounts exist."
        )

    op.drop_column("users", "password_hash")
    op.execute("ALTER TYPE user_role RENAME TO user_role_with_admin")
    op.execute("CREATE TYPE user_role AS ENUM ('WORKER', 'EXPERT')")
    op.execute(
        "ALTER TABLE users ALTER COLUMN role TYPE user_role "
        "USING role::text::user_role"
    )
    op.execute("DROP TYPE user_role_with_admin")
