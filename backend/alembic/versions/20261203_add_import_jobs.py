"""add the import_jobs table

Revision ID: 7c8d9e0f1a2b
Revises: 6b7c8d9e0f1a
Create Date: 2026-12-03

The progress of a BGG collection import lived in process memory: a restart
lost it, and the user saw "idle" in the middle of an import (F4-06). It is now
one row per user in import_jobs. Nothing to migrate: the jobs in memory are
gone with the process anyway.
"""
import os
from urllib.parse import unquote, urlparse

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "7c8d9e0f1a2b"
down_revision = "6b7c8d9e0f1a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "import_jobs",
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_import_jobs_user_id"),
            primary_key=True,
        ),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("processed", sa.Integer(), nullable=False),
        sa.Column("imported", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("games", JSONB(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # The application connects with another role than the migrations: a new
    # table needs its privileges granted (as in 20260418_add_oauth_tokens_table).
    app_url = os.environ.get("DATABASE_URL_APP", "")
    app_role = unquote(urlparse(app_url).username or "") if app_url else ""
    if app_role:
        quoted = app_role.replace('"', '""')
        op.execute(f'GRANT SELECT, INSERT, UPDATE, DELETE ON import_jobs TO "{quoted}"')


def downgrade() -> None:
    op.drop_table("import_jobs")
