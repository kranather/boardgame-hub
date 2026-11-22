"""enforce case-insensitive email uniqueness and store emails lowercased

Revision ID: 0a1b2c3d4e5f
Revises: f7a8b9c0d1e2
Create Date: 2026-11-22

Registration stored emails as typed ("Mario@Example.com") while Google
sign-in looks users up by the lowercase address returned by Google, so the
same person could end up with two accounts, and email login was
case-sensitive. The application now normalizes emails to lowercase
(helper_service.normalize_email); this migration:

1. refuses to run if two users have emails differing only by case
   (they must be merged/resolved by hand first — nothing is modified);
2. lowercases users.email and email_verification_tokens.email
   (verification tokens are disposable: case-variant duplicates are
   dropped, keeping the one that expires last);
3. replaces the plain UNIQUE constraint users_email_key with a unique
   index on lower(email), mirroring ix_users_nickname_lower.

Pre-check query (read-only) to run on a database before deploying:

    SELECT lower(email) AS email, count(*), array_agg(id) AS user_ids
    FROM users GROUP BY lower(email) HAVING count(*) > 1;
"""
from alembic import op
import sqlalchemy as sa


revision = "0a1b2c3d4e5f"
down_revision = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    duplicates = conn.execute(
        sa.text(
            "SELECT array_agg(id::text ORDER BY created_at) AS user_ids "
            "FROM users GROUP BY lower(email) HAVING count(*) > 1"
        )
    ).fetchall()
    if duplicates:
        # Only user ids in the message: CI logs must not contain emails.
        groups = "; ".join(", ".join(row.user_ids) for row in duplicates)
        raise RuntimeError(
            f"{len(duplicates)} email(s) are shared by several users when "
            f"compared case-insensitively (user ids per email: {groups}). "
            "Resolve them manually, then re-run the migration."
        )

    op.execute(
        """
        DELETE FROM email_verification_tokens t
        USING email_verification_tokens keep
        WHERE lower(t.email) = lower(keep.email)
          AND t.token <> keep.token
          AND (t.expires_at, t.token) < (keep.expires_at, keep.token)
        """
    )
    op.execute(
        "UPDATE email_verification_tokens SET email = lower(email) "
        "WHERE email <> lower(email)"
    )
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")

    op.drop_constraint("users_email_key", "users", type_="unique")
    op.execute("CREATE UNIQUE INDEX ix_users_email_lower ON users (lower(email))")


def downgrade() -> None:
    # Emails stay lowercased: the original casing is not recoverable.
    op.execute("DROP INDEX IF EXISTS ix_users_email_lower")
    op.create_unique_constraint("users_email_key", "users", ["email"])
