from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.orm_models.base import Base


class EmailVerificationTokenTable(Base):
    __tablename__ = "email_verification_tokens"

    # The token is the natural primary key — it is unique by construction
    # (secrets.token_urlsafe(32)) and is the only field used for lookups
    token:      Mapped[str] = mapped_column(Text, primary_key=True)
    email:      Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)