import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class OAuthTokenTable(Base):
    """OAuth refresh / access tokens per (user, provider).

    refresh_token_enc and access_token_enc hold Fernet ciphertext —
    encryption/decryption is handled by app.helpers.token_crypto.
    """
    __tablename__ = "oauth_tokens"

    user_id:          Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    provider:         Mapped[str]           = mapped_column(Text, primary_key=True)
    refresh_token_enc:Mapped[bytes]         = mapped_column(LargeBinary, nullable=False)
    access_token_enc: Mapped[bytes | None]  = mapped_column(LargeBinary, nullable=True)
    access_token_exp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at:       Mapped[datetime]      = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
