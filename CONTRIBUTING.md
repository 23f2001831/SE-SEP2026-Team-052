# Contributing to this project

These are the working rules for everyone on Team 052. They exist so five people can work on one repository without overwriting each other, so reviewers can follow every change, and so each person's contribution is visible in the history the course grades.

If a rule gets in the way, raise it in the next stand-up and change this file through a PR. Don't quietly work around it.

## The short version

1. **`develop` is the base branch.** Every branch starts from `develop`, and every PR targets `develop`.
2. **Nothing is ever merged or pushed into `main`.** CI fails any PR that targets it.
3. **No direct pushes to `develop`.** Every change goes through a pull request with one approval and green CI.
4. **One task, one branch, one PR.** Name branches `type/mN/short-slug`.
5. **Commit messages follow `type(mN): what changed`.** One logical change per commit.
6. **Credit teammates you worked with** using a `Co-authored-by:` trailer. Only teammates, never tools or bots.
7. **Every PR adds its commits to the [CHANGELOG.md](CHANGELOG.md) ledger.**
8. **Merge with "Create a merge commit".** Never squash or rebase-merge.
9. **Never commit secrets.** That means `.env` files, API keys and passwords.

## Team and roles

| Member | Primary role | Secondary role | Co-author email | GitHub |
|---|---|---|---|---|
| Rishav Bairagya | Product Manager | Scrum Master | `132845700+Vahsir7@users.noreply.github.com` | `Vahsir7` |
| Kirandwip Paul | Backend Developer | Frontend Developer | `134923465+23f2001831@users.noreply.github.com` | `23f2001831` |
| Shaurya Rathi | Tester | Backend Developer | `156876183+Bravery-08@users.noreply.github.com` | `Bravery-08` |
| Sohini Singha Chowdhury | Backend Developer | Product Manager | `170139810+23f2005416@users.noreply.github.com` | `23f2005416` |
| Raunak Dey | Code Reviewer | Tester | `raunakdey.07@gmail.com` | `raunakdey-07` |

The **Code Reviewer** is the default reviewer on every PR.

## Branches

| Branch | Purpose | Who writes to it |
|---|---|---|
| `develop` | The integration branch. Always runnable, always green | Merged PRs only |
| `main` | Frozen. Kept only as the repository's root | Nobody |
| `test-demo` | Frozen reference implementation from before M2. M3+ work ports pieces of it into `develop` through normal branches | Nobody |
| `type/mN/slug` | Your work for one task | You (plus anyone pairing with you) |

### Naming

```
<type>/m<milestone>/<short-slug>
```

- **type** is one of:
  - `feat`: new behaviour
  - `fix`: a bug fix
  - `chore`: tooling, config, dependencies or CI
  - `docs`: documentation only
  - `test`: tests only
  - `refactor`: restructuring with no behaviour change
- **milestone** is the milestone the work is for: `m1` to `m5`.
- **slug** is lowercase words joined by hyphens. Keep it to roughly three to five words. Add the Jira key at the front if there is one.

Examples: `feat/m3/campaign-api`, `fix/m2/calendar-past-dates`, `docs/m3/swagger-yaml`, `feat/m3/se-14-brand-kit-crud`.

CI rejects names that don't match `^(feat|fix|chore|docs|test|refactor)/m[1-5]/[a-z0-9][a-z0-9-]*$`.

## Day-to-day workflow

```bash
# 1. Start from the latest develop
git fetch origin
git switch -c feat/m3/campaign-api origin/develop

# 2. Work in small commits (see "Commit messages")
git add -p
git commit

# 3. Push early and open a *draft* PR against develop, so the team can see what's in progress
git push -u origin feat/m3/campaign-api
gh pr create --draft --base develop --fill

# 4. Stay in sync while you work: merge develop in, don't rebase pushed commits
git fetch origin && git merge origin/develop

# 5. Before asking for review: run the checks, then record your commits in the ledger
(cd backend && pytest -q) && (cd frontend && npm run build)
python scripts/changelog.py add --pr <number>
git add CHANGELOG.md && git commit -m "docs(changelog): record feat/m3/campaign-api commits"
git push
gh pr ready
```

