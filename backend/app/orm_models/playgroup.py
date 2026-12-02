import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Text, DateTime
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class PlayGroupTable(Base):
    __tablename__ = "playgroups"
    # GIN for the containment searches (@>) on the JSONB lists (F4-15)
    __table_args__ = (
        Index("ix_playgroups_members_gin", "members", postgresql_using="gin",
              postgresql_ops={"members": "jsonb_path_ops"}),
        Index("ix_playgroups_invitations_gin", "invitations", postgresql_using="gin",
              postgresql_ops={"invitations": "jsonb_path_ops"}),
    )

    id:          Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name:        Mapped[str]       = mapped_column(Text, nullable=False)
    created_by:  Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", name="fk_playgroups_created_by"), nullable=False)
    created_at:  Mapped[datetime]  = mapped_column(DateTime(timezone=True), nullable=False)

    # List of {"user_id": "...", "role": "...", "joined_at": "..."}
    members:     Mapped[list]      = mapped_column(JSONB, nullable=False, default=list)

    # List of {"id": "...", "code": "...", "created_by": "...", "used": bool, ...}
    invitations: Mapped[list]      = mapped_column(JSONB, nullable=False, default=list)