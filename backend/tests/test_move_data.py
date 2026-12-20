"""Moving the laptop's data to the hosted site: every row into an empty database, every file into R2."""

from __future__ import annotations

from dataclasses import replace

import httpx2
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import move_data
from app.core import config
from app.db import make_engine
from app.models import Base, ContentPiece, ContentVersion
from app.seed import seed
from app.services import file_store


def snapshot(engine) -> dict:
    """Every table's row count, and which version each post points at."""
    with Session(engine) as db:
        counts = {t.name: db.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables}
        current = dict(db.execute(select(ContentPiece.id, ContentPiece.current_version_id)).all())
    return {"counts": counts, "current": current}


def test_every_row_is_copied_with_its_ids_into_an_empty_database(tmp_path):
    """The copy builds the tables, brings every row with the same ids, and keeps each post's current version."""
    source = make_engine(f"sqlite:///{tmp_path / 'laptop.db'}")
    Base.metadata.create_all(source)
    with Session(source) as db:
        seed(db)
    target_url = f"sqlite:///{tmp_path / 'hosted.db'}"

    move_data.migrate(target_url)
    copied = move_data.copy_database(source, make_engine(target_url))

    target = make_engine(target_url)
    assert snapshot(target) == snapshot(source)
    assert copied["content_versions"] > 0 and all(snapshot(target)["current"].values())
    with Session(target) as db:  # a new row gets the next id, not one already taken
        assert db.scalar(select(func.max(ContentVersion.id))) == copied["content_versions"]


def test_the_copy_refuses_a_database_that_already_has_data(tmp_path):
    """Copying twice (or into a used database) stops before writing anything."""
    source = make_engine(f"sqlite:///{tmp_path / 'laptop.db'}")
    Base.metadata.create_all(source)
    with Session(source) as db:
        seed(db)
    with pytest.raises(SystemExit, match="already has data"):
        move_data.copy_database(source, source)


def test_uploaded_files_go_to_r2_under_the_same_folder_and_name(tmp_path, monkeypatch):
    """--files sends each file in the uploads folder to the bucket at folder/name, with its real type."""
    (tmp_path / "logos").mkdir()
    (tmp_path / "logos" / "a.png").write_bytes(b"\x89PNG\r\n\x1a\nlogo")
    (tmp_path / "fonts").mkdir()
    (tmp_path / "fonts" / "b.woff2").write_bytes(b"wOF2font")
    sent: list[httpx2.Request] = []
    monkeypatch.setattr(file_store, "settings", replace(config.settings, r2_account_id="acct", r2_access_key_id="K",
                                                        r2_secret_access_key="S", r2_bucket="files"))
    monkeypatch.setattr(file_store, "client", lambda: httpx2.Client(
        transport=httpx2.MockTransport(lambda r: sent.append(r) or httpx2.Response(200))))

    assert move_data.copy_files(tmp_path) == 2
    assert [(r.url.path, r.headers["Content-Type"]) for r in sent] == [
        ("/files/logos/a.png", "image/png"), ("/files/fonts/b.woff2", "font/woff2")]


def test_sending_files_without_r2_settings_says_what_to_set(tmp_path):
    """Without the R2 settings, --files stops and names them instead of writing to the disk again."""
    with pytest.raises(SystemExit, match="R2_ACCOUNT_ID"):
        move_data.copy_files(tmp_path)
