"""add oauth_tokens table

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-04-18

Stores OAuth refresh / access tokens for each (user, provider) pair.
Refresh tokens are required so the app can call provider APIs (e.g.
Google Calendar) on the user's behalf while they are offline. Tokens
are encrypted at rest using Fernet — see app/helpers/token_crypto.py.
"""
import os
from urllib.parse import unquote, urlparse

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


revision = "b3c4d5e6f7a8"
down_revision = "a2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "oauth_tokens",
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("provider", sa.Text(), primary_key=True, nullable=False),
        sa.Column("refresh_token_enc", sa.LargeBinary(), nullable=False),
        sa.Column("access_token_enc", sa.LargeBinary(), nullable=True),
        sa.Column("access_token_exp", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    # The migration connection runs as the role in DATABASE_URL_MIGRATIONS;
    # the app connects as a different role (from DATABASE_URL_APP). Because
    # ALTER DEFAULT PRIVILEGES only fires for tables created by the role that
    # set it, tables created here do not inherit privileges for the app role —
    # so we grant explicitly. The target role is derived from DATABASE_URL_APP
    # at migration time, keeping this portable across environments.
    app_url = os.environ.get("DATABASE_URL_APP", "")
    app_role = unquote(urlparse(app_url).username or "") if app_url else ""
    if app_role:
        quoted = app_role.replace('"', '""')
        op.execute(
            f'GRANT SELECT, INSERT, UPDATE, DELETE ON oauth_tokens TO "{quoted}"'
        )


def downgrade() -> None:
    op.drop_table("oauth_tokens")
