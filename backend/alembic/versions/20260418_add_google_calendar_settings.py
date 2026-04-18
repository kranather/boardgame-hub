"""add google calendar settings columns to users

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-04-18

Adds per-user state for the Google Calendar push integration:
- google_calendar_id                     id of the calendar created by the
                                         app on the user's Google account
                                         (null until the first session
                                         triggers lazy creation).
- google_calendar_name                   summary shown to the user in
                                         Google Calendar — user-editable.
- google_calendar_integration_enabled    kill switch; when false we skip
                                         all Google Calendar writes for
                                         this user.
"""
from alembic import op
import sqlalchemy as sa


revision = "c4d5e6f7a8b9"
down_revision = "b3c4d5e6f7a8"
branch_labels = None
depends_on = None


_DEFAULT_CALENDAR_NAME = "BoardGameHub - Sessions"


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("google_calendar_id", sa.Text(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "google_calendar_name",
            sa.Text(),
            nullable=False,
            server_default=_DEFAULT_CALENDAR_NAME,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "google_calendar_integration_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "google_calendar_integration_enabled")
    op.drop_column("users", "google_calendar_name")
    op.drop_column("users", "google_calendar_id")
