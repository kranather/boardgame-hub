"""add TIE_BREAK value to gamesessionstate enum

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0
Create Date: 2026-04-20
"""
from alembic import op


revision = "e6f7a8b9c0d1"
down_revision = "d5e6f7a8b9c0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL requires AUTOCOMMIT to add values to an existing enum
    op.execute("ALTER TYPE gamesessionstate ADD VALUE IF NOT EXISTS 'TIE_BREAK'")
    op.execute("ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS 'SESSION_TIE_BREAK'")
    op.execute("ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS 'SESSION_CLOSED'")


def downgrade() -> None:
    # Removing enum values is not supported in PostgreSQL without recreating the type
    pass
