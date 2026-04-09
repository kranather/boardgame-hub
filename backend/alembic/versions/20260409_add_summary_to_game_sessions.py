"""add summary to game_sessions

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-04-09
"""
from alembic import op
import sqlalchemy as sa

revision = 'b8c9d0e1f2a3'
down_revision = 'a7b8c9d0e1f2'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'gamesessions',
        sa.Column('summary', sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_column('gamesessions', 'summary')