If you have uncommitted local edits that block `git switch`, stash them first: run `git stash push <files>`, then `git stash pop` once you're back. You can also use a second checkout with `git worktree add ../repo-review <branch>`.

**Never force-push a branch someone else has pulled.** You may rebase or amend commits you haven't pushed yet. After that, rerun `python scripts/changelog.py add`, which drops your ledger rows for commits that are no longer on your branch.

## Commit messages

```
<type>(<scope>): <what changed, imperative, under 72 characters>

<optional body: why the change was needed and anything a reviewer should know>

<optional trailers, e.g. Co-authored-by:>
```

- **type:** the branch types above, plus `ci`, `build`, `perf`, `style` and `revert`.
- **scope:** the milestone (`m2`, `m3`, …). For ledger-only commits use `changelog`.
- **Imperative mood:** "add invite endpoint", not "added" or "adds".
- **One logical change per commit.** "Fix the role check and rename the tab" should be two commits.
- **No "wip", "update" or "misc" commits** on a branch you open for review. Clean them up before pushing.
- **Write the body for the reader in three months.** Explain why the change was needed; the diff already shows what changed.

Good:

```
fix(m2): reject scheduling a post at a time that has already passed
feat(m3): campaign CRUD endpoints with workspace scoping
test(m3): cover brand-kit cascade delete
docs(changelog): record fix/m2/calendar-past-dates commits
```

Not acceptable: `final`, `changes`, `fixed stuff`, `Update Review.tsx`.

CI checks the first line of every non-merge commit in a PR against this format.

## Co-authoring

Add a `Co-authored-by:` trailer when a teammate actually shared the work on that commit. That means you paired on it, designed the solution together, or they wrote part of the change.

```
feat(m3): campaign CRUD endpoints with workspace scoping

Kirandwip and I paired on the scoping rules.

Co-authored-by: Kirandwip Paul <134923465+23f2001831@users.noreply.github.com>
```

- Put trailers at the very end, after one blank line, one per person.
- Copy the name and email from the **Team and roles** table, so GitHub links the commit to their profile.
- **Reviewing a PR is not co-authoring.** Reviewers are credited in the ledger's **Reviewers** column, read from GitHub's review record.
- **Only Team 052 members can be co-authors.** Never add tools, AI assistants or bots. If a tool inserts a trailer automatically, delete it before you commit.

In the ledger, co-authors are listed after the author, as `Name (with Name)`, from these trailers.

## The CHANGELOG ledger

[CHANGELOG.md](CHANGELOG.md) is the team's ledger. It has one row for every non-merge commit, grouped by date with the newest first: short commit id, branch, author (with any co-authors), the PR's reviewers, PR and message. It's the quick answer to "who did what, when, and where".

**Rules:**

1. **Add your commits to the ledger before asking for review.** CI doesn't check this; the reviewer does.
2. **Generate rows with the script. Don't type them by hand.**
   ```bash
   python scripts/changelog.py add --pr <number>   # rows for commits on this branch that aren't in develop yet
   ```
3. **Commit the ledger update on its own**, as `docs(changelog): record <branch> commits`. Commits that only touch `CHANGELOG.md` aren't listed, because a commit can't contain its own id.
4. **If you amend or rebase unpushed commits, rerun `add`.** It removes your branch's rows for commits that are no longer on the branch.
5. **If `CHANGELOG.md` conflicts when you merge `develop` in,** keep both sides and run `python scripts/changelog.py sort`. `.gitattributes` makes git merge this file by keeping both sides, so conflicts should be rare.
6. **Never rewrite or delete other people's rows.** The ledger is append-only history. The script fills in the Reviewers and PR columns on any row; that's the only exception.
7. **Merge commits aren't listed.** The PR number on each row tells you where it was merged.
8. **Reviewers fill themselves in.** `add` reads every PR's reviewers from GitHub with the GitHub CLI (`gh`), so a PR reviewed after its rows were added gets its names in the next ledger update. Reviewers are everyone who reviewed or commented, except the PR's author and bots. Without `gh`, run `python scripts/changelog.py reviewers` later on a machine that has it.
9. **Commit under your own name.** Set `git config user.name` to your name as it is in **Team and roles**. If commits already went out under another name, add `Your Name <the commit's email>` to `.mailmap`, and the ledger uses that name.

