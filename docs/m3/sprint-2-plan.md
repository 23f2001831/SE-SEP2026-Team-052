# Sprint 2 plan (M4, 23 Nov to 6 Dec 2026)

The draft plan for the next sprint, from the M2 schedule and what Sprint 1 left open. The Sprint 1 feedback session (21 Nov, [user-feedback.md](user-feedback.md)) asked for no changes. Confirm the plan at Sprint Planning and assign owners there.

## Goal

A creator can go from a brief to three copy options per channel, edit and refine them, send them for review and schedule the approved ones, with the frontend using the real API instead of demo data.

## Stories

| Story | What it needs | Builds on (Sprint 1) |
|---|---|---|
| US2: multiple copy options | Generation endpoint: a core message, then 3 options per channel, through the model router | Model router and call log, generation context, brief check |
| US6: platform formats | One piece per channel in the brief, each within its channel's limits | Brand check's channel limits |
| US7: platform captions | Captions within each channel's length and hashtag limits | Brand check |
| US4: edit in the app | Edit a piece's text; every edit is a new immutable version | Versions on the database |
| US5: regenerate one part | Regenerate one piece, or refine one aspect, with feedback, leaving the rest unchanged | Model router, versions |
| US8: approval workflow | Submit for review; editing an approved post withdraws the approval (M1 A3); approval tied to a version | Review decisions on the database |
| US9: comments | Notifications to the author when someone comments or decides | Comments on the database |
| Scheduling | Calendar and scheduling on the database; approved posts only | Sample calendar (replace) |
| Insights | Numbers from the database instead of sample data | Sample insights (replace) |

Sprint 1 also moved review decisions and comments onto the database ahead of plan, so US8 and US9 need only the workflow parts above.

## Technical tasks

- Connect the frontend to the API: turn demo mode off by default, sign in for real, and map the studio's calls to the new endpoints (campaign detail, pins, generation, piece edits).
- Quotas: show remaining generations and stop at the limit with a clear message (the router already returns 429).
- Brand consistency test set for US3's 90% target: a fixed set of briefs, checked by the brand check.
- Keep `docs/api/openapi.yaml` current (`backend/.venv/bin/python scripts/export_openapi.py`) and the test-case table (`backend/.venv/bin/python scripts/test_cases.py --milestone m4`).

## Follow-ups from the Sprint 1 reviews

Found while reviewing the Sprint 1 PRs; none blocks a feature, but each should be done before the frontend uses the API.

- **Two people at once:** two reviewers deciding the same post at the same moment can both succeed, and two uploads at once can pass the 10-logo limit. Lock the row while checking (`with_for_update()` on PostgreSQL).
- **Frontend types:** the API's ids are numbers; the frontend's review types still say `string`. Fix the types when the studio is connected to the API.

## Carried over

- Verilore memory integration: not in Sprint 2 unless the team decides otherwise at planning.

## Owners

| Task | Owner | Reviewer |
|---|---|---|
| | | Raunak Dey |
