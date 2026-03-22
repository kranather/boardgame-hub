import resend
from app.templates.emails.welcome import WELCOME_EMAIL_BODY, WELCOME_EMAIL_SUBJECT
from app.config import EMAIL_API_TOKEN, SENDER_EMAIL_FROM

class EmailService:
    """
    Centralises all outgoing email logic.
    Each public method maps to a specific transactional email type.
    """

    def __init__(self) -> None:
        resend.api_key = EMAIL_API_TOKEN

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def send_welcome_email(self, *, to: str, nickname: str, verification_url: str) -> None:
        """
        Send a welcome email to a newly registered user.

        Args:
            to:   Recipient email address.
            name: Display name used to personalise the email body.
        """
        html = WELCOME_EMAIL_BODY.format(nickname=nickname, verification_url=verification_url)

        self._send(
            to=to,
            subject=WELCOME_EMAIL_SUBJECT,
            html=html,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _send(self, *, to: str, subject: str, html: str) -> None:
        """
        Low-level wrapper around the Resend API call.
        Keeping it separate makes it easy to mock in tests and to add
        retry logic, logging, or error handling in one place later.
        """
        
        if SENDER_EMAIL_FROM == None:
            raise Exception("sender email address None in configuration!")
        
        resend.Emails.send(
            {
                "from": SENDER_EMAIL_FROM,
                "to": to,
                "subject": subject,
                "html": html,
            }
        )