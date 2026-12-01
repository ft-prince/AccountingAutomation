"""Mail sync stays gentle on a big mailbox: bounded batches that resume where they stopped,
one sync per mailbox at a time, one queued classification per thread. PROJECT_SPECS §6.3."""

from types import SimpleNamespace

import pytest
from django.core.cache import cache

from apps.mail.factories import MailboxFactory
from apps.mail.providers import FetchResult, gmail, graph
from apps.mail.services import sync
from apps.mail.tests.test_sync import FakeGmailService, raw

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():  # type: ignore[no-untyped-def]
    cache.clear()
    yield
    cache.clear()


class BacklogGmail(FakeGmailService):
    """History with five entries (ids 401..405), one new message each."""

    def list(self, **kw):  # type: ignore[no-untyped-def]
        if "startHistoryId" in kw:
            page = {
                "history": [
                    {"id": str(400 + n), "messagesAdded": [{"message": {"id": f"m{n}"}}]}
                    for n in range(1, 6)
                ]
            }
            return SimpleNamespace(execute=lambda: page)
        return super().list(**kw)


def test_gmail_backlog_is_fetched_in_batches_that_resume(org_a, monkeypatch, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MAIL_SYNC_BATCH = 2
    monkeypatch.setattr(gmail, "build", lambda *a, **k: BacklogGmail())

    result = gmail.fetch_new(MailboxFactory(org=org_a.org, sync_cursor="400"))

    assert len(result.messages) == 2
    assert result.cursor == "402"  # next run starts after the last history entry taken
    assert result.has_more is True


def test_gmail_small_backlog_finishes_at_the_profile_cursor(org_a, monkeypatch, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MAIL_SYNC_BATCH = 25
    monkeypatch.setattr(gmail, "build", lambda *a, **k: BacklogGmail())

    result = gmail.fetch_new(MailboxFactory(org=org_a.org, sync_cursor="400"))

    assert len(result.messages) == 5
    assert result.cursor == "500"
    assert result.has_more is False


def test_graph_backlog_stops_at_a_page_and_resumes_from_its_next_link(
    org_a, monkeypatch, settings
) -> None:  # type: ignore[no-untyped-def]
    settings.MAIL_SYNC_BATCH = 2
    item = lambda n: {  # noqa: E731
        "id": f"g{n}",
        "conversationId": "c",
        "subject": "s",
        "from": {"emailAddress": {"address": "a@b.in"}},
        "toRecipients": [],
        "ccRecipients": [],
        "receivedDateTime": "2026-09-01T10:00:00Z",
        "body": {"contentType": "text", "content": "hi"},
        "hasAttachments": False,
    }
    pages = {
        "https://delta/start": {"value": [item(1), item(2)], "@odata.nextLink": "https://delta/p2"},
        "https://delta/p2": {"value": [item(3)], "@odata.deltaLink": "https://delta/done"},
    }
    monkeypatch.setattr(graph, "access_token", lambda tokens: ("bearer", None))
    monkeypatch.setattr(graph, "_get", lambda url, bearer: pages[url])

    result = graph.fetch_new(
        MailboxFactory(org=org_a.org, provider="microsoft", sync_cursor="https://delta/start")
    )

    assert [m.provider_message_id for m in result.messages] == ["g1", "g2"]
    assert result.cursor == "https://delta/p2"
    assert result.has_more is True


def test_sync_with_more_waiting_schedules_the_next_batch(org_a, monkeypatch, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MAIL_SYNC_DRAIN_SECONDS = 60
    mailbox = MailboxFactory(org=org_a.org)
    monkeypatch.setattr(
        gmail, "fetch_new", lambda conn: FetchResult(messages=[raw()], cursor="402", has_more=True)
    )
    scheduled: list[dict] = []  # type: ignore[type-arg]
    from apps.mail import tasks

    monkeypatch.setattr(tasks.sync_mailbox, "apply_async", lambda **kw: scheduled.append(kw))
    monkeypatch.setattr(tasks.classify_thread, "delay", lambda *a: None)

    sync.sync_connection(mailbox)

    mailbox.refresh_from_db()
    assert mailbox.sync_cursor == "402"
    assert scheduled == [{"args": (str(mailbox.pk),), "countdown": 60}]


def test_a_mailbox_already_syncing_is_skipped(org_a, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    mailbox = MailboxFactory(org=org_a.org)
    calls: list[str] = []
    monkeypatch.setattr(
        gmail,
        "fetch_new",
        lambda conn: calls.append("fetch") or FetchResult(messages=[], cursor="c"),
    )
    cache.add(sync.sync_lock_key(mailbox.pk), "1", 600)

    stats = sync.sync_connection(mailbox)

    assert calls == [] and stats.busy is True


def test_lock_is_released_after_a_sync_even_when_it_fails(org_a, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    mailbox = MailboxFactory(org=org_a.org)

    def boom(conn):  # type: ignore[no-untyped-def]
        raise RuntimeError("provider down")

    monkeypatch.setattr(gmail, "fetch_new", boom)
    with pytest.raises(RuntimeError):
        sync.sync_connection(mailbox)
    assert cache.get(sync.sync_lock_key(mailbox.pk)) is None


def test_a_burst_in_one_thread_queues_one_classification(
    org_a, monkeypatch, django_capture_on_commit_callbacks
) -> None:  # type: ignore[no-untyped-def]
    from apps.mail import tasks

    queued: list[str] = []
    monkeypatch.setattr(tasks.classify_thread, "delay", lambda thread_id: queued.append(thread_id))
    mailbox = MailboxFactory(org=org_a.org)

    with django_capture_on_commit_callbacks(execute=True):
        for n in range(5):
            sync.upsert_message(mailbox, raw(provider_message_id=f"m{n}"))
    assert len(queued) == 1

    # Once the worker picks it up the marker clears, so later mail is classified again.
    cache.delete(sync.classify_pending_key(queued[0]))
    with django_capture_on_commit_callbacks(execute=True):
        sync.upsert_message(mailbox, raw(provider_message_id="m9"))
    assert len(queued) == 2
