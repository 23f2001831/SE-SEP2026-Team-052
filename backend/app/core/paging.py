"""Keyset pagination for lists that grow: ``?limit=`` and ``?before=``, with the next cursor in X-Next-Cursor.

Ask for a page with ``limit``; when there is more, the response's X-Next-Cursor header holds a cursor to send
back as ``before``. The cursor names the last row returned (its sort value and id), so rows added meanwhile
never shift or repeat a page. A list without a ``limit`` default answers as it always did.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from datetime import datetime
from typing import Any

from fastapi import HTTPException, Query, Response
from sqlalchemy import and_, or_

NEXT_CURSOR = "X-Next-Cursor"
BEFORE = Query(default=None, max_length=200, description=f"The {NEXT_CURSOR} header from the previous page")
DOCUMENTED = {200: {"headers": {NEXT_CURSOR: {
    "description": "Present when there is another page: send it back as `before`", "schema": {"type": "string"}}}}}


def limit_query(default: int | None) -> Any:
    return Query(default=default, ge=1, le=100,
                 description="Page size" + ("; leave it out for the whole list" if default is None else ""))


def _encode(value: Any, row_id: int) -> str:
    raw = json.dumps([value.isoformat() if isinstance(value, datetime) else value, row_id]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(cursor: str, is_time: bool) -> tuple[Any, int]:
    try:
        value, row_id = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return (datetime.fromisoformat(value) if is_time else int(value)), int(row_id)
    except (ValueError, TypeError):
        raise HTTPException(422, "That page cursor isn't valid; load the list again from the start") from None


def page(db, query, *, key, key_of: Callable[[Any], Any], id_col, limit: int | None, before: str | None,
         response: Response, newest_first: bool = True, is_time: bool = True) -> list:
    """Rows of ``query`` ordered by (key, id); with ``limit``, one page, and X-Next-Cursor when there is more."""
    if before:
        value, last_id = _decode(before, is_time)
        if newest_first:
            query = query.where(or_(key < value, and_(key == value, id_col < last_id)))
        else:
            query = query.where(or_(key > value, and_(key == value, id_col > last_id)))
    query = query.order_by(*((key.desc(), id_col.desc()) if newest_first else (key, id_col)))
    if limit is None:
        return list(db.scalars(query))
    rows = list(db.scalars(query.limit(limit + 1)))
    if len(rows) > limit:
        rows = rows[:limit]
        response.headers[NEXT_CURSOR] = _encode(key_of(rows[-1]), rows[-1].id)
    return rows
