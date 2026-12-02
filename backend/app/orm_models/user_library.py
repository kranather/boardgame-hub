import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class UserLibraryTable(Base):
    __tablename__ = "user_libraries"

    # user_id is the natural primary key — one library per user
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_libraries_user_id"),
        primary_key=True,
    )

    # List of {"boardgame_id": "...", "is_visible": bool, "added_at": "..."}
    games:   Mapped[list]      = mapped_column(JSONB, nullable=False, default=list)