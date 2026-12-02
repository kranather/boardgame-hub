"""use the right column types: a date for the token expiry, a uuid for the group

Revision ID: 4f5a6b7c8d9e
Revises: 3e4f5a6b7c8d
Create Date: 2026-12-03

Two columns held something other than what they meant (F4-17):

1. email_verification_tokens.expires_at was text with an ISO date inside:
   now timestamptz, so the database compares and sorts it as a date and the
   application stops parsing a string.
2. users.preferred_group_id was text with a group id inside: now uuid, with a
   foreign key to playgroups.id ON DELETE SET NULL (a deleted group stops
   being anybody's favourite, by itself).

Data that cannot be converted is not worth keeping, and nothing else depends
on it, so instead of failing the migration removes it:

- a verification token whose expiry is not an ISO date is deleted (the
  application could not read it either; the user asks for a new link);
- a preferred_group_id that is not a uuid, or that names a group that no
  longer exists, becomes NULL (no favourite group, the same as before the
  user ever chose one).

The number of rows changed is logged; no ids and no emails. Read-only checks
to run on a database before deploying, to see what it would change:

    SELECT count(*) FROM email_verification_tokens
    WHERE expires_at !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}';

    SELECT
      count(*) FILTER (WHERE preferred_group_id IS NOT NULL) AS chosen,
      count(*) FILTER (WHERE preferred_group_id !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$') AS not_a_uuid,
      count(*) FILTER (WHERE preferred_group_id ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        AND NOT EXISTS (SELECT 1 FROM playgroups g WHERE g.id::text = lower(users.preferred_group_id))) AS group_gone
    FROM users;
"""
import logging

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


revision = "4f5a6b7c8d9e"
down_revision = "3e4f5a6b7c8d"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")

ISO_DATE = "^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}"
UUID_RE = "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"


def upgrade() -> None:
    conn = op.get_bind()

    # --- email_verification_tokens.expires_at: text -> timestamptz ---
    removed = conn.execute(
        sa.text(f"DELETE FROM email_verification_tokens WHERE expires_at !~ '{ISO_DATE}'")
    ).rowcount
    if removed:
        logger.warning("F4-17: %d verification token(s) with an unreadable expiry deleted", removed)
    op.alter_column(
        "email_verification_tokens",
        "expires_at",
        existing_type=sa.String(),
        type_=sa.DateTime(timezone=True),
        existing_nullable=False,
        postgresql_using="expires_at::timestamptz",
    )

    # --- users.preferred_group_id: text -> uuid, with a foreign key ---
    cleared = conn.execute(
        sa.text(
            "UPDATE users SET preferred_group_id = NULL WHERE preferred_group_id IS NOT NULL "
            f"AND (preferred_group_id !~* '{UUID_RE}' "
            "     OR NOT EXISTS (SELECT 1 FROM playgroups g WHERE g.id::text = lower(users.preferred_group_id)))"
        )
    ).rowcount
    if cleared:
        logger.warning("F4-17: %d favourite group(s) that no longer exist or were not ids cleared", cleared)
    op.alter_column(
        "users",
        "preferred_group_id",
        existing_type=sa.Text(),
        type_=UUID(as_uuid=True),
        existing_nullable=True,
        postgresql_using="preferred_group_id::uuid",
    )
    op.create_foreign_key(
        "fk_users_preferred_group_id", "users", "playgroups",
        ["preferred_group_id"], ["id"], ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_preferred_group_id", "users", type_="foreignkey")
    op.alter_column(
        "users",
        "preferred_group_id",
        existing_type=UUID(as_uuid=True),
        type_=sa.Text(),
        existing_nullable=True,
        postgresql_using="preferred_group_id::text",
    )
    # back to the ISO text the application wrote before: 2026-12-03T10:00:00.000000+00:00
    op.alter_column(
        "email_verification_tokens",
        "expires_at",
        existing_type=sa.DateTime(timezone=True),
        type_=sa.String(),
        existing_nullable=False,
        postgresql_using=(
            "to_char(expires_at AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US') || '+00:00'"
        ),
    )
