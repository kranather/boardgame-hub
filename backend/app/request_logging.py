"""One log event per request, and unhandled errors with their request (F7-02).

- ``RequestLoggingMiddleware`` (pure ASGI): ``Method``, ``Path`` (the route
  template, never the URL with ids and query), ``StatusCode``, ``ElapsedMs``,
  ``UserId`` when authenticated, ``RequestId``. INFO for 2xx/3xx, WARNING for
  4xx, ERROR for 5xx. ``/api/health`` is not logged.
- ``RequestId``: from the ``X-Request-ID`` header when it is a sane value,
  otherwise generated; returned in the response and attached to every log
  record written while the request runs (``current_request_id``).
- An exception nobody handled is logged once, with its traceback and the
  ``RequestId``, and answered with the same generic 500 as before.

Pure ASGI rather than BaseHTTPMiddleware: the latter runs the endpoint in
another task, so context variables set there would not be seen here.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.requests")

REQUEST_ID_HEADER = "x-request-id"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_NOT_LOGGED = frozenset({"/api/health"})


@dataclass
class RequestContext:
    request_id: str
    # set by get_current_user. A mutable holder, because FastAPI runs sync
    # dependencies in a copy of the context.
    user_id: str | None = None


_current: ContextVar[RequestContext | None] = ContextVar("bgh_request", default=None)


def current_request_id() -> str | None:
    context = _current.get()
    return context.request_id if context else None


def set_current_user_id(user_id: Any) -> None:
    context = _current.get()
    if context is not None:
        context.user_id = str(user_id)


def install_request_id_on_records() -> None:
    """Add ``RequestId`` (and ``UserId`` once authenticated) to every log
    record written during a request (idempotent)."""
    current = logging.getLogRecordFactory()
    if getattr(current, "_bgh_request_id", False):
        return

    def factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        record = current(*args, **kwargs)
        context = _current.get()
        if context is not None:
            record.RequestId = context.request_id
            if context.user_id is not None:
                # the user who made the request; the user an event is about
                # is called TargetUserId (docs/LOGGING.md)
                record.UserId = context.user_id
        return record

    factory._bgh_request_id = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(factory)


def _request_id(scope: Scope) -> str:
    for name, value in scope.get("headers") or []:
        if name == REQUEST_ID_HEADER.encode():
            candidate = value.decode("latin-1").strip()
            if _VALID_REQUEST_ID.match(candidate):
                return candidate
            break
    return uuid.uuid4().hex


def _route_path(scope: Scope) -> str:
    route = scope.get("route")
    path_format = getattr(route, "path_format", None) or getattr(route, "path", None)
    if isinstance(path_format, str):
        return path_format
    # no route matched (404): the path without the query string
    return str(scope.get("path", ""))


def _level(status: int) -> int:
    if status >= 500:
        return logging.ERROR
    if status >= 400:
        return logging.WARNING
    return logging.INFO


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        context = RequestContext(request_id=_request_id(scope))
        token = _current.set(context)
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                response_started = True
                headers = list(message.get("headers", []))
                headers.append((REQUEST_ID_HEADER.encode(), context.request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            logger.exception(
                "Unhandled error on %(Method)s %(Path)s",
                {"Method": scope.get("method"), "Path": _route_path(scope)},
            )
            if response_started:
                raise
            # the same body Starlette sends; handled here so that uvicorn
            # does not log the traceback a second time, without RequestId
            response = PlainTextResponse("Internal Server Error", status_code=500)
            await response(scope, receive, send_with_request_id)
        finally:
            path = _route_path(scope)
            if path not in _NOT_LOGGED:
                elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
                logger.log(
                    _level(status),
                    "HTTP %(Method)s %(Path)s responded %(StatusCode)d in %(ElapsedMs).1f ms",
                    {
                        "Method": scope.get("method"),
                        "Path": path,
                        "StatusCode": status,
                        "ElapsedMs": elapsed_ms,
                    },
                )
            _current.reset(token)
