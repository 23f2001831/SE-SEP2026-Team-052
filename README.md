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
  - On the database: sign-up, sign-in, refresh and sign-out, the current user and workspace, campaign and post lists, team members, overview and activity.
  - Still on sample data, scoped to the demo workspace: review board, calendar, insights, workspace settings and invites. Each moves onto the database in its own Sprint 1 PR, except the calendar and insights, which follow in M4.

## Demo mode (no backend, no login)

Demo mode is on by default. The frontend answers every API call in the browser from one shared mock data set (`frontend/src/demo/`), so you only need the frontend:

```bash
cd frontend
npm install
npm run dev
```

It signs you in as the Manager automatically. Use **Viewing as** in the header to switch between Creator, Approver, Manager and Platform Admin; the role rules (no self-approval, reasons on every decision, editing only drafts and returned posts) still apply. Changes you make last until you reload the page.

Until the frontend is connected to the API in M4, use demo mode to see the interface, and the API reference at `/docs` to try the backend.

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
- If `python3 -m venv` fails with `ensurepip is not available` (some Ubuntu and Debian installs), install the venv module first with `sudo apt install python3-venv`.

Demo accounts (password `123456`):

- `creator@demo.dev` (Creator): writes, edits and submits posts, schedules their own approved posts
- `approver@demo.dev` (Approver): approves, rejects or requests changes, always with a reason
- `manager@demo.dev` (Manager): runs the workspace (members, invites, brand and settings) and can also create and approve
- `platform@demo.dev` (Platform Admin): operates the platform; belongs to no workspace and never sees or edits content
- `maya@demo.dev` and `dev@demo.dev`: a second Creator and Approver in the same workspace
- `lena@harbor.dev` (Manager) and `omar@harbor.dev` (Creator): a second workspace, Harbor Coffee, for checking that workspaces can't see each other

Nobody approves their own post. Signing up creates a new workspace with you as its Manager.

## Tests

```bash
cd backend
.venv/bin/python -m pytest
```

Each test gets a fresh in-memory database. To run them on PostgreSQL, set `TEST_DATABASE_URL` to an empty database; CI does both.

For a milestone's test-case table, run `python scripts/test_cases.py --milestone m3` from the repository root. It runs the tests and writes `docs/m3/test-cases.md`, with the inputs, expected output and actual output of every test.

## Contributing

`develop` is the base branch; nothing is merged into `main`. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a branch: it covers branch names, commit messages, co-authoring, reviews and the [CHANGELOG.md](CHANGELOG.md) ledger.
