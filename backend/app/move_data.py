"""Move what's on this laptop to the hosted site: the database rows to Neon, the uploaded files to R2.

    python -m app.move_data --database "postgresql://...neon.tech/neondb?sslmode=require"
    python -m app.move_data --files

--database builds every table in the target (the same migrations the API runs), then copies each row of
the local database (DATABASE_URL, vibe.db by default) into it, with the same ids, so every campaign,
version, comment, image and decision comes along exactly. The target must be empty: it refuses otherwise.

--files sends every file in UPLOAD_DIR to the R2 bucket named by the R2_* settings, under the same folder
and name, so the rows copied above find their logos, fonts and images.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, func, select, text, update

from app.core.config import BACKEND_DIR, database_url, settings
from app.db import make_engine
from app.models import Base
from app.services import file_store, font_store, logo_store

FOLDERS = ("logos", "fonts", "post-images", "posts")


def migrate(url: str) -> None:
    """Create every table in the target database by running the migrations, as a deploy does."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")


def copy_database(source: Engine, target: Engine) -> dict[str, int]:
    """Copy every row, parents before children; returns how many rows each table got."""
    with target.connect() as conn:
        if any(conn.execute(select(func.count()).select_from(t)).scalar() for t in Base.metadata.sorted_tables):
            raise SystemExit("The target database already has data. Copy only into an empty database.")
    copied: dict[str, int] = {}
    done: set[str] = set()
    later: list[tuple] = []  # (table, column, rows) for links to a table not copied yet (posts <-> versions)
    with source.connect() as src, target.begin() as dst:
        for table in Base.metadata.sorted_tables:
            rows = [dict(r._mapping) for r in src.execute(select(table))]
            waiting = [fk.parent.name for fk in table.foreign_keys
                       if fk.column.table.name not in done or fk.column.table is table]
            if rows:
                held = [{"id": r["id"], **{c: r[c] for c in waiting}} for r in rows if any(r[c] for c in waiting)]
                dst.execute(table.insert(), [{**r, **{c: None for c in waiting}} for r in rows])
                later += [(table, c, held) for c in waiting]
            done.add(table.name)
            copied[table.name] = len(rows)
        for table, column, held in later:  # fill in the links now that both sides exist
            for row in held:
                if row[column] is not None:
                    dst.execute(update(table).where(table.c.id == row["id"]).values({column: row[column]}))
        if target.dialect.name == "postgresql":  # new rows must get ids after the copied ones
            for table in Base.metadata.sorted_tables:
                if "id" in table.c and table.c.id.autoincrement:
                    dst.execute(text(f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), "
                                     f"COALESCE((SELECT MAX(id) FROM {table.name}), 0) + 1, false)"))
    return copied


def copy_files(root: Path) -> int:
    """Send every uploaded file to the R2 bucket, under the same folder and name."""
    if not file_store.uses_r2():
        raise SystemExit("Set R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET first.")
    sent = 0
    for folder in FOLDERS:
        for path in sorted((root / folder).glob("*")) if (root / folder).is_dir() else []:
            data = path.read_bytes()
            kind = logo_store.detect(data) or font_store.detect(data) or "application/octet-stream"
            file_store.save(folder, path.name, data, kind)
            sent += 1
            print(f"  {folder}/{path.name}")
    return sent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database", metavar="URL", help="the empty database to copy into (Neon's connection string)")
    parser.add_argument("--files", action="store_true", help="send the uploaded files to Cloudflare R2")
    args = parser.parse_args()
    if not args.database and not args.files:
        parser.error("say --database URL, --files, or both")
    if args.database:
        url = database_url(args.database)
        print("Building the tables in the target...")
        migrate(url)
        copied = copy_database(make_engine(settings.database_url), make_engine(url))
        print("Copied " + ", ".join(f"{n} {t}" for t, n in copied.items() if n))
    if args.files:
        print(f"Sending files from {settings.upload_dir} to R2 bucket {settings.r2_bucket}...")
        print(f"Sent {copy_files(Path(settings.upload_dir))} files.")


if __name__ == "__main__":
    main()
