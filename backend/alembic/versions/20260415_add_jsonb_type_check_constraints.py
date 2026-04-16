"""add CHECK constraints to enforce JSONB column types

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-04-15

Prevents storing a JSON string (e.g. '"[]"') in columns that must
contain a JSON array or object.  Uses NOT VALID + VALIDATE so the
constraint is added without a full table lock; the VALIDATE pass
acquires only a SHARE UPDATE EXCLUSIVE lock.

IMPORTANT: Before running this migration, fix any existing bad rows:

  -- Find rows where a JSONB column contains a string instead of an array
  SELECT user_id, jsonb_typeof(games) FROM user_libraries
    WHERE jsonb_typeof(games) <> 'array';

  -- Fix them
  UPDATE user_libraries SET games = '[]'::jsonb
    WHERE jsonb_typeof(games) <> 'array';
"""
from alembic import op

revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


# (table, column, expected jsonb type, nullable)
_CONSTRAINTS = [
    # Arrays — NOT NULL
    ("user_libraries", "games", "array", False),
    ("playgroups", "members", "array", False),
    ("playgroups", "invitations", "array", False),
    ("gamesessions", "participants", "array", False),
    ("boardgames", "metadata_sources", "array", False),
    ("users", "oauth_accounts", "array", False),
    # Arrays — nullable
    ("gamesessions", "fixed_expansion_ids", "array", True),
    ("gamesessions", "date_options", "array", True),
    # Objects — nullable
    ("gamesessions", "date_poll", "object", True),
    ("gamesessions", "game_poll", "object", True),
    ("notifications", "data", "object", True),
    ("boardgames", "player_count", "object", True),
    ("users", "notification_settings", "object", True),
]


def _constraint_name(table: str, column: str) -> str:
    return f"{table}_{column}_jsonb_type_chk"


def upgrade() -> None:
    # Step 1 — fix known bad data (safe even if no rows match)
    op.execute(
        "UPDATE user_libraries SET games = games::text::jsonb "
        "WHERE jsonb_typeof(games) = 'string'"
    )

    # Step 2 — add constraints NOT VALID, then validate
    for table, column, expected_type, nullable in _CONSTRAINTS:
        name = _constraint_name(table, column)

        if nullable:
            check_expr = (
                f"{column} IS NULL "
                f"OR jsonb_typeof({column}) = 'null' "
                f"OR jsonb_typeof({column}) = '{expected_type}'"
            )
        else:
            check_expr = f"jsonb_typeof({column}) = '{expected_type}'"

        op.execute(
            f"ALTER TABLE {table} "
            f"ADD CONSTRAINT {name} "
            f"CHECK ({check_expr}) NOT VALID"
        )
        op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {name}")


def downgrade() -> None:
    for table, column, _, _ in _CONSTRAINTS:
        name = _constraint_name(table, column)
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}")
