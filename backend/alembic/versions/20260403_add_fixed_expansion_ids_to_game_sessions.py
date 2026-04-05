"""add fixed_expansion_ids to game_sessions

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-04-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'a7b8c9d0e1f2'
down_revision = 'f6a7b8c9d0e1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'gamesessions',
        sa.Column('fixed_expansion_ids', postgresql.JSONB(), nullable=True),
    )


def downgrade():
    op.drop_column('gamesessions', 'fixed_expansion_ids')
