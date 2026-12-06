# Vibe Studio

Multi-channel content studio: draft once, remix for every channel, review together, schedule.

This is the **M3 build** (Sprint 1): the full frontend, which runs on its own demo data, and the backend API on a real database. Sprint 1 covers sign-in and roles, workspaces and teams, brand kits, campaigns and the copilot, and review decisions. Generation, editing and scheduling are Sprint 2 (M4), which also connects the frontend to the API.

## What's in it

- **Frontend** (`frontend/`): React + Vite + Tailwind + Motion.
  - Landing page, login and register.
  - A home page per role: the Creator's work and posts needing changes, the Approver's queue with waiting times, the Manager's pipeline, quota, queue and campaigns.
  - New campaign brief, and a campaign studio with a core message, three AI options per channel, edit and refine, regenerate with feedback, brand-kit checks, a channel preview, version history with diffs, a copilot with pinned context, and sending posts for review.
  - Review board with reasons, comments, versions and what changed since the last decision.
  - Calendar, Insights, Team, workspace Settings, a notifications bell, and the Platform Admin console (reports with CSV export, users, workspaces and quotas, audit log, system health).
- **Backend** (`backend/`): FastAPI, SQLAlchemy and Alembic on SQLite (default) or PostgreSQL. Passwords are Argon2 hashes; sign-in issues short-lived access tokens and single-use refresh tokens. Every route checks the caller's workspace and role on the server. The interactive API reference is at http://localhost:8000/docs while the API runs.
  - On the database: sign-up, sign-in, refresh and sign-out; team members, roles and invites; workspace settings; brand kits with logo files, saved corrections and the brand check; campaign briefs and the brief check; the campaign copilot with pinned facts; generating, editing and refining posts and sending them for review; the review board with decisions, comments and brand flags; and notifications for review requests, decisions and comments.
  - The copilot calls a GenAI model through OpenRouter, Groq or Gemini, in that order, and falls back to an offline model, so it works with no keys (see [AI providers](#ai-providers)).
  - Still on sample data, scoped to the demo workspace: the calendar and insights. They move onto the database in Sprint 2 (M4).

## Run the app

The frontend talks to the real API by default.

1. Start the API (see [Run the API](#run-the-api) below) and keep it running.
2. In a second terminal:

   ```bash
   cd frontend
   cp .env.example .env    # VITE_API_BASE points at the API; leave VITE_DEMO_MODE=false
   npm install
   npm run dev
   ```

3. Open http://localhost:5173 and sign in with a demo account below (password `123456`).

You stay signed in: when the 30-minute access token runs out, the frontend swaps the refresh token for a new pair and repeats the call.

## Demo mode (no backend, no login)

To see the interface without the API, start the frontend with `VITE_DEMO_MODE=true` (in `frontend/.env`, or `VITE_DEMO_MODE=true npm run dev`). Every API call is then answered in the browser from one shared mock data set (`frontend/src/demo/`).

It signs you in as the Manager automatically. Use **Viewing as** in the header to switch between Creator, Approver, Manager and Platform Admin; the role rules (no self-approval, reasons on every decision, editing only drafts and returned posts) still apply. Changes you make last until you reload the page.

## Run the API

Needs Python 3.11 or newer. From the `backend` folder:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/alembic upgrade head          # create the tables (a SQLite file, backend/vibe.db)
.venv/bin/python -m app.seed            # add the demo workspaces, people and posts
.venv/bin/python -m uvicorn app.main:app --port 8000
```

Then open http://localhost:8000/docs, sign in with `POST /api/v1/auth/login`, and press **Authorize** with the access token.

- **Settings:** every setting has a working default. To change one, copy `backend/.env.example` to `backend/.env`. It covers the database, the token secret and lifetimes, CORS, upload limits and the AI providers.
- **PostgreSQL:** set `DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/vibe`, then run the same `alembic` and `app.seed` commands.
- **Start again:** `python -m app.seed --reset` empties every table and seeds again.
- **Deploying:** set `APP_ENV=production` and a long `SECRET_KEY`. The API then refuses to start with the development secret or a wildcard CORS origin, and the seed refuses to run.
- **AI providers:** see [below](#ai-providers).
- If `python3 -m venv` fails with `ensurepip is not available` (some Ubuntu and Debian installs), install the venv module first with `sudo apt install python3-venv`.

Demo accounts (password `123456`):

- `creator@demo.dev` (Creator): writes, edits and submits posts, schedules their own approved posts
- `approver@demo.dev` (Approver): approves, rejects or requests changes, always with a reason
- `manager@demo.dev` (Manager): runs the workspace (members, invites, brand and settings) and can also create and approve
- `platform@demo.dev` (Platform Admin): operates the platform; belongs to no workspace and never sees or edits content
- `maya@demo.dev` and `dev@demo.dev`: a second Creator and Approver in the same workspace
- `lena@harbor.dev` (Manager) and `omar@harbor.dev` (Creator): a second workspace, Harbor Coffee, for checking that workspaces can't see each other

Nobody approves their own post. Signing up creates a new workspace with you as its Manager.

## AI providers

The campaign copilot (`POST /api/v1/campaigns/{campaign_id}/chat`) and post generation ask a language model. Generation has two stages: `POST /api/v1/campaigns/{campaign_id}/generate` first writes a core message from the brief, then three options for each channel from that core message, within each channel's length and hashtag limits. In the studio a post can then be switched to another option, edited, refined (shorter, punchier, more formal, add a stat), regenerated with feedback, and sent for review (`/api/v1/pieces/{piece_id}/...`); every change is a new version. Providers are tried in the order of `LLM_PROVIDERS` in `backend/.env`: OpenRouter, then Groq, then Gemini. One without an API key is skipped; one that fails is set aside for a minute and the next is tried. An offline model always answers last, and generation then builds simple drafts from the brief, so the copilot, generation, the tests and the demo work with no keys at all. Every call is logged with its provider, tokens and time, and uses one of the workspace's generations; the API answers 429 when the quota is used up.

To use a real model, put at least one key in `backend/.env` (`OPENROUTER_API_KEY`, `GROQ_API_KEY` or `GEMINI_API_KEY`) and restart the API. The default models are below; change one with `OPENROUTER_MODEL`, `GROQ_MODEL` or `GEMINI_MODEL`.

| Provider | Default model |
|---|---|
| OpenRouter | `meta-llama/llama-3.3-70b-instruct:free` |
| Groq | `openai/gpt-oss-20b` |
| Gemini | `gemini-3.6-flash` |

## API document

[`docs/api/openapi.yaml`](docs/api/openapi.yaml) describes every endpoint: inputs, responses and error codes, the Milestone 1 user stories each one serves (`x-user-stories`), and the GenAI APIs the backend calls (`x-integrated-apis`). It is generated from the code, the same document the API serves at `/docs`. After changing a route, regenerate it from the repository root with the backend's Python:

```bash
backend/.venv/bin/python scripts/export_openapi.py
```

A test fails while the file is out of date.

## Tests

```bash
cd backend
.venv/bin/python -m pytest
```

Each test gets a fresh in-memory database. To run them on PostgreSQL, set `TEST_DATABASE_URL` to an empty database; CI does both.

For a milestone's test-case table, run `backend/.venv/bin/python scripts/test_cases.py --milestone m3` from the repository root. It runs the tests and writes [`docs/m3/test-cases.md`](docs/m3/test-cases.md), with the inputs, expected output and actual output of every test. [`docs/m3/defect-found.md`](docs/m3/defect-found.md) records a case where the actual output differed from the expected one, and how it was fixed.

## Contributing

`develop` is the base branch; nothing is merged into `main`. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a branch: it covers branch names, commit messages, co-authoring, reviews and the [CHANGELOG.md](CHANGELOG.md) ledger.
