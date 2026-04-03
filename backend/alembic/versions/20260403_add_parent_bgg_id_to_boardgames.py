"""add parent_bgg_id to boardgames

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-04-03
"""
from alembic import op
import sqlalchemy as sa

revision = 'f6a7b8c9d0e1'
down_revision = 'e5f6a7b8c9d0'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'boardgames',
        sa.Column('parent_bgg_id', sa.String(), nullable=True),
    )


def downgrade():
    op.drop_column('boardgames', 'parent_bgg_id')
