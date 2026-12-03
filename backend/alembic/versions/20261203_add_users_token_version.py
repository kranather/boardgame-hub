"""add users.token_version, for "sign out of all devices"

Revision ID: 8d9e0f1a2b3c
Revises: 7c8d9e0f1a2b
Create Date: 2026-12-03

The application token now lasts 30 days and is renewed at every start of the
app (F5-10). To be able to cancel tokens before they expire, each one carries
the user's token_version; "sign out of all devices" raises it and every older
token stops working. Existing users start at 0, and so do the tokens already
issued (they have no version): nobody is logged out by this migration.
"""
from alembic import op
import sqlalchemy as sa


revision = "8d9e0f1a2b3c"
down_revision = "7c8d9e0f1a2b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("users", "token_version")
