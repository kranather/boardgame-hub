from pydantic import BaseModel, EmailStr


class EmailVerificationTokenDb(BaseModel):
    """
    Represents a one-time-use email verification token stored in the database.

    Fields:
        token:      The secure random token (URL-safe, 43 chars).
        email:      The email address of the user to verify.
        expires_at: ISO-8601 timestamp after which the token is no longer valid.
    """

    token: str
    email: EmailStr
    expires_at: str