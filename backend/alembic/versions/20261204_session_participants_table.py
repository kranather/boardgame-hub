"""the participants of a session become a table

Revision ID: 1a2b3c4d5e6f
Revises: 0f1a2b3c4d5e
Create Date: 2026-12-04

gamesessions.participants was a JSONB list (F6-01b). Now:

    session_participants  (gamesession_id, user_id) primary key, position,
                          status, responded_at

with foreign keys (a deleted session or user takes its rows with it), a check
on the status and an index on the user. `position` keeps the order of the
list (the creator first), which the pages show. The JSONB column and its GIN
index (F4-15) are dropped: "the sessions of a user" is a plain join now, and
two requests no longer overwrite each other's change to the same list.

The app role gets the table through the default privileges set by
0f1a2b3c4d5e (docs/database/README.md).

Participants that name a user that does not exist (deleted long ago) are not
copied: the foreign key would refuse them and nobody can use them. Their
number is logged. Read-only check, to run before deploying:

    SELECT count(*) AS participants_without_user
    FROM gamesessions s, jsonb_array_elements(s.participants) p
    WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = (p->>'user_id')::uuid);

downgrade() puts the list back into the JSONB column (with its index and type
check) and drops the table.
"""
import logging

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "1a2b3c4d5e6f"
down_revision = "0f1a2b3c4d5e"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    op.create_table(
        "session_participants",
        sa.Column("gamesession_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("gamesession_id", "user_id"),
        sa.ForeignKeyConstraint(
            ["gamesession_id"], ["gamesessions.id"],
            name="fk_session_participants_gamesession_id", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_session_participants_user_id", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'declined')", name="ck_session_participants_status"
        ),
    )
    op.create_index("ix_session_participants_user_id", "session_participants", ["user_id"])

    conn = op.get_bind()
    # WITH ORDINALITY: the place in the list, kept as position (0 = first)
    conn.execute(sa.text("""
        INSERT INTO session_participants (gamesession_id, user_id, position, status, responded_at)
        SELECT s.id, (p.value->>'user_id')::uuid, p.ordinality - 1, p.value->>'status',
               (p.value->>'responded_at')::timestamptz
        FROM gamesessions s, jsonb_array_elements(s.participants) WITH ORDINALITY AS p(value, ordinality)
        WHERE EXISTS (SELECT 1 FROM users u WHERE u.id = (p.value->>'user_id')::uuid)
        ON CONFLICT DO NOTHING
    """))
    lost = conn.execute(sa.text("""
        SELECT (SELECT coalesce(sum(jsonb_array_length(participants)), 0) FROM gamesessions)
             - (SELECT count(*) FROM session_participants)
    """)).scalar()
    if lost:
        logger.warning("F6-01b: %s participant(s) of users that no longer exist were not copied", lost)

    op.drop_index("ix_gamesessions_participants_gin", table_name="gamesessions")
    op.drop_column("gamesessions", "participants")


def downgrade() -> None:
    op.add_column("gamesessions", sa.Column("participants", JSONB(), nullable=False, server_default="[]"))
    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE gamesessions s SET participants = coalesce((
            SELECT jsonb_agg(jsonb_build_object(
                'user_id', p.user_id, 'status', p.status,
                'responded_at', to_char(p.responded_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"+00:00"'))
                ORDER BY p.position)
            FROM session_participants p WHERE p.gamesession_id = s.id), '[]'::jsonb)
    """))
    op.alter_column("gamesessions", "participants", server_default=None)
    op.create_check_constraint(
        "gamesessions_participants_jsonb_type_chk", "gamesessions", "jsonb_typeof(participants) = 'array'"
    )
    op.create_index(
        "ix_gamesessions_participants_gin", "gamesessions", ["participants"],
        postgresql_using="gin", postgresql_ops={"participants": "jsonb_path_ops"},
    )
    op.drop_table("session_participants")
