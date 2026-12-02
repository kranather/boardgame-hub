"""add the missing foreign keys

Revision ID: 1c2d3e4f5a6b
Revises: 0a1b2c3d4e5f
Create Date: 2026-12-03

Until now the only foreign key was oauth_tokens.user_id -> users.id: sessions
pointed at groups and games, notifications and libraries at users, groups at
their creator, all by id only, so a deleted row left others pointing at
nothing. This adds (F4-14):

    gamesessions.play_group_id      -> playgroups.id  ON DELETE CASCADE
    gamesessions.created_by         -> users.id
    gamesessions.fixed_boardgame_id -> boardgames.id
    gamesessions.final_boardgame_id -> boardgames.id
    notifications.user_id           -> users.id       ON DELETE CASCADE
    user_libraries.user_id          -> users.id       ON DELETE CASCADE
    playgroups.created_by           -> users.id

The ones without ON DELETE refuse to delete the user or the game while
something still points at them: the account deletion (F6-06) hands the groups
and sessions of the user to another admin before deleting the user.

The migration refuses to run if any row points at a row that does not exist
(nothing is modified: PostgreSQL DDL is transactional). The message has the
table, the column and the count, never the ids of the rows. Pre-check
queries (read-only) to run on a database before deploying:

    SELECT 'gamesessions.play_group_id', count(*) FROM gamesessions s
      LEFT JOIN playgroups g ON g.id = s.play_group_id WHERE g.id IS NULL
    UNION ALL SELECT 'gamesessions.created_by', count(*) FROM gamesessions s
      LEFT JOIN users u ON u.id = s.created_by WHERE u.id IS NULL
    UNION ALL SELECT 'gamesessions.fixed_boardgame_id', count(*) FROM gamesessions s
      LEFT JOIN boardgames b ON b.id = s.fixed_boardgame_id
      WHERE s.fixed_boardgame_id IS NOT NULL AND b.id IS NULL
    UNION ALL SELECT 'gamesessions.final_boardgame_id', count(*) FROM gamesessions s
      LEFT JOIN boardgames b ON b.id = s.final_boardgame_id
      WHERE s.final_boardgame_id IS NOT NULL AND b.id IS NULL
    UNION ALL SELECT 'notifications.user_id', count(*) FROM notifications n
      LEFT JOIN users u ON u.id = n.user_id WHERE u.id IS NULL
    UNION ALL SELECT 'user_libraries.user_id', count(*) FROM user_libraries l
      LEFT JOIN users u ON u.id = l.user_id WHERE u.id IS NULL
    UNION ALL SELECT 'playgroups.created_by', count(*) FROM playgroups g
      LEFT JOIN users u ON u.id = g.created_by WHERE u.id IS NULL;

Every row must say 0.
"""
from alembic import op
import sqlalchemy as sa


revision = "1c2d3e4f5a6b"
down_revision = "0a1b2c3d4e5f"
branch_labels = None
depends_on = None

# (constraint name, table, column, referenced table, ON DELETE)
FOREIGN_KEYS = [
    ("fk_gamesessions_play_group_id", "gamesessions", "play_group_id", "playgroups", "CASCADE"),
    ("fk_gamesessions_created_by", "gamesessions", "created_by", "users", None),
    ("fk_gamesessions_fixed_boardgame_id", "gamesessions", "fixed_boardgame_id", "boardgames", None),
    ("fk_gamesessions_final_boardgame_id", "gamesessions", "final_boardgame_id", "boardgames", None),
    ("fk_notifications_user_id", "notifications", "user_id", "users", "CASCADE"),
    ("fk_user_libraries_user_id", "user_libraries", "user_id", "users", "CASCADE"),
    ("fk_playgroups_created_by", "playgroups", "created_by", "users", None),
]


def upgrade() -> None:
    conn = op.get_bind()

    orphans = []
    for _name, table, column, target, _ondelete in FOREIGN_KEYS:
        count = conn.execute(
            sa.text(
                f"SELECT count(*) FROM {table} c LEFT JOIN {target} p ON p.id = c.{column} "
                f"WHERE c.{column} IS NOT NULL AND p.id IS NULL"
            )
        ).scalar_one()
        if count:
            orphans.append(f"{table}.{column}: {count}")
    if orphans:
        raise RuntimeError(
            "Rows point at rows that do not exist (" + "; ".join(orphans) + "). "
            "Nothing was changed. Fix or delete those rows by hand, then run the "
            "migration again (the query is in the docstring of this migration)."
        )

    for name, table, column, target, ondelete in FOREIGN_KEYS:
        op.create_foreign_key(name, table, target, [column], ["id"], ondelete=ondelete)


def downgrade() -> None:
    for name, table, _column, _target, _ondelete in reversed(FOREIGN_KEYS):
        op.drop_constraint(name, table, type_="foreignkey")
