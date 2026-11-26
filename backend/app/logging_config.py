"""Logging setup of the backend (F7-01, docs/LOGGING.md).

- console, as before (journald on the servers);
- Seq, only when SEQ_URL is set: events in CLEF format, sent in batches by a
  background thread, so a slow or unreachable Seq never slows down requests;
- every record is redacted when it is created (app/log_redaction.py, F7-04).

seqlog was evaluated and not used: it posts without a timeout (a hung Seq
blocks its thread while its unbounded queue keeps growing), does not drain
the queue on close, and its structured logger builds records by itself,
bypassing the record factory that redacts them.
"""

from __future__ import annotations

import json
import logging
import queue
import re
import sys
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from app.log_redaction import install_log_redaction, redact
from app.request_logging import install_request_id_on_records

CONSOLE_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
APPLICATION = "BoardGameHub"
SENDER_THREAD_NAME = "seq-log-sender"
# queued by close() so the sender thread notices at once (never a real event)
_WAKE_UP = ""

_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

# Python level -> Seq (Serilog) level name
_SEQ_LEVELS = {
    logging.DEBUG: "Debug",
    logging.INFO: "Information",
    logging.WARNING: "Warning",
    logging.ERROR: "Error",
    logging.CRITICAL: "Fatal",
}

# Attributes every LogRecord has: whatever else is on a record came from
# `extra=` and becomes a Seq property.
_RECORD_ATTRIBUTES = frozenset(
    vars(logging.LogRecord("", 0, "", 0, "", None, None)).keys()
) | {"message", "asctime", "taskName"}


def parse_level(value: str | None, default: int) -> int:
    """'info' -> logging.INFO; anything unknown -> default."""
    return _LEVELS.get((value or "").strip().upper(), default)


@dataclass(frozen=True)
class LoggingSettings:
    level: int = logging.INFO
    seq_url: str = ""
    seq_api_key: str = ""
    seq_min_level: int = logging.INFO
    environment: str = ""
    version: str = "dev"
    # tests only: replaces the network
    seq_transport: httpx.BaseTransport | None = field(default=None, compare=False)

    @classmethod
    def from_config(cls) -> LoggingSettings:
        from app import config

        return cls(
            level=parse_level(config.LOG_LEVEL, logging.INFO),
            seq_url=config.SEQ_URL,
            seq_api_key=config.SEQ_API_KEY,
            seq_min_level=parse_level(config.SEQ_MIN_LEVEL, logging.INFO),
            environment=config.ENVIRONMENT or "",
            version=config.APP_VERSION,
        )


# --- message templates ----------------------------------------------------

_PRINTF = re.compile(
    r"%(?:\((?P<name>[^)]*)\))?[#0+\- ]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?P<conv>[diouxXeEfFgGcrsa%])"
)


class _NotATemplate(Exception):
    pass


def _escape(text: str) -> str:
    return text.replace("{", "{{").replace("}", "}}")


def message_template(msg: Any, args: Any) -> tuple[str, dict[str, Any]]:
    """Turn a %-style logging call into a Seq message template.

    ``("closed %d session(s) of %s", (3, "x"))`` becomes
    ``("closed {Arg0} session(s) of {Arg1}", {"Arg0": 3, "Arg1": "x"})``, so
    Seq groups the events by template and keeps the values as properties.
    Anything it cannot convert is sent as the already formatted message.
    """
    text = msg if isinstance(msg, str) else str(msg)
    if not args:
        # logging does not %-format a message without arguments
        return _escape(text), {}

    mapping = args if isinstance(args, Mapping) else None
    try:
        parts: list[str] = []
        props: dict[str, Any] = {}
        position = 0
        last = 0
        for match in _PRINTF.finditer(text):
            parts.append(_escape(text[last:match.start()]))
            last = match.end()
            if match["conv"] == "%":
                parts.append("%")
                continue
            if "*" in match.group(0):
                raise _NotATemplate
            name = match["name"]
            if name is not None:
                if mapping is None or name not in mapping or not name.isidentifier():
                    raise _NotATemplate
                props[name] = mapping[name]
            else:
                if mapping is not None or position >= len(args):
                    raise _NotATemplate
                name = f"Arg{position}"
                props[name] = args[position]
                position += 1
            parts.append("{%s}" % name)
        if mapping is None and position != len(args):
            raise _NotATemplate
        parts.append(_escape(text[last:]))
        return "".join(parts), props
    except _NotATemplate:
        pass
    try:
        return _escape(text % args), {}
    except (TypeError, ValueError, KeyError):
        # a broken logging call: keep the text and the arguments
        return _escape(text), {"Args": list(args) if isinstance(args, tuple) else args}


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    return redact(str(value))


# --- Seq handler -------------------------------------------------------------


