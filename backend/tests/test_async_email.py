"""Emails are sent without blocking the event loop (F4-07).

The app runs with one worker: the Resend client is synchronous, so a send
made directly in the request would stop every other request until it ends.
"""
import asyncio
import threading
import time

from app.services.email_services import EmailService


async def test_a_slow_send_does_not_block_other_requests(monkeypatch):
    sending_thread = []

    def slow_send(self, *, to, subject, html):
        sending_thread.append(threading.current_thread())
        time.sleep(0.3)

    monkeypatch.setattr(EmailService, "_send", slow_send)
    ticks = 0

    async def heartbeat():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1

    beat = asyncio.create_task(heartbeat())
    try:
        await EmailService().send_welcome_email(
            to="x@example.com", nickname="ann", verification_url="https://example.com/v"
        )
    finally:
        beat.cancel()

    assert sending_thread[0] is not threading.main_thread()
    # while the send slept for 0.3 s the loop kept running (blocked: ~0 ticks)
    assert ticks >= 10


async def test_a_failing_send_still_raises_to_the_caller(monkeypatch):
    def boom(self, *, to, subject, html):
        raise RuntimeError("resend down")

    monkeypatch.setattr(EmailService, "_send", boom)

    try:
        await EmailService().send_group_invite_email(to="x@example.com", group_name="g", invited_by="ann")
    except RuntimeError as exc:
        assert str(exc) == "resend down"
    else:
        raise AssertionError("the failure was swallowed")


async def test_the_request_id_follows_the_send_into_the_thread(monkeypatch):
    from app import request_logging

    seen = []

    def spy(self, *, to, subject, html):
        seen.append(request_logging.current_request_id())

    monkeypatch.setattr(EmailService, "_send", spy)
    token = request_logging._current.set(request_logging.RequestContext(request_id="req-123"))
    try:
        await EmailService().send_group_invite_response_email(
            to="x@example.com", invitee_nickname="bob", group_name="g", accepted=True
        )
    finally:
        request_logging._current.reset(token)

    assert seen == ["req-123"]
