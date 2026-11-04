#!/usr/bin/env python3
"""Maintain the commit ledger in CHANGELOG.md.

The ledger lists every non-merge commit, grouped by date (newest first), with
its short id, branch, author, co-authors, PR and message. Commits that only
touch CHANGELOG.md are not listed (they would have to contain their own id).

  python scripts/changelog.py add [--pr 12]   # add rows for this branch's commits that aren't in develop yet
  python scripts/changelog.py sort            # tidy the ledger, e.g. after resolving a merge conflict

Standard library only. Run from the repository root.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

CHANGELOG = Path("CHANGELOG.md")
START, END = "<!-- ledger:start -->", "<!-- ledger:end -->"
IST = timezone(timedelta(hours=5, minutes=30))  # dates are recorded in Indian time
HEADER = "| Commit | Branch | Author | Co-authors | PR | Message |\n|---|---|---|---|---|---|"
ROW_RE = re.compile(r"^\| `([0-9a-f]{7,40})` \| `([^`]+)` \| (.*?) \| (.*?) \| (.*?) \| (.*) \|$")
DATE_RE = re.compile(r"^### (\d{4}-\d{2}-\d{2})$")
SEP = "\x1f"


@dataclass
class Entry:
    date: str
    sha: str
    branch: str
    author: str
    coauthors: str
    pr: str
    message: str

    def row(self) -> str:
        return f"| `{self.sha}` | `{self.branch}` | {self.author} | {self.coauthors} | {self.pr} | {self.message} |"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def ref_exists(ref: str) -> bool:
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref], capture_output=True).returncode == 0


def on_branch(sha: str, head: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", sha, head], capture_output=True).returncode == 0


def default_base() -> str:
    for ref in ("origin/develop", "develop", "origin/main", "main"):
        if ref_exists(ref):
            return ref
    sys.exit("No develop or main branch found; pass --base.")


def read() -> tuple[str, list[Entry], str]:
    text = CHANGELOG.read_text(encoding="utf-8")
    if START not in text or END not in text:
        sys.exit(f"{CHANGELOG} is missing the {START} / {END} markers.")
    before, rest = text.split(START, 1)
    body, after = rest.split(END, 1)
    entries, date = [], None
    for line in body.splitlines():
        if m := DATE_RE.match(line.strip()):
            date = m.group(1)
        elif (m := ROW_RE.match(line.strip())) and date:
            entries.append(Entry(date, *m.groups()))
    return before, entries, after


def write(before: str, entries: list[Entry], after: str) -> None:
    seen, unique = set(), []
    for e in entries:  # first occurrence wins
        if e.sha not in seen:
            seen.add(e.sha)
            unique.append(e)
    # Newest date first; within a date, rows keep their order (newest first).
    ordered = sorted(unique, key=lambda e: e.date, reverse=True)
    parts, current = [], None
    for e in ordered:
        if e.date != current:
            parts.append(("\n" if current else "") + f"### {e.date}\n\n{HEADER}")
            current = e.date
        parts.append(e.row())
    ledger = "\n".join(parts) if parts else "_No commits recorded yet._"
    CHANGELOG.write_text(f"{before}{START}\n{ledger}\n{END}{after}", encoding="utf-8")


def changelog_only(sha: str) -> bool:
    files = [f for f in git("show", "--no-renames", "--format=", "--name-only", sha).splitlines() if f]
    return files == [str(CHANGELOG)]


def commits(base: str | None, head: str) -> list[dict]:
    rng = [head, f"^{base}"] if base else [head]
    fmt = SEP.join(["%H", "%an", "%aI", "%(trailers:key=Co-authored-by,valueonly,separator=%x1e)", "%s"])
    out = []
    for line in git("log", "--no-merges", f"--format={fmt}", *rng).splitlines():
        sha, author, when, co, subject = line.split(SEP, 4)
        if not changelog_only(sha):
            out.append({"sha": sha, "author": author, "when": when, "co": co, "subject": subject})
    return out


def to_entry(c: dict, branch: str, pr: str) -> Entry:
    names = [re.sub(r"\s*<[^>]*>\s*$", "", n).strip() for n in c["co"].split("\x1e") if n.strip()]
    return Entry(
        date=datetime.fromisoformat(c["when"]).astimezone(IST).strftime("%Y-%m-%d"),
        sha=c["sha"][:7], branch=branch, author=c["author"], coauthors=", ".join(names) or "—",
        pr=pr, message=c["subject"].replace("|", "\\|"),
    )


def cmd_add(args: argparse.Namespace) -> None:
    branch = args.branch or git("rev-parse", "--abbrev-ref", "HEAD").strip()
    base = None if args.base == "ROOT" else (args.base or default_base())
    pr = f"#{args.pr.lstrip('#')}" if args.pr else "—"
    before, entries, after = read()
    # Drop this branch's rows whose commits are no longer on it (after an amend or rebase).
    kept = [e for e in entries if e.branch != branch or on_branch(e.sha, args.head)]
    known = {e.sha for e in kept}
    new = [to_entry(c, branch, pr) for c in commits(base, args.head) if c["sha"][:7] not in known]
    if args.pr:  # fill in the PR number on this branch's earlier rows
        for e in kept:
            if e.branch == branch and e.pr == "—":
                e.pr = pr
    write(before, new + kept, after)
    print(f"Added {len(new)} row(s) for {branch}; removed {len(entries) - len(kept)} outdated row(s).")


def cmd_sort(_: argparse.Namespace) -> None:
    before, entries, after = read()
    write(before, entries, after)
    print(f"Sorted {len(entries)} row(s).")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add ledger rows for commits in base..head")
    a.add_argument("--pr", help="pull request number")
    a.add_argument("--base", help="skip commits already on this ref (default: origin/develop); ROOT = none")
    a.add_argument("--head", default="HEAD")
    a.add_argument("--branch", help="branch name to record (default: the current branch)")
    a.set_defaults(func=cmd_add)
    sub.add_parser("sort", help="re-sort and de-duplicate the ledger").set_defaults(func=cmd_sort)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