class SeqHandler(logging.Handler):
    """Send log records to Seq (``/ingest/clef``) from a background thread."""

    def __init__(
        self,
        server_url: str,
        api_key: str = "",
        properties: Mapping[str, Any] | None = None,
        *,
        batch_size: int = 100,
        max_queue: int = 10_000,
        timeout: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        super().__init__()
        self.endpoint = server_url.rstrip("/") + "/ingest/clef"
        self.properties = dict(properties or {})
        self.batch_size = batch_size
        self.dropped = 0
        headers = {"Content-Type": "application/vnd.serilog.clef"}
        if api_key:
            headers["X-Seq-ApiKey"] = api_key
        self._client = httpx.Client(headers=headers, timeout=timeout, transport=transport)
        self._queue: queue.Queue[str] = queue.Queue(maxsize=max_queue)
        self._closing = threading.Event()
        self._last_error_report = 0.0
        self._thread = threading.Thread(target=self._run, name=SENDER_THREAD_NAME, daemon=True)
        self._thread.start()

    # called in the thread that logs
    def emit(self, record: logging.LogRecord) -> None:
        if record.threadName == SENDER_THREAD_NAME:
            # httpx logs our own posts: sending them would never end
            return
        try:
            line = json.dumps(self.event(record), default=str, ensure_ascii=False)
        except Exception:
            self.handleError(record)
            return
        try:
            self._queue.put_nowait(line)
        except queue.Full:
            self.dropped += 1

    def event(self, record: logging.LogRecord) -> dict[str, Any]:
        template, props = message_template(record.msg, record.args)
        event: dict[str, Any] = {
            "@t": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "@mt": template,
            "@l": _SEQ_LEVELS.get(record.levelno, record.levelname),
        }
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            event["@x"] = redact(record.exc_text)

        event.update(self.properties)
        event["SourceContext"] = record.name
        for key, value in vars(record).items():
            if key not in _RECORD_ATTRIBUTES and not key.startswith(("@", "_")):
                event[key] = _json_value(value)
        for key, value in props.items():
            event[key] = _json_value(value)
        return event

    # sender thread
    def _run(self) -> None:
        while not (self._closing.is_set() and self._queue.empty()):
            try:
                first = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            batch = [first]
            while len(batch) < self.batch_size:
                try:
                    batch.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            events = [line for line in batch if line != _WAKE_UP]
            try:
                if events:
                    self._send(events)
            finally:
                for _ in batch:
                    self._queue.task_done()

    def _send(self, batch: list[str]) -> None:
        try:
            response = self._client.post(self.endpoint, content="\n".join(batch).encode("utf-8"))
            if response.status_code >= 400:
                self._report(f"HTTP {response.status_code}", len(batch))
        except httpx.HTTPError as exc:
            self._report(type(exc).__name__, len(batch))

    def _report(self, reason: str, count: int) -> None:
        # straight to stderr (journald): logging it would go back to Seq.
        # At most once a minute, so an unreachable Seq does not flood it.
        now = time.monotonic()
        if now - self._last_error_report < 60:
            return
        self._last_error_report = now
        sys.stderr.write(
            f"seq logging: {count} event(s) not delivered to {self.endpoint}: {reason}"
            f" (dropped because the queue was full: {self.dropped})\n"
        )

    def flush(self, timeout: float = 5.0) -> None:
        """Wait until the queued events have been sent (or ``timeout``)."""
        deadline = time.monotonic() + timeout
        while self._queue.unfinished_tasks and time.monotonic() < deadline:
            time.sleep(0.01)

    def close(self) -> None:
        self._closing.set()
        try:
            self._queue.put_nowait(_WAKE_UP)
        except queue.Full:
            pass  # the thread is busy anyway
        self._thread.join(timeout=5.0)
        self._client.close()
        super().close()


# --- setup -------------------------------------------------------------------


class _NotFromSenderThread(logging.Filter):
    """Drop what httpx logs about the posts to Seq (one line per batch)."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.threadName != SENDER_THREAD_NAME


_SENDER_FILTER = _NotFromSenderThread()

_OWN_HANDLER = "_bgh_handler"


def _own_handlers(logger: logging.Logger) -> list[logging.Handler]:
    return [h for h in logger.handlers if getattr(h, _OWN_HANDLER, False)]


def configure_logging(settings: LoggingSettings | None = None) -> SeqHandler | None:
    """Configure console and (optional) Seq logging. Safe to call again."""
    settings = settings or LoggingSettings.from_config()
    install_log_redaction()
    install_request_id_on_records()
    shutdown_logging()

    root = logging.getLogger()
    for handler in _own_handlers(root):
        root.removeHandler(handler)
        handler.close()
    root.setLevel(settings.level)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).addFilter(_SENDER_FILTER)  # idempotent
    # One line per request is written by the app, with the route template,
    # the duration and the RequestId (app/request_logging.py, F7-02): the
    # access log of uvicorn would be a second, poorer copy.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

    # Like basicConfig: no console handler if someone (pytest) already set
    # up the root logger.
    if not root.handlers:
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter(CONSOLE_FORMAT))
        setattr(console, _OWN_HANDLER, True)
        root.addHandler(console)

    if not settings.seq_url:
        return None

    seq = SeqHandler(
        settings.seq_url,
        settings.seq_api_key,
        {
            "Application": APPLICATION,
            "Environment": settings.environment,
            "Version": settings.version,
        },
        transport=settings.seq_transport,
    )
    seq.setLevel(settings.seq_min_level)
    setattr(seq, _OWN_HANDLER, True)
    root.addHandler(seq)
    # uvicorn's loggers do not propagate to root ("uvicorn.error" propagates
    # to "uvicorn").
    logging.getLogger("uvicorn").addHandler(seq)
    return seq


def shutdown_logging() -> None:
    """Send what is still queued to Seq and close it; the console stays."""
    closing: list[SeqHandler] = []
    for name in ("", "uvicorn"):
        logger = logging.getLogger(name)
        for handler in _own_handlers(logger):
            if isinstance(handler, SeqHandler):
                logger.removeHandler(handler)
                if handler not in closing:
                    closing.append(handler)
    for handler in closing:
        handler.flush()
        handler.close()


def get_seq_handler() -> SeqHandler | None:
    for handler in _own_handlers(logging.getLogger()):
        if isinstance(handler, SeqHandler):
            return handler
    return None
