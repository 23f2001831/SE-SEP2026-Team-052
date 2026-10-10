# AI Multi-Channel Content Studio

## Run locally (no Docker, no API keys)

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py          # demo users: rishav+creator / +reviewer / +admin @demo.dev, password 123456
.venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

`LLM_MODE=fake` (default) returns readable placeholder copy, so the full flow works offline:
create campaign → chat → Generate → Submit for review → (reviewer) approve / request changes → (creator) Rewrite → schedule on calendar → mock publisher publishes when due.

Tests: `cd backend && .venv/bin/pytest -q`

## What's in the box

- **Campaign copilot** chat with pinned source facts and LLM-summarised memory.
- **Two-stage generation** — one structured core message, then blog / LinkedIn / Facebook / Instagram / X / email in parallel as a background job with live progress. Every channel returns 3 options to pick from.
- **Brand checks** on every draft (length, hashtags, banned words) with one-click *Fix*, plus quick remixes (shorter, punchier, more formal…) and manual edit.
- **Gradient image cards** for every channel, editable in the Studio and exported as PNG by the server.
- **Human-in-the-loop review** — creators can't approve, nobody approves their own work, every transition is audited, comments and diffs per version.
- **Calendar** with drag-to-schedule, reschedule, unschedule, failed-publish retry; a mock publisher publishes when due.
- **Notifications**, **Insights** (pipeline, approval rate, time-to-approval, mock engagement, LLM cost/latency) and **Team** management with admin-only role changes.
- Light/dark theme.

Real LLMs: set `LLM_MODE=real` and an `OPENROUTER_API_KEY` (tiers in `LLM_TIERS`, automatic fallback).
Not included (needs paid/OAuth access): real LinkedIn/Meta publishing and real engagement analytics — the mock publisher and mock metrics stand in.

API changes: see `docs/api.md` → *v2 additions*.
