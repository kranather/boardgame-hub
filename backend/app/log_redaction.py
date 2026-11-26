"""Keep secrets and personal data out of the logs (F7-04).

The policy is in docs/LOGGING.md. In short: the code never logs passwords,
tokens, cookies, request bodies or email addresses (use the user id). This
module is the safety net for what slips through anyway, typically text that
comes from somewhere else: exception messages of libraries, error bodies of
external APIs, and the access log of uvicorn, which prints the full URL with
the query string (``/api/auth/verify-email?token=...``,
``/api/calendar/feed.ics?token=...``, ``/api/auth/google/callback?code=...``).

It wraps the log record factory, so every record is redacted when it is
created: it works for every logger and every handler (console, journald,
Seq), with no filter to remember on each one.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"

# Query parameters (and form fields) whose value is a secret.
_SENSITIVE_PARAMS = (
    "token", "code", "state", "id_token", "access_token", "refresh_token",
    "client_secret", "password", "api_key", "apikey", "key",
)

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # ?token=abc / &code=abc
    (
        re.compile(r"([?&](?:%s)=)[^&#\s'\"]+" % "|".join(_SENSITIVE_PARAMS), re.IGNORECASE),
        r"\1" + REDACTED,
    ),
    # Authorization: Bearer <token>
    (re.compile(r"(\bbearer\s+)[A-Za-z0-9._~+/=-]+", re.IGNORECASE), r"\1" + REDACTED),
    # JWTs (ours and Google id_tokens)
    (re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*"), REDACTED),
    # Google OAuth access and refresh tokens
    (re.compile(r"\bya29\.[A-Za-z0-9._-]+"), REDACTED),
    (re.compile(r"\b1//[A-Za-z0-9._-]+"), REDACTED),
    # email addresses
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"), "[EMAIL]"),
)


def redact(text: str) -> str:
    """Replace secrets and email addresses in ``text``."""
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def _redact_arg(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    # Objects (exceptions, URLs, ...) are formatted with %s: if their text
    # contains something to hide, log the redacted text instead.
    text = str(value)
    cleaned = redact(text)
    return value if cleaned == text else cleaned


def redact_record(record: logging.LogRecord) -> logging.LogRecord:
    """Redact message, arguments, traceback and stack of ``record`` in place."""
    if isinstance(record.msg, str):
        record.msg = redact(record.msg)
    elif not record.args:
        # logger.error(exc): the message is an object
        record.msg = _redact_arg(record.msg)

    if isinstance(record.args, Mapping):
        record.args = {key: _redact_arg(value) for key, value in record.args.items()}
    elif isinstance(record.args, tuple):
        # uvicorn's access formatter unpacks these: keep the tuple shape
        record.args = tuple(_redact_arg(value) for value in record.args)

    if record.exc_info and not record.exc_text:
        # Formatter.format() uses exc_text when it is already set.
        record.exc_text = logging.Formatter().formatException(record.exc_info)
    if record.exc_text:
        record.exc_text = redact(record.exc_text)
    if record.stack_info:
        record.stack_info = redact(record.stack_info)
    return record


def install_log_redaction() -> None:
    """Redact every log record from now on (idempotent)."""
    current = logging.getLogRecordFactory()
    if getattr(current, "_bgh_redacting", False):
        return

    def factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        return redact_record(current(*args, **kwargs))

    factory._bgh_redacting = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(factory)
