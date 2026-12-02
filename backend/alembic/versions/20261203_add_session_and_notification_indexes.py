"""add indexes on sessions and notifications

Revision ID: 3e4f5a6b7c8d
Revises: 2d3e4f5a6b7c
Create Date: 2026-12-03

Three queries read these tables all the time and had nothing to use (F4-16):

    ix_gamesessions_play_group_id
        gamesessions(play_group_id): the sessions of a group (filter by group,
        delete of a group's sessions, and the ON DELETE CASCADE of the foreign
        key added in F4-14, which PostgreSQL does not index by itself).
    ix_gamesessions_status_deadline
        gamesessions(status, deadline): the deadline scheduler, every few
        minutes: status = VOTING and deadline already passed, oldest first.
    ix_notifications_user_id_created_at
        notifications(user_id, created_at DESC): the notifications of a user,
        newest first, with a LIMIT. It replaces ix_notifications_user_id, which
        it covers (user_id is its first column), so writes do not pay for two.

Built with CREATE INDEX CONCURRENTLY (no write lock; it cannot run in a
transaction, hence the autocommit block). An index left INVALID by an
interrupted build is dropped and rebuilt, instead of being skipped by
IF NOT EXISTS. The old notifications index is dropped only after the new one
exists.
"""
from alembic import context, op
import sqlalchemy as sa


revision = "3e4f5a6b7c8d"
down_revision = "2d3e4f5a6b7c"
branch_labels = None
depends_on = None

# (index name, CREATE statement without the name)
NEW_INDEXES = [
    ("ix_gamesessions_play_group_id", "ON gamesessions (play_group_id)"),
    ("ix_gamesessions_status_deadline", "ON gamesessions (status, deadline)"),
    ("ix_notifications_user_id_created_at", "ON notifications (user_id, created_at DESC)"),
]
OLD_NOTIFICATIONS_INDEX = "ix_notifications_user_id"


def _create(conn, name: str, definition: str) -> None:
    invalid = conn.execute(
        sa.text(
            "SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "WHERE c.relname = :name AND NOT i.indisvalid"
        ),
        {"name": name},
    ).first()
    if invalid:
        op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} {definition}")


def upgrade() -> None:
    conn = op.get_bind()
    with context.get_context().autocommit_block():
        for name, definition in NEW_INDEXES:
            _create(conn, name, definition)
        op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {OLD_NOTIFICATIONS_INDEX}")


def downgrade() -> None:
    conn = op.get_bind()
    with context.get_context().autocommit_block():
        _create(conn, OLD_NOTIFICATIONS_INDEX, "ON notifications (user_id)")
        for name, _definition in reversed(NEW_INDEXES):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
