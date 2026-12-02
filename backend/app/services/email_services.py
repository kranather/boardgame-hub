import asyncio
import html as html_lib
import logging

import resend
from app.templates.emails.welcome import WELCOME_EMAIL_BODY, WELCOME_EMAIL_SUBJECT
from app.config import EMAIL_API_TOKEN, SENDER_EMAIL_FROM

logger = logging.getLogger(__name__)

def _e(value: str) -> str:
    """Escape user-provided text (nicknames, group names) before putting it
    into an HTML email: without this, a nickname like
    `<a href="https://evil">click</a>` became a live link in emails sent to
    other users (F1-13)."""
    return html_lib.escape(value, quote=True)


def _subject(value: str) -> str:
    """Subjects are a single header line: drop CR/LF from user-provided text."""
    return " ".join(value.splitlines())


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

    async def send_welcome_email(self, *, to: str, nickname: str, verification_url: str) -> None:
        """
        Send a welcome email to a newly registered user.

        Args:
            to:   Recipient email address.
            name: Display name used to personalise the email body.
        """
        html = WELCOME_EMAIL_BODY.format(
            nickname=_e(nickname), verification_url=_e(verification_url)
        )

        await self._deliver("welcome", to=to, subject=WELCOME_EMAIL_SUBJECT, html=html)

    async def send_group_invite_email(self, *, to: str, group_name: str, invited_by: str) -> None:
        """Notify an existing user that they've been invited to a group."""
        html = (
            f"<p>Hi,</p>"
            f"<p><strong>{_e(invited_by)}</strong> has invited you to join the group <strong>{_e(group_name)}</strong> on BoardGame Hub.</p>"
            f"<p>Open the app and check your notifications to accept or decline.</p>"
            f"<p>— BoardGame Hub</p>"
        )
        await self._deliver("group_invite", to=to, subject=_subject(f"You've been invited to join {group_name}"), html=html)

    async def send_group_invite_response_email(self, *, to: str, invitee_nickname: str, group_name: str, accepted: bool) -> None:
        """Notify the admin of the invitee's response."""
        action = "accepted" if accepted else "declined"
        html = (
            f"<p>Hi,</p>"
            f"<p><strong>{_e(invitee_nickname)}</strong> has <strong>{action}</strong> your invitation to join <strong>{_e(group_name)}</strong>.</p>"
            f"<p>— BoardGame Hub</p>"
        )
        await self._deliver(
            "group_invite_response", to=to,
            subject=_subject(f"{invitee_nickname} {action} your group invitation"), html=html,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _deliver(self, email_type: str, *, to: str, subject: str, html: str) -> None:
        """Send and log the outcome. Never the recipient (docs/LOGGING.md):
        a failure is re-raised, and logged by the caller with its context.

        The Resend client is synchronous: called directly it would block the
        event loop for the whole round trip, and the app has one worker, so
        every other request would wait (F4-07). It runs in a thread instead;
        the thread keeps the context of the request (RequestId in the logs)."""
        await asyncio.to_thread(self._send, to=to, subject=subject, html=html)
        logger.info("Email %(EmailType)s sent", {"EmailType": email_type})

    def _send(self, *, to: str, subject: str, html: str) -> None:
        """
        Low-level wrapper around the Resend API call.
        Keeping it separate makes it easy to mock in tests and to add
        retry logic, logging, or error handling in one place later.
        Synchronous: `_deliver` runs it in a thread.
        """
        
        if SENDER_EMAIL_FROM is None:
            raise Exception("sender email address None in configuration!")
        
        resend.Emails.send(
            {
                "from": SENDER_EMAIL_FROM,
                "to": to,
                "subject": subject,
                "html": html,
            }
        )