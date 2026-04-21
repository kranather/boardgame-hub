"""flip default of google_calendar_integration_enabled to false

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-04-19

Google Calendar is opt-in: newly created users must start with the integration
off. Flip the column's server_default from true to false so any future INSERT
that omits the column — or a code path that bypasses the ORM — lands on the
safe default. Existing users are left untouched.
"""
from alembic import op
import sqlalchemy as sa


revision = "d5e6f7a8b9c0"
down_revision = "c4d5e6f7a8b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "users",
        "google_calendar_integration_enabled",
        server_default=sa.text("false"),
    )


def downgrade() -> None:
    op.alter_column(
        "users",
        "google_calendar_integration_enabled",
        server_default=sa.text("true"),
    )
