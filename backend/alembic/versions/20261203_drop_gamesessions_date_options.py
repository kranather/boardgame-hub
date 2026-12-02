"""drop the legacy column gamesessions.date_options

Revision ID: 5a6b7c8d9e0f
Revises: 4f5a6b7c8d9e
Create Date: 2026-12-03

The date choices of a session live in date_poll (options and votes). The
older column date_options is never read, and nothing writes it any more: the
field it came from was never filled. This drops it (F4-18).

The migration refuses to run, changing nothing, if some session has date
options only there (date_options not empty and no date_poll): that would be
real data, lost. Where both exist, date_options is a copy of what date_poll
holds, and it goes. Read-only check to run on a database before deploying:

    SELECT
      count(*) FILTER (WHERE date_options IS NOT NULL
                         AND date_options <> '[]'::jsonb) AS filled,
      count(*) FILTER (WHERE date_options IS NOT NULL
                         AND date_options <> '[]'::jsonb
                         AND date_poll IS NULL) AS only_there
    FROM gamesessions;

only_there must be 0. The downgrade puts the column back, empty.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "5a6b7c8d9e0f"
down_revision = "4f5a6b7c8d9e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    only_there = conn.execute(
        sa.text(
            "SELECT count(*) FROM gamesessions WHERE date_options IS NOT NULL "
            "AND date_options <> '[]'::jsonb AND date_poll IS NULL"
        )
    ).scalar_one()
    if only_there:
        raise RuntimeError(
            f"{only_there} session(s) have date options only in gamesessions.date_options "
            "(no date_poll). Nothing was changed. Decide what to do with them, then run "
            "the migration again (the query is in the docstring of this migration)."
        )
    op.drop_column("gamesessions", "date_options")


def downgrade() -> None:
    op.add_column("gamesessions", sa.Column("date_options", JSONB(), nullable=True))
