"""add unique index on boardgames.bgg_id

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-04-13

This migration adds a partial unique index on boardgames.bgg_id (WHERE bgg_id IS NOT NULL)
to prevent duplicate game records when multiple users concurrently import the same BGG game.

IMPORTANT: Before running this migration on an existing database, check for and resolve
any existing duplicates with:
  SELECT bgg_id, COUNT(*), array_agg(id) FROM boardgames
  WHERE bgg_id IS NOT NULL
  GROUP BY bgg_id HAVING COUNT(*) > 1;
"""
from alembic import op, context

revision = 'e1f2a3b4c5d6'
down_revision = 'd0e1f2a3b4c5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # CONCURRENTLY avoids locking the table during index creation (safe in production).
    # The partial index (WHERE bgg_id IS NOT NULL) allows multiple rows with bgg_id = NULL.
    with context.get_context().autocommit_block():
        op.execute(
            "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS boardgames_bgg_id_unique "
            "ON boardgames(bgg_id) WHERE bgg_id IS NOT NULL"
        )


def downgrade() -> None:
    with context.get_context().autocommit_block():
        op.execute("DROP INDEX IF EXISTS boardgames_bgg_id_unique")
