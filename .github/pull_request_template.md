<!-- Target branch must be `develop`. Branch name: type/mN/short-slug. See CONTRIBUTING.md. -->

## What and why

<!-- One or two sentences: what this PR changes and why it's needed. -->

**Jira / issue:** <!-- e.g. SE-14 -->
**Milestone:** <!-- m2 / m3 / m4 / m5 -->

## How it was tested

- [ ] `cd backend && pytest -q`
- [ ] `cd frontend && npm run build`
- [ ] Checked in the browser as: <!-- creator / approver / manager / platform admin -->

## Screenshots

<!-- UI changes only: one per affected role. -->

## Checklist

- [ ] Up to date with `develop` (`git merge origin/develop`)
- [ ] Commit messages follow `type(mN): what changed`
- [ ] Co-author trailers only for teammates who worked on it (emails from CONTRIBUTING.md), never tools or bots
- [ ] Ledger updated: `python scripts/changelog.py add --pr <n>`, committed on its own
- [ ] No secrets, `.env` files or build output
- [ ] Stacked on another PR? Say which one, and merge that first
