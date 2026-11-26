"""Logging setup and the Seq handler (F7-01, docs/LOGGING.md).

No network: Seq is replaced by an httpx.MockTransport.
"""
import json
import logging
import threading

import httpx
import pytest

from tests.conftest import EMAIL_DOMAIN

SEQ_URL = "http://seq.test:5341"


@pytest.fixture(autouse=True)
def _restore_logging():
    root = logging.getLogger()
    level, handlers = root.level, list(root.handlers)
    uvicorn_handlers = list(logging.getLogger("uvicorn").handlers)
    yield
    from app.logging_config import shutdown_logging

    shutdown_logging()
    root.setLevel(level)
    root.handlers[:] = handlers
    logging.getLogger("uvicorn").handlers[:] = uvicorn_handlers


class FakeSeq:
    """Collects what the handler posts; can be made to fail."""

    def __init__(self, status: int = 201, error: Exception | None = None):
        self.status = status
        self.error = error
        self.requests: list[httpx.Request] = []
        self.lock = threading.Lock()

    def handler(self, request: httpx.Request) -> httpx.Response:
        with self.lock:
            self.requests.append(request)
        if self.error:
            raise self.error
        return httpx.Response(self.status)

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)

    def events(self) -> list[dict]:
        with self.lock:
            return [
                json.loads(line)
                for request in self.requests
                for line in request.content.decode("utf-8").splitlines()
            ]


def _configure(fake: FakeSeq | None, **overrides):
    from app.logging_config import LoggingSettings, configure_logging

    values = {
        "level": logging.INFO,
        "seq_url": SEQ_URL if fake else "",
        "seq_api_key": "ingest-key",
        "seq_min_level": logging.INFO,
        "environment": "testing",
        "version": "abc1234",
        "seq_transport": fake.transport if fake else None,
    }
    values.update(overrides)
    return configure_logging(LoggingSettings(**values))


def _seq_handlers():
    from app.logging_config import SeqHandler

    return [
        handler
        for name in ("", "uvicorn")
        for handler in logging.getLogger(name).handlers
        if isinstance(handler, SeqHandler)
    ]


# --- configuration ---------------------------------------------------------------


def test_without_seq_url_no_seq_handler():
    assert _configure(None) is None
    assert _seq_handlers() == []


def test_with_seq_url_root_and_uvicorn_go_to_seq():
    handler = _configure(FakeSeq())

    assert handler is not None
    assert logging.getLogger().handlers.count(handler) == 1
    assert logging.getLogger("uvicorn").handlers.count(handler) == 1
    # the access log is not sent: requests are logged by the app (F7-02)
    assert handler not in logging.getLogger("uvicorn.access").handlers


def test_configure_twice_keeps_one_seq_handler():
    _configure(FakeSeq())
    second = _configure(FakeSeq())

    assert _seq_handlers() == [second, second]


def test_levels():
    from app.logging_config import parse_level

    assert parse_level("debug", logging.INFO) == logging.DEBUG
    assert parse_level(" WARNING ", logging.INFO) == logging.WARNING
    assert parse_level("verbose", logging.INFO) == logging.INFO
    assert parse_level(None, logging.ERROR) == logging.ERROR


def test_settings_from_config(monkeypatch):
    from app import config
    from app.logging_config import LoggingSettings

    monkeypatch.setattr(config, "LOG_LEVEL", "warning")
    monkeypatch.setattr(config, "SEQ_URL", SEQ_URL)
    monkeypatch.setattr(config, "SEQ_API_KEY", "k")
    monkeypatch.setattr(config, "SEQ_MIN_LEVEL", "error")
    monkeypatch.setattr(config, "APP_VERSION", "abc1234")

    settings = LoggingSettings.from_config()

    assert settings.level == logging.WARNING
    assert settings.seq_url == SEQ_URL
    assert settings.seq_api_key == "k"
    assert settings.seq_min_level == logging.ERROR
    assert settings.environment == "testing"
    assert settings.version == "abc1234"


def test_sqlalchemy_only_warnings():
    _configure(None, level=logging.DEBUG)

    assert logging.getLogger("sqlalchemy").getEffectiveLevel() == logging.WARNING


# --- message templates -------------------------------------------------------------


@pytest.mark.parametrize(
    ("msg", "args", "template", "props"),
    [
        (
            "deadline scheduler: reconciling %d expired session(s)", (3,),
            "deadline scheduler: reconciling {Arg0} expired session(s)", {"Arg0": 3},
        ),
        (
            "Google calendar create failed: %s %s", (403, "forbidden"),
            "Google calendar create failed: {Arg0} {Arg1}", {"Arg0": 403, "Arg1": "forbidden"},
        ),
        ("job %(job)s done", {"job": "tick"}, "job {job} done", {"job": "tick"}),
        ("100%% of {braces}", (), "100%% of {{braces}}", {}),
        ("progress %d%% for %s", (50, "x"), "progress {Arg0}% for {Arg1}", {"Arg0": 50, "Arg1": "x"}),
        # cannot be a template: the formatted message
        ("%*d items", (5, 3), "    3 items", {}),
        # broken call (too many arguments): text and arguments
        ("%s and %s", ("a", "b", "c"), "%s and %s", {"Args": ["a", "b", "c"]}),
    ],
)
def test_message_template(msg, args, template, props):
    from app.logging_config import message_template

    assert message_template(msg, args) == (template, props)


