"""enforce case-insensitive nickname uniqueness

Revision ID: f7a8b9c0d1e2
Revises: e6f7a8b9c0d1
Create Date: 2026-04-21

The original schema declared nickname UNIQUE with straight equality, so
"Alice" and "alice" were allowed to coexist. Replace the plain unique
constraint with a functional unique index on lower(nickname) so the
database itself rejects case-variant duplicates; the application looks
up users with ILIKE / lower() matches.
"""
from alembic import op


revision = "f7a8b9c0d1e2"
down_revision = "e6f7a8b9c0d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("users_nickname_key", "users", type_="unique")
    op.execute(
        "CREATE UNIQUE INDEX ix_users_nickname_lower "
        "ON users (lower(nickname))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_users_nickname_lower")
    op.create_unique_constraint("users_nickname_key", "users", ["nickname"])
