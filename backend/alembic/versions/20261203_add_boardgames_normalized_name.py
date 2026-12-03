"""add boardgames.normalized_name, indexed, for the name deduplication

Revision ID: 6b7c8d9e0f1a
Revises: 5a6b7c8d9e0f
Create Date: 2026-12-03

To decide whether a game being added is one already in the catalogue, the
application compared normalized names ("Carcassonne 2nd Edition" and
"Carcassonne" are both "carcassonne"). It read the whole catalogue and
normalized every name, for every game imported (F1-11). Now the normalized
name is a column with an index, written when the game is created, and the
lookup is one indexed query (F4-05).

The existing rows are filled here with a frozen copy of normalize_game_name
(app/helpers/helper_game_service.py) as it is today: a migration must give
the same result whenever it runs, even if the application function changes
later. If it does change, the column must be recomputed by a new migration.
"""
import re
import unicodedata

from alembic import op
import sqlalchemy as sa


revision = "6b7c8d9e0f1a"
down_revision = "5a6b7c8d9e0f"
branch_labels = None
depends_on = None


def _normalize_game_name(name: str) -> str:
    """Copy of helper_game_service.normalize_game_name on 2026-12-03."""
    normalized = name.lower()
    normalized = (
        unicodedata.normalize("NFKD", normalized).encode("ASCII", "ignore").decode("ASCII")
    )
    normalized = re.sub(r"[^a-z0-9\s]", "", normalized)
    normalized = re.sub(
        r"\b(edition|ed|deluxe|anniversary|collector|revised|second|third|2nd|3rd)\b",
        "",
        normalized,
    )
    return re.sub(r"\s+", " ", normalized).strip()


def upgrade() -> None:
    op.add_column("boardgames", sa.Column("normalized_name", sa.Text(), nullable=True))

    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, canonical_name FROM boardgames")).all()
    if rows:
        conn.execute(
            sa.text("UPDATE boardgames SET normalized_name = :n WHERE id = :id"),
            [{"id": row.id, "n": _normalize_game_name(row.canonical_name)} for row in rows],
        )

    op.alter_column("boardgames", "normalized_name", existing_type=sa.Text(), nullable=False)
    op.create_index("ix_boardgames_normalized_name", "boardgames", ["normalized_name"])


def downgrade() -> None:
    op.drop_index("ix_boardgames_normalized_name", table_name="boardgames")
    op.drop_column("boardgames", "normalized_name")
