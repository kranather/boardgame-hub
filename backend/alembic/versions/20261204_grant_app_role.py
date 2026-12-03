"""the app role can use the group tables, and every table made from now on

Revision ID: 0f1a2b3c4d5e
Revises: 9e0f1a2b3c4d
Create Date: 2026-12-04

The application connects with its own role (DATABASE_URL_APP), which only
reads and writes; the tables belong to the migrations role. A table made by a
migration is usable by the app only if the database has

    ALTER DEFAULT PRIVILEGES FOR ROLE <migrations> IN SCHEMA public
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO <app>;

(docs/database/README.md). The testing database did not: 9e0f1a2b3c4d made
playgroup_members and playgroup_invitations and the pipeline stopped at the
db-privileges step, with the app role unable to read them.

This migration grants the two tables, and sets that default for the role that
runs the migrations, so a table made by a later migration is granted by itself
(no GRANT to remember in each one, as 20260418_add_oauth_tokens_table and
20261203_add_import_jobs had to). The db-privileges step still checks.

Without DATABASE_URL_APP (local development, tests) it does nothing.
downgrade() takes the default back; the grants on the two tables stay (they
go with the tables).
"""
import os
from urllib.parse import unquote, urlparse

from alembic import op


revision = "0f1a2b3c4d5e"
down_revision = "9e0f1a2b3c4d"
branch_labels = None
depends_on = None

TABLES = ("playgroup_members", "playgroup_invitations")


def _app_role() -> str | None:
    app_url = os.environ.get("DATABASE_URL_APP", "")
    role = unquote(urlparse(app_url).username or "") if app_url else ""
    return '"' + role.replace('"', '""') + '"' if role else None


def upgrade() -> None:
    role = _app_role()
    if role is None:
        return
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO {role}")
    # for the tables the role running this (the migrations role) makes later
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {role}"
    )


def downgrade() -> None:
    role = _app_role()
    if role is None:
        return
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM {role}"
    )
