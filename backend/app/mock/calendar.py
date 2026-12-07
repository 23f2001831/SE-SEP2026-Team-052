"""Sample notable dates for the demo workspace's calendar, relative to today.

Posts on the calendar come from the database. These dates (a product drop, a
festival, a team offsite) are display-only examples until workspaces can add
their own; every other workspace gets none.
"""

from datetime import date, timedelta


def events(today: date) -> list[dict]:
    d = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    return [
        {"id": "ev_1", "date": d(1), "title": "Spring drop teaser", "kind": "product_drop"},
        {"id": "ev_2", "date": d(5), "title": "Diwali", "kind": "festival"},
        {"id": "ev_3", "date": d(9), "title": "Spring collection launch", "kind": "product_drop"},
        {"id": "ev_4", "date": d(-6), "title": "Team offsite", "kind": "internal"},
        {"id": "ev_5", "date": d(16), "title": "Founders' day", "kind": "holiday"},
        {"id": "ev_6", "date": d(24), "title": "Black Friday", "kind": "holiday"},
    ]
