"""members and invitations of a group become tables

Revision ID: 9e0f1a2b3c4d
Revises: 8d9e0f1a2b3c
Create Date: 2026-12-04

playgroups.members and playgroups.invitations were JSONB lists (F6-01a). Now:

    playgroup_members      (playgroup_id, user_id) primary key, role, joined_at,
                           preferred_color
    playgroup_invitations  id, playgroup_id, code, created_by, created_at, used,
                           used_by

with foreign keys (a deleted group or user takes its rows with it; a deleted
user who used an invitation leaves it used by nobody), a check on the role, an
index on the user and a partial one on the codes still to use. The two JSONB
columns and their GIN indexes (F4-15) are dropped: the queries they served are
plain joins now, and two requests no longer overwrite each other's change to
the same list.

Rows that name a user that does not exist (a member or an inviter deleted
long ago) are not copied: the foreign key would refuse them and nobody can
use them. Their number is logged. Read-only check, to run before deploying:

    SELECT
      (SELECT count(*) FROM playgroups g, jsonb_array_elements(g.members) m
        WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = (m->>'user_id')::uuid)) AS members_without_user,
      (SELECT count(*) FROM playgroups g, jsonb_array_elements(g.invitations) i
        WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.id = (i->>'created_by')::uuid)) AS invitations_without_user;

downgrade() puts the lists back into the JSONB columns (with their indexes and
type checks) and drops the tables.
"""
import logging

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "9e0f1a2b3c4d"
down_revision = "8d9e0f1a2b3c"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    op.create_table(
        "playgroup_members",
        sa.Column("playgroup_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("preferred_color", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("playgroup_id", "user_id"),
        sa.ForeignKeyConstraint(
            ["playgroup_id"], ["playgroups.id"], name="fk_playgroup_members_playgroup_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_playgroup_members_user_id", ondelete="CASCADE"
        ),
        sa.CheckConstraint("role IN ('admin', 'member')", name="ck_playgroup_members_role"),
    )
    op.create_index("ix_playgroup_members_user_id", "playgroup_members", ["user_id"])

    op.create_table(
        "playgroup_invitations",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("playgroup_id", UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("used_by", UUID(as_uuid=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["playgroup_id"], ["playgroups.id"], name="fk_playgroup_invitations_playgroup_id", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_playgroup_invitations_created_by", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["used_by"], ["users.id"], name="fk_playgroup_invitations_used_by", ondelete="SET NULL"
        ),
    )
    op.create_index("ix_playgroup_invitations_playgroup_id", "playgroup_invitations", ["playgroup_id"])
    op.create_index("ix_playgroup_invitations_created_by", "playgroup_invitations", ["created_by"])
    op.create_index(
        "ix_playgroup_invitations_code_unused",
        "playgroup_invitations",
        ["code"],
        postgresql_where=sa.text("NOT used"),
    )

    conn = op.get_bind()
    conn.execute(sa.text("""
        INSERT INTO playgroup_members (playgroup_id, user_id, role, joined_at, preferred_color)
        SELECT g.id, (m->>'user_id')::uuid, m->>'role', (m->>'joined_at')::timestamptz, m->>'preferred_color'
        FROM playgroups g, jsonb_array_elements(g.members) m
        WHERE EXISTS (SELECT 1 FROM users u WHERE u.id = (m->>'user_id')::uuid)
        ON CONFLICT DO NOTHING
    """))
    conn.execute(sa.text("""
        INSERT INTO playgroup_invitations (id, playgroup_id, code, created_by, created_at, used, used_by)
        SELECT (i->>'id')::uuid, g.id, i->>'code', (i->>'created_by')::uuid,
               (i->>'created_at')::timestamptz, COALESCE((i->>'used')::boolean, false),
               (SELECT u.id FROM users u WHERE u.id = (i->>'used_by')::uuid)
        FROM playgroups g, jsonb_array_elements(g.invitations) i
        WHERE EXISTS (SELECT 1 FROM users u WHERE u.id = (i->>'created_by')::uuid)
        ON CONFLICT DO NOTHING
    """))

    lost_members = conn.execute(sa.text("""
        SELECT (SELECT coalesce(sum(jsonb_array_length(members)), 0) FROM playgroups)
             - (SELECT count(*) FROM playgroup_members)
    """)).scalar()
    lost_invitations = conn.execute(sa.text("""
        SELECT (SELECT coalesce(sum(jsonb_array_length(invitations)), 0) FROM playgroups)
             - (SELECT count(*) FROM playgroup_invitations)
    """)).scalar()
    if lost_members or lost_invitations:
        logger.warning(
            "F6-01a: %s member(s) and %s invitation(s) of users that no longer exist were not copied",
            lost_members, lost_invitations,
        )

    op.drop_index("ix_playgroups_members_gin", table_name="playgroups")
    op.drop_index("ix_playgroups_invitations_gin", table_name="playgroups")
    op.drop_column("playgroups", "members")
    op.drop_column("playgroups", "invitations")


def downgrade() -> None:
    op.add_column("playgroups", sa.Column("members", JSONB(), nullable=False, server_default="[]"))
    op.add_column("playgroups", sa.Column("invitations", JSONB(), nullable=False, server_default="[]"))
    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE playgroups g SET members = coalesce((
            SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object(
                'user_id', m.user_id, 'role', m.role,
                'joined_at', to_char(m.joined_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
                'preferred_color', m.preferred_color)) ORDER BY m.joined_at, m.user_id)
            FROM playgroup_members m WHERE m.playgroup_id = g.id), '[]'::jsonb)
    """))
    conn.execute(sa.text("""
        UPDATE playgroups g SET invitations = coalesce((
            SELECT jsonb_agg(jsonb_build_object(
                'id', i.id, 'code', i.code, 'created_by', i.created_by,
                'created_at', to_char(i.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
                'used', i.used, 'used_by', i.used_by) ORDER BY i.created_at, i.id)
            FROM playgroup_invitations i WHERE i.playgroup_id = g.id), '[]'::jsonb)
    """))
    op.alter_column("playgroups", "members", server_default=None)
    op.alter_column("playgroups", "invitations", server_default=None)
    op.create_check_constraint(
        "playgroups_members_jsonb_type_chk", "playgroups", "jsonb_typeof(members) = 'array'"
    )
    op.create_check_constraint(
        "playgroups_invitations_jsonb_type_chk", "playgroups", "jsonb_typeof(invitations) = 'array'"
    )
    op.create_index(
        "ix_playgroups_members_gin", "playgroups", ["members"],
        postgresql_using="gin", postgresql_ops={"members": "jsonb_path_ops"},
    )
    op.create_index(
        "ix_playgroups_invitations_gin", "playgroups", ["invitations"],
        postgresql_using="gin", postgresql_ops={"invitations": "jsonb_path_ops"},
    )
    op.drop_table("playgroup_invitations")
    op.drop_table("playgroup_members")
