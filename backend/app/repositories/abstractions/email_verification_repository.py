from abc import ABC, abstractmethod
from app.repositories.models.email_verification_repo import EmailVerificationTokenDb


class EmailVerificationRepository(ABC):

    @abstractmethod
    async def save_token(self, token_data: EmailVerificationTokenDb) -> None:
        """Persist a new verification token, replacing any existing one for that email."""
        pass

    @abstractmethod
    async def get_by_token(self, token: str) -> EmailVerificationTokenDb | None:
        """Return the token record, or None if it does not exist."""
        pass

    @abstractmethod
    async def delete_token(self, token: str) -> None:
        """Remove a token after it has been consumed (one-time use)."""
        pass

    @abstractmethod
    async def delete_by_email(self, email: str) -> None:
        """Delete the pending verification token of `email`, if any (F6-06)."""
        pass