# --- what reaches Seq ----------------------------------------------------------------


def test_event_sent_to_seq():
    fake = FakeSeq()
    handler = _configure(fake)

    logging.getLogger("app.services.deadline_scheduler").info(
        "deadline scheduler: reconciling %d expired session(s)", 3, extra={"SessionCount": 3}
    )
    handler.flush()

    request = fake.requests[0]
    assert str(request.url) == f"{SEQ_URL}/ingest/clef"
    assert request.headers["X-Seq-ApiKey"] == "ingest-key"
    assert request.headers["Content-Type"] == "application/vnd.serilog.clef"
    [event] = [e for e in fake.events() if e["SourceContext"] == "app.services.deadline_scheduler"]
    assert event["@mt"] == "deadline scheduler: reconciling {Arg0} expired session(s)"
    assert event["@l"] == "Information"
    assert event["Arg0"] == 3
    assert event["SessionCount"] == 3
    assert event["Application"] == "BoardGameHub"
    assert event["Environment"] == "testing"
    assert event["Version"] == "abc1234"
    assert event["@t"].endswith("+00:00")


def test_below_min_level_not_sent():
    fake = FakeSeq()
    handler = _configure(fake, seq_min_level=logging.WARNING)

    logging.getLogger("app.test").info("not for seq")
    logging.getLogger("app.test").warning("for seq")
    handler.flush()

    assert [e["@mt"] for e in fake.events()] == ["for seq"]


def test_exceptions_and_extra_are_redacted():
    fake = FakeSeq()
    handler = _configure(fake)
    email = f"anna@{EMAIL_DOMAIN}"

    try:
        raise RuntimeError(f"Resend rejected {email}")
    except RuntimeError:
        logging.getLogger("app.test").exception("send failed", extra={"Recipient": email})
    handler.flush()

    [event] = fake.events()
    assert event["@l"] == "Error"
    assert "RuntimeError" in event["@x"]
    assert email not in json.dumps(event)


def test_own_http_requests_are_not_logged(caplog):
    """httpx logs every post: not to Seq (endless loop), not to the console."""
    fake = FakeSeq()
    handler = _configure(fake)
    caplog.set_level(logging.INFO)

    for _ in range(3):
        logging.getLogger("app.test").warning("one")
        handler.flush()

    assert len(fake.requests) == 3
    assert {e["SourceContext"] for e in fake.events()} == {"app.test"}
    assert [r for r in caplog.records if r.name.startswith("httpx")] == []


def test_other_httpx_requests_are_still_logged(caplog):
    _configure(FakeSeq())
    caplog.set_level(logging.INFO)

    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200))) as client:
        client.get("http://bgg.test/xmlapi2/thing")

    assert any(r.name == "httpx" for r in caplog.records)


def test_unreachable_seq_does_not_break_logging(capsys):
    fake = FakeSeq(error=httpx.ConnectError("connection refused"))
    handler = _configure(fake)

    logging.getLogger("app.test").error("first")
    handler.flush()
    logging.getLogger("app.test").error("second")
    handler.flush()

    stderr = capsys.readouterr().err
    # one report a minute, not one per batch
    assert stderr.count("seq logging:") == 1
    assert "ConnectError" in stderr


def test_seq_error_status_is_reported(capsys):
    handler = _configure(FakeSeq(status=401))

    logging.getLogger("app.test").error("rejected")
    handler.flush()

    assert "HTTP 401" in capsys.readouterr().err


def test_full_queue_drops_events_without_blocking():
    from app.logging_config import SeqHandler

    release = threading.Event()

    def slow(request):
        release.wait(5)
        return httpx.Response(201)

    handler = SeqHandler(SEQ_URL, transport=httpx.MockTransport(slow), max_queue=2, batch_size=1)
    try:
        records = [logging.LogRecord("app.test", logging.INFO, "", 0, "e%d", (i,), None) for i in range(10)]
        for record in records:
            handler.emit(record)
        assert handler.dropped > 0
    finally:
        release.set()
        handler.flush()
        handler.close()


def test_shutdown_sends_what_is_queued():
    from app.logging_config import shutdown_logging

    fake = FakeSeq()
    _configure(fake)

    for i in range(5):
        logging.getLogger("app.test").info("event %d", i)
    shutdown_logging()

    assert len([e for e in fake.events() if e["SourceContext"] == "app.test"]) == 5
    assert _seq_handlers() == []
