"""add GIN indexes on the JSONB columns searched with @>

Revision ID: 2d3e4f5a6b7c
Revises: 1c2d3e4f5a6b
Create Date: 2026-12-03

The lists of "my groups", "my sessions", "who shares a group with whom" and the
lookup of an invitation code all search inside a JSONB array with the
containment operator (@>), for example members @> '[{"user_id": "..."}]'. With
no index PostgreSQL reads every row; these GIN indexes (jsonb_path_ops, the
smallest and fastest kind for @>) let it go straight to the rows (F4-15):

    ix_playgroups_members_gin        playgroups.members
    ix_playgroups_invitations_gin    playgroups.invitations
    ix_gamesessions_participants_gin gamesessions.participants

CREATE INDEX CONCURRENTLY does not block writes while it builds (it cannot run
in a transaction, hence the autocommit block). If it is interrupted it leaves an
INVALID index that IF NOT EXISTS would then skip: so an invalid index of these
names is dropped first, and the migration can simply be run again.
"""
from alembic import context, op
import sqlalchemy as sa


revision = "2d3e4f5a6b7c"
down_revision = "1c2d3e4f5a6b"
branch_labels = None
depends_on = None

# (index name, table, column)
INDEXES = [
    ("ix_playgroups_members_gin", "playgroups", "members"),
    ("ix_playgroups_invitations_gin", "playgroups", "invitations"),
    ("ix_gamesessions_participants_gin", "gamesessions", "participants"),
]


def upgrade() -> None:
    conn = op.get_bind()
    with context.get_context().autocommit_block():
        for name, table, column in INDEXES:
            invalid = conn.execute(
                sa.text(
                    "SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
                    "WHERE c.relname = :name AND NOT i.indisvalid"
                ),
                {"name": name},
            ).first()
            if invalid:
                op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} "
                f"ON {table} USING gin ({column} jsonb_path_ops)"
            )


def downgrade() -> None:
    with context.get_context().autocommit_block():
        for name, _table, _column in reversed(INDEXES):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
