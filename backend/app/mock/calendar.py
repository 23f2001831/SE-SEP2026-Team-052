"""Mock calendar data: scheduled posts and notable events, relative to today.

Everything is rebuilt from today's date on import so the current month
always has content. Nothing is persisted.
"""

from datetime import date, datetime, time, timedelta, timezone


def _at(day: date, hour: int, minute: int = 0) -> str:
    return datetime.combine(day, time(hour, minute), tzinfo=timezone.utc).isoformat()


def _build(today: date) -> tuple[list[dict], list[dict]]:
    d = lambda n: today + timedelta(days=n)  # noqa: E731
    posts = [
        {"id": "cp_1", "owner": "creator@demo.dev", "piece_id": "p_1", "campaign_id": "c_1", "channel": "blog", "status": "scheduled",
         "title": "Spring collection deep dive", "scheduled_at": _at(d(2), 9)},
        {"id": "cp_2", "owner": "creator@demo.dev", "piece_id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "status": "scheduled",
         "title": "We're unveiling our spring line", "scheduled_at": _at(d(3), 14, 30)},
        {"id": "cp_3", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_1", "channel": "instagram", "status": "scheduled",
         "title": "Lookbook carousel drop", "scheduled_at": _at(d(3), 18)},
        {"id": "cp_4", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_2", "channel": "email", "status": "published",
         "title": "October customer roundup", "scheduled_at": _at(d(-4), 8)},
        {"id": "cp_5", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_2", "channel": "linkedin", "status": "published",
         "title": "Spotlight: how Nimbus plans a quarter", "scheduled_at": _at(d(-2), 11)},
        {"id": "cp_6", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_1", "channel": "x", "status": "scheduled",
         "title": "Countdown thread, 3 days to go", "scheduled_at": _at(d(6), 16)},
        {"id": "cp_7", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_2", "channel": "blog", "status": "scheduled",
         "title": "Behind the studio: our review flow", "scheduled_at": _at(d(10), 10)},
        {"id": "cp_8", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_1", "channel": "facebook", "status": "scheduled",
         "title": "Launch day live stream", "scheduled_at": _at(d(13), 17)},
        # Approved but not yet on the calendar: available to schedule.
        {"id": "cp_9", "owner": "creator@demo.dev", "piece_id": "p_3", "campaign_id": "c_2", "channel": "email", "status": "approved",
         "title": "How Acme ships content 3x faster", "scheduled_at": None},
        {"id": "cp_10", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_1", "channel": "instagram", "status": "approved",
         "title": "Reel: unboxing the spring drop", "scheduled_at": None},
        {"id": "cp_11", "owner": "creator@demo.dev", "piece_id": None, "campaign_id": "c_2", "channel": "linkedin", "status": "approved",
         "title": "Poll: what should we spotlight next?", "scheduled_at": None},
    ]
    events = [
        {"id": "ev_1", "date": d(1).isoformat(), "title": "Spring drop teaser", "kind": "product_drop"},
        {"id": "ev_2", "date": d(5).isoformat(), "title": "Diwali", "kind": "festival"},
        {"id": "ev_3", "date": d(9).isoformat(), "title": "Spring collection launch", "kind": "product_drop"},
        {"id": "ev_4", "date": d(-6).isoformat(), "title": "Team offsite", "kind": "internal"},
        {"id": "ev_5", "date": d(16).isoformat(), "title": "Founders' day", "kind": "holiday"},
        {"id": "ev_6", "date": d(24).isoformat(), "title": "Black Friday", "kind": "holiday"},
    ]
    return posts, events


POSTS, EVENTS = _build(date.today())


def reset() -> None:
    posts, events = _build(date.today())
    POSTS[:] = posts
    EVENTS[:] = events
