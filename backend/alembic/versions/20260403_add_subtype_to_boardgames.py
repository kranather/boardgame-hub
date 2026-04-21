"""add subtype to boardgames

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-04-03
"""
from alembic import op
import sqlalchemy as sa

revision = 'e5f6a7b8c9d0'
down_revision = 'd4e5f6a7b8c9'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'boardgames',
        sa.Column('subtype', sa.String(), nullable=True, server_default='boardgame'),
    )


def downgrade():
    op.drop_column('boardgames', 'subtype')
