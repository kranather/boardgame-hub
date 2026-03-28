"""rename best_player_count to player_count and change type to JSONB

Revision ID: a1b2c3d4e5f6
Revises: 18d264f81b0c
Create Date: 2026-03-28

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '18d264f81b0c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new JSONB column
    op.add_column('boardgames', sa.Column('player_count', postgresql.JSONB(), nullable=True))

    # Migrate existing data: convert int[] to {n: "Best"} for each value
    op.execute("""
        UPDATE boardgames
        SET player_count = (
            SELECT jsonb_object_agg(val::text, 'Best')
            FROM unnest(best_player_count) AS val
        )
        WHERE best_player_count IS NOT NULL AND array_length(best_player_count, 1) > 0
    """)

    # Drop old column
    op.drop_column('boardgames', 'best_player_count')


def downgrade() -> None:
    # Add back the old column
    op.add_column('boardgames', sa.Column('best_player_count', sa.ARRAY(sa.Integer()), nullable=True))

    # Migrate back: extract keys where value is 'Best'
    op.execute("""
        UPDATE boardgames
        SET best_player_count = (
            SELECT array_agg(key::int ORDER BY key::int)
            FROM jsonb_each_text(player_count)
            WHERE value = 'Best'
        )
        WHERE player_count IS NOT NULL
    """)

    op.drop_column('boardgames', 'player_count')
