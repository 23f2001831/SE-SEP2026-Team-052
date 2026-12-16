#!/usr/bin/env python3
"""Maintain the commit ledger in CHANGELOG.md.

The ledger lists every non-merge commit, grouped by date (newest first), with
its short id, branch, author, the PR's reviewers, PR and message. Commits that
only touch CHANGELOG.md are not listed (they would have to contain their own id).

  python scripts/changelog.py add [--pr 12]        # add rows for this branch's commits that aren't in develop yet
  python scripts/changelog.py reviewers [--pr 12]  # fill in who reviewed each PR, from GitHub (needs gh)
  python scripts/changelog.py sort                 # tidy the ledger, e.g. after resolving a merge conflict

Authors are the names in .mailmap where it has one for the commit's email, so a
wrong user.name on someone's machine is fixed in one place.

Reviewers are the people who reviewed or commented on the PR on GitHub, other
than its author and the row's own author. They're read with the GitHub CLI
(`gh`); without it, the column is left as it is. `add` refreshes every PR's
reviewers, so a PR reviewed after its rows were added is filled in by the next
ledger update. Rows of a merged PR that have no PR number get it from their
branch name.

Standard library only. Run from the repository root.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path

CHANGELOG = Path("CHANGELOG.md")
CONTRIBUTING = Path("CONTRIBUTING.md")
TEAM_HEADING = "## Team and roles"
START, END = "<!-- ledger:start -->", "<!-- ledger:end -->"
IST = timezone(timedelta(hours=5, minutes=30))  # dates are recorded in Indian time
HEADER = "| Commit | Branch | Author | Reviewers | PR | Message |\n|---|---|---|---|---|---|"
ROW_RE = re.compile(r"^\| `([0-9a-f]{7,40})` \| `([^`]+)` \| (.*?) \| (.*?) \| (.*?) \| (.*) \|$")
DATE_RE = re.compile(r"^### (\d{4}-\d{2}-\d{2})$")
BOTS = {"github-actions", "copilot", "copilot-pull-request-reviewer", "dependabot", "vercel"}
SEP = "\x1f"


@dataclass
class Entry:
    date: str
    sha: str
    branch: str
    author: str
    reviewers: str
    pr: str
    message: str

    def row(self) -> str:
        return f"| `{self.sha}` | `{self.branch}` | {self.author} | {self.reviewers} | {self.pr} | {self.message} |"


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
    fmt = SEP.join(["%H", "%aN", "%aI", "%(trailers:key=Co-authored-by,valueonly,separator=%x1e)", "%s"])
    out = []
    for line in git("log", "--no-merges", f"--format={fmt}", *rng).splitlines():
        sha, author, when, co, subject = line.split(SEP, 4)
        if not changelog_only(sha):
            out.append({"sha": sha, "author": author, "when": when, "co": co, "subject": subject})
    return out


def to_entry(c: dict, branch: str, pr: str) -> Entry:
    names = [re.sub(r"\s*<[^>]*>\s*$", "", n).strip() for n in c["co"].split("\x1e") if n.strip()]
    author = c["author"] + (f" (with {', '.join(names)})" if names else "")
    return Entry(
        date=datetime.fromisoformat(c["when"]).astimezone(IST).strftime("%Y-%m-%d"),
        sha=c["sha"][:7], branch=branch, author=author, reviewers="—",
        pr=pr, message=c["subject"].replace("|", "\\|"),
    )


# ---------- reviewers, from GitHub ----------

def gh(*args: str) -> str | None:
    """The GitHub CLI's output, or None when gh is missing, signed out or the call fails."""
    try:
        return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


