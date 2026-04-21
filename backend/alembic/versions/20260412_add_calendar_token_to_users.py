"""add calendar_token to users

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-04-12
"""
from alembic import op
import sqlalchemy as sa

revision = 'd0e1f2a3b4c5'
down_revision = 'c9d0e1f2a3b4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('calendar_token', sa.Text(), nullable=True))
    op.create_index('ix_users_calendar_token', 'users', ['calendar_token'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_users_calendar_token', table_name='users')
    op.drop_column('users', 'calendar_token')
