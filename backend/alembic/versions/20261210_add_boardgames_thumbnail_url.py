"""boardgames.thumbnail_url: the BGG thumbnail of a game

Revision ID: 3c4d5e6f7a8b
Revises: 2b3c4d5e6f7a
Create Date: 2026-12-10

image_url is the original image uploaded to BGG (about 200-800 KB): the
library grid downloaded it for every card (GH-12). The BGG <thumbnail>
(about 200x150) is now stored too and drawn first. A new nullable column,
no data copied: existing games get their thumbnail at the next BGG import
(collection or single game), which fills the empty fields; until then the
app uses image_url as before.
"""
from alembic import op
import sqlalchemy as sa


revision = "3c4d5e6f7a8b"
down_revision = "2b3c4d5e6f7a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("boardgames", sa.Column("thumbnail_url", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("boardgames", "thumbnail_url")