@cache
def team_names() -> dict[str, str]:
    """GitHub login -> name, from the GitHub column of CONTRIBUTING.md's Team and roles table."""
    if not CONTRIBUTING.exists():
        return {}
    lines = CONTRIBUTING.read_text(encoding="utf-8").splitlines()
    if TEAM_HEADING not in lines:
        return {}
    names, column = {}, None
    for line in lines[lines.index(TEAM_HEADING) + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if column is None:
            column = next((i for i, c in enumerate(cells) if c.lower() == "github"), -1)
        elif 0 <= column < len(cells) and (login := cells[column].strip("`@ ")):
            names[login.lower()] = cells[0]
    return names


@cache
def display_name(login: str) -> str:
    if name := team_names().get(login.lower()):
        return name
    profile = gh("api", f"users/{login}", "--jq", ".name // empty")
    return (profile or "").strip() or login


@cache
def github_prs() -> dict[int, dict] | None:
    """Every PR on GitHub with its author, branch, reviews and comments, in one call; None if gh can't be asked."""
    out = gh("pr", "list", "--state", "all", "--limit", "1000", "--json",
             "number,author,headRefName,mergedAt,reviews,comments")
    return None if out is None else {p["number"]: p for p in json.loads(out)}


def pr_reviewers(pr: str) -> list[str] | None:
    """Who reviewed or commented on the PR, other than its author, in order; None if GitHub can't be asked."""
    number = pr.lstrip("#")
    prs = github_prs()
    if not number.isdigit() or prs is None:
        return None
    data = prs.get(int(number))
    if data is None:
        return None
    author = (data.get("author") or {}).get("login", "")
    items = [(r.get("submittedAt") or "", r) for r in data.get("reviews") or []]
    items += [(c.get("createdAt") or "", c) for c in data.get("comments") or []]
    logins: list[str] = []
    for _, item in sorted(items, key=lambda pair: pair[0]):
        login = (item.get("author") or {}).get("login") or ""
        if login and login != author and login.lower() not in BOTS and not login.endswith("[bot]") and login not in logins:
            logins.append(login)
    return [display_name(login) for login in logins]


def fill_pr_numbers(entries: list[Entry]) -> None:
    """Give rows without a PR number the number of the merged PR their branch came from, when there is one."""
    prs = github_prs()
    if prs is None:
        return
    merged: dict[str, list[int]] = {}
    for number, p in prs.items():
        if p.get("mergedAt"):
            merged.setdefault(p.get("headRefName") or "", []).append(number)
    for e in entries:
        if e.pr == "—" and len(merged.get(e.branch, [])) == 1:
            e.pr = f"#{merged[e.branch][0]}"


def fill_reviewers(entries: list[Entry], pr: str | None) -> dict[str, list[str] | None]:
    """Set the Reviewers cell on the rows of one PR, or of every PR, leaving rows unchanged where GitHub can't say."""
    if pr is None:
        fill_pr_numbers(entries)
    found: dict[str, list[str] | None] = {}
    for e in entries:
        if e.pr == "—" or (pr and e.pr != pr):
            continue
        if e.pr not in found:
            found[e.pr] = pr_reviewers(e.pr)
        names = found[e.pr]
        if names is None:
            continue
        own = e.author.split(" (with ")[0]
        e.reviewers = ", ".join(n for n in names if n != own) or "—"
    return found


# ---------- commands ----------

def cmd_add(args: argparse.Namespace) -> None:
    branch = args.branch or git("rev-parse", "--abbrev-ref", "HEAD").strip()
    base = None if args.base == "ROOT" else (args.base or default_base())
    pr = f"#{args.pr.lstrip('#')}" if args.pr else "—"
    if args.pr and not args.pr.lstrip("#").isdigit():
        sys.exit(f"--pr takes the pull request's number, like 12, not {args.pr!r}.")
    before, entries, after = read()
    # Drop this branch's rows whose commits are no longer on it (after an amend or rebase).
    kept = [e for e in entries if e.branch != branch or on_branch(e.sha, args.head)]
    known = {e.sha for e in kept}
    new = [to_entry(c, branch, pr) for c in commits(base, args.head) if c["sha"][:7] not in known]
    if args.pr:  # fill in the PR number on this branch's earlier rows
        for e in kept:
            if e.branch == branch and e.pr == "—":
                e.pr = pr
    found = fill_reviewers(new + kept, None)
    write(before, new + kept, after)
    print(f"Added {len(new)} row(s) for {branch}; removed {len(entries) - len(kept)} outdated row(s).")
    if found and all(names is None for names in found.values()):
        print("Reviewers not updated: install the GitHub CLI and run `gh auth login`.")


def cmd_reviewers(args: argparse.Namespace) -> None:
    pr = f"#{args.pr.lstrip('#')}" if args.pr else None
    before, entries, after = read()
    found = fill_reviewers(entries, pr)
    if not found:
        sys.exit(f"No rows for PR {pr}." if pr else "No rows have a PR number.")
    write(before, entries, after)
    for number, names in sorted(found.items(), key=lambda kv: int(n) if (n := kv[0].lstrip("#")).isdigit() else 0):
        print(f"{number}: " + ("couldn't ask GitHub (is gh installed and signed in?)" if names is None
                               else ", ".join(names) or "no reviews or comments"))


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
    r = sub.add_parser("reviewers", help="fill in each PR's reviewers from GitHub (needs gh)")
    r.add_argument("--pr", help="only this pull request (default: every PR in the ledger)")
    r.set_defaults(func=cmd_reviewers)
    sub.add_parser("sort", help="re-sort and de-duplicate the ledger").set_defaults(func=cmd_sort)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
