"""Lists that grow come a page at a time: ?limit= and ?before=, with the next cursor in X-Next-Cursor."""

import pytest

from app.core.paging import NEXT_CURSOR

# (path, account, default page size or None when the whole list is the default)
LISTS = [
    ("/api/v1/team/activity", "manager", 12),
    ("/api/v1/platform/audit", "platform", 40),
    ("/api/v1/notifications", "creator", 20),
    ("/api/v1/review/posts", "manager", None),
    ("/api/v1/campaigns", "manager", None),
    ("/api/v1/content", "manager", None),
    ("/api/v1/platform/users", "platform", None),
    ("/api/v1/platform/workspaces", "platform", None),
]


def walk(client, headers, path, limit):
    """Every page of ``path`` in order, following X-Next-Cursor until it stops."""
    pages, params = [], {"limit": limit}
    while True:
        res = client.get(path, params=params, headers=headers)
        assert res.status_code == 200, res.text
        assert len(res.json()) <= limit
        pages.append([row["id"] for row in res.json()])
        cursor = res.headers.get(NEXT_CURSOR)
        if not cursor:
            return pages
        params = {"limit": limit, "before": cursor}


@pytest.mark.parametrize("path, who, default", LISTS)
def test_pages_join_up_to_the_whole_list(client, auth, path, who, default):
    """One at a time, the pages hold every row once, in the same order as one big page."""
    h = auth(who)
    everything = [row["id"] for row in client.get(path, params={"limit": 100}, headers=h).json()]
    assert len(everything) > 1, "the seed should give this list more than one page"
    pages = walk(client, h, path, 1)
    assert [i for p in pages for i in p] == everything
    assert all(pages) and len(pages) == len(everything)


@pytest.mark.parametrize("path, who, default", LISTS)
def test_default_page_size(client, auth, path, who, default):
    """Feeds keep their old size by default; the other lists answer in full, with no cursor, unless asked."""
    res = client.get(path, headers=auth(who))
    if default is None:
        assert NEXT_CURSOR not in res.headers
        assert len(res.json()) == len(client.get(path, params={"limit": 100}, headers=auth(who)).json())
    else:
        assert len(res.json()) <= default


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"before": "nonsense"}, {"before": "W10"}])
def test_bad_limit_or_cursor_is_422(client, auth, params):
    """limit outside 1–100, or a cursor this API didn't hand out, is 422."""
    assert client.get("/api/v1/team/activity", params=params, headers=auth("manager")).status_code == 422


def test_a_new_row_does_not_shift_the_next_page(client, auth):
    """Activity recorded between pages appears at the top, not again on the next page."""
    h = auth("manager")
    first = client.get("/api/v1/team/activity", params={"limit": 3}, headers=h)
    client.post("/api/v1/calendar/events", json={"date": "2031-02-03", "title": "Retro"}, headers=h)
    second = client.get("/api/v1/team/activity", params={"limit": 3, "before": first.headers[NEXT_CURSOR]},
                        headers=h)
    assert not {r["id"] for r in first.json()} & {r["id"] for r in second.json()}
    assert client.get("/api/v1/team/activity", params={"limit": 1}, headers=h).json()[0]["verb"] == "added date"


def test_the_cursor_header_is_readable_from_the_browser(client, auth):
    """CORS exposes X-Next-Cursor, so the app on another origin can read it."""
    res = client.get("/api/v1/team/activity", params={"limit": 1},
                     headers={**auth("manager"), "Origin": "http://localhost:5173"})
    assert NEXT_CURSOR.lower() in res.headers.get("access-control-expose-headers", "").lower()