The **Milestones** table at the top of the ledger is updated at each submission (see "Milestones and submissions").

## Pull requests

**Before opening:**
- The branch is up to date with `develop`.
- Backend tests and the frontend build pass locally.
- New behaviour has tests.
- The ledger is updated.

**Size:** aim for under about 400 changed lines. If a PR grows past that, split it, for example backend first and frontend second.

**Description:** use the template that GitHub loads automatically. It asks for:
- what changed and why
- the linked Jira card or issue
- how you tested it
- screenshots for any UI change, taken as each role it affects
- a checklist

**To merge, a PR needs:**
- one approving review from someone other than the author
- every review comment resolved
- green CI: branch name, commit messages, backend tests and frontend build
- the ledger updated (the reviewer checks this)

**Merging:**
- **The author merges** once it's approved, using **Create a merge commit**.
- Squash and rebase merging are turned off. Squashing would erase individual commits and authorship, and would add automatic co-author trailers.
- Delete the branch after merging.

**Stacked PRs:** if your branch builds on someone else's unmerged branch, say so in the description and merge in order. After the first one merges, merge `develop` into the next branch.

**Resolving conflicts:** resolve on your feature branch (`git merge origin/develop`), never on `develop`. Run the tests before pushing the resolution.


## Testing expectations

| Change | Minimum |
|---|---|
| New or changed API endpoint | pytest for the success case and each error status (401, 403, 404, 409, 422) |
| Role or permission rule | a test per role that should be allowed and per role that shouldn't |
| Frontend change | `npm run build` passes (type check plus build); a manual check in the browser as each affected role |
| Bug fix | a test that fails before the fix and passes after |

For course reports, record test cases in `docs/testing.md` with these columns: API or page, inputs, expected result, actual result, pass or fail. Cases where the actual result differed from the expected one, and how they were fixed, are worth keeping.

## Issues, Jira and the Kanban board

- Every task is a Jira card before work starts. Put the Jira key in the branch name or the PR title. (Let's try this)
- Columns follow the work: **To Do**, then **In Progress** (branch pushed), then **In Review** (PR ready), then **Done** (merged to `develop`).
- Bugs you notice but aren't fixing right now get a GitHub issue straight away. Don't fix them silently inside an unrelated PR.

## Milestones and submissions

1. **Freeze `develop` 24 hours before a deadline.** After that, only fixes for that submission are merged.
2. Update the **Milestones** table in `CHANGELOG.md` (milestone, date, tag, PRs) in a `docs/mN/...` PR.
3. Tag the merged result: `git tag -a m2 -m "Milestone 2 submission" origin/develop && git push origin m2`.
4. Build submission zips from the tag, so what's submitted matches the repo exactly:
   ```bash
   git archive --format=zip --prefix=frontend/ -o m2-frontend.zip m2:frontend
   ```

## Secrets, data and large files

- **Never commit:**
  - `.env` files (only `.env.example`, with placeholders)
  - API keys, passwords or tokens
  - real user data
  - `node_modules/`, virtual environments or build output
- **If you push a secret by accident, rotate the key.** Deleting the file isn't enough: it stays in history.
- **Report screenshots** go in `docs/screenshots/<milestone>/`, and should be under about 1 MB each. Don't commit videos; link to them.
- **New dependencies** get their own commit with the reason in the body, for example `build(m3): add alembic for migrations`.


## When something goes wrong

| Situation | What to do |
|---|---|
| Committed to the wrong branch (not pushed) | Run `git switch -c the-right-branch`, then reset the wrong branch to its remote: `git branch -f wrong-branch origin/wrong-branch` |
| Pushed to the wrong branch | Don't force-push. Tell the reviewer, and revert with `git revert <sha>` in a PR |
| `develop` is broken after a merge | Whoever merged opens a `fix/mN/...` PR straight away, or reverts the merge with `git revert -m 1 <merge-sha>` in a PR |
| Pushed a secret | Tell the team, rotate the key, then clean up |
| Forgot to update the ledger | Run `python scripts/changelog.py add --pr <n>` and commit `CHANGELOG.md` on its own |
| CI fails on the branch name | Rename the branch: `git branch -m new-name && git push origin -u new-name && git push origin --delete old-name`, then open a new PR |
