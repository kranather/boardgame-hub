"""add group_invite notification types

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-04-09
"""
from alembic import op

revision = 'c9d0e1f2a3b4'
down_revision = 'b8c9d0e1f2a3'
branch_labels = None
depends_on = None


def upgrade():
    # PostgreSQL requires AUTOCOMMIT to add values to an existing enum
    op.execute("ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS 'GROUP_INVITE'")
    op.execute("ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS 'GROUP_INVITE_RESPONSE'")


def downgrade():
    # Removing enum values is not supported in PostgreSQL without recreating the type
    pass
