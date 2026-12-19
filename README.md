# Vibe Studio

Multi-channel content studio: draft once, remix for every channel, review together, schedule.

This is the **M5 build**: the frontend runs on the backend API and a real database. It covers sign-in and roles, workspaces, teams and invites, brand kits, Manager-led campaigns and the copilot, generation and editing, review with suggested edits and a Manager's sign-off, scheduling, insights and the platform console. A demo mode runs the same interface with no backend.

## What's in it

- **Frontend** (`frontend/`): React + Vite + Tailwind + Motion.
  - Landing page, login and register.
  - A home page per role: the Creator's work and posts needing changes, the Approver's queue with waiting times, the Manager's pipeline, quota, queue and campaigns.
  - New campaign brief, and a campaign studio with a core message, one AI post per channel, edit and refine, regenerate with feedback, brand-kit checks, a channel preview, version history with diffs, a copilot with pinned context, and sending posts for review.
  - Review board with reasons, comments, versions and what changed since the last decision.
  - Calendar, Insights, Team, workspace Settings, a notifications bell that opens the exact post, an invite link with a `/join` page, and the Platform Admin console, with one page each for reports (with CSV export), users, workspaces and quotas, the audit log and system health.
- **Backend** (`backend/`): FastAPI, SQLAlchemy and Alembic on SQLite (default) or PostgreSQL. Passwords are Argon2 hashes; sign-in issues short-lived access tokens and single-use refresh tokens. Every route checks the caller's workspace and role on the server. The interactive API reference is at http://localhost:8000/docs while the API runs.
  - On the database: sign-up, sign-in, refresh and sign-out; team members, roles and invites; workspace settings; brand kits with logo files, saved corrections and the brand check; campaign briefs and the brief check; the campaign copilot with pinned facts; generating, editing and refining posts and sending them for review; the review board with decisions, comments and brand flags; and notifications for review requests, decisions and comments.
  - The copilot calls a GenAI model through OpenRouter, Groq or Gemini, in that order, and falls back to an offline model, so it works with no keys (see [AI providers](#ai-providers)).
  - The calendar and insights read the database. Reach figures (impressions, clicks) are estimates until publishing reports real numbers (M5).

## Set up your machine

You need **Python 3.11 or newer**, **Node.js 20.19 or newer** (or 22.12+), npm and git. Use the block for your system, then follow [Run the app](#run-the-app).

**Windows: use WSL (Ubuntu).** In PowerShell, install WSL once and restart when it asks:

```powershell
wsl --install -d Ubuntu
```

Then open the Ubuntu terminal, clone the repository inside your Linux home folder (not under `/mnt/c`, which is slow), and follow the Ubuntu steps below.

**Ubuntu or Debian (also WSL):**

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
```

**Fedora:**

```bash
sudo dnf install -y python3 python3-pip git nodejs npm
```

**macOS** (with [Homebrew](https://brew.sh)):

```bash
brew install python@3.12 node git
```

Check the versions:

```bash
python3 --version
node --version
```

## Run the app

The app runs against the real API and database ("live mode"); this is the main way to run it. From the repository root:

```bash
scripts/dev.sh
```

The first run creates `backend/.venv`, installs the Python and npm packages, creates the tables (a SQLite file, `backend/vibe.db`) and seeds the demo data. Later runs only apply new migrations. It then starts the API on http://localhost:8000 and the app on http://localhost:5173; **Ctrl+C** stops both.

Open http://localhost:5173 and sign in with a demo account below (password `123456`). To empty the database and seed it again:

```bash
scripts/dev.sh --reset
```

You stay signed in: when the 30-minute access token runs out, the app swaps the refresh token for a new pair and repeats the call.

### Without the script

In one terminal, start the API:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/python -m uvicorn app.main:app --reload --port 8000 --no-server-header
```

In a second terminal, start the app:

```bash
cd frontend
npm ci
npm run dev
```

The app finds the API at http://localhost:8000 without any settings. To point it elsewhere, copy `frontend/.env.example` to `frontend/.env` and change `VITE_API_BASE`.

On Windows without WSL the venv's programs are in `.venv\Scripts\` instead of `.venv/bin/` (for example `.venv\Scripts\python -m app.seed`), and `scripts/dev.sh` runs in Git Bash.

## Demo mode (no backend, no sign-in)

To show the interface without the API:

```bash
cd frontend
npm run dev:demo
```

Every API call is then answered in the browser from one shared mock data set (`frontend/src/demo/`), which follows the same rules as the API. It signs you in as the Manager. Use **Viewing as** in the header to switch between Creator, Approver, Manager and Platform Admin. Changes last until you reload the page. `npm run build:demo` builds this version into `frontend/dist-demo/`.

## Trying out the API

While the API runs, open http://localhost:8000/docs. Sign in with `POST /api/v1/auth/login` (for example `manager@demo.dev` and `123456`), copy the `access_token` from the response, press **Authorize** and paste it. The token works with or without the `Bearer ` prefix.

- **Settings:** every setting has a working default. To change one, copy `backend/.env.example` to `backend/.env`. It covers the database, the token secret and lifetimes, CORS, upload limits and the AI providers. A relative SQLite path is relative to `backend/`, wherever you start the API from.
- **PostgreSQL:** set `DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/vibe`, then run the same `alembic` and `app.seed` commands.
- **Start again:** `python -m app.seed --reset` empties every table and seeds again.
- **Publishing:** the API publishes each scheduled post when its time comes, checking every `PUBLISH_INTERVAL_SECONDS` (60; `0` turns it off). No social network account can be connected yet, so a published post is recorded in Vibe Studio, with its publish attempt, activity entry and a notification for the campaign's Creator, rather than sent to the network. Several API processes can run it: each post is claimed once.
- **Long lists:** activity, the audit log and notifications come a page at a time. Campaigns, posts, the review board and the platform's users and workspaces do too when asked with `?limit=`. The `X-Next-Cursor` response header is the `before` value for the next page.
- **Deploying:** set `APP_ENV=production` and a long `SECRET_KEY`. The API then refuses to start with the development secret or a wildcard CORS origin, and the seed refuses to run. Swagger, ReDoc and `/openapi.json` are switched off unless `DOCS_ENABLED=true`, and responses add `Strict-Transport-Security`. Behind a reverse proxy, start uvicorn with `--proxy-headers` so the sign-in and sign-up limits count each visitor's own address.

## How a post gets approved

1. A **Manager** briefs a campaign: the brief, the channels, constraints every draft must keep, private notes for the Creator, and who drafts it. Only a Manager creates or deletes campaigns; reassigning a campaign tells the new Creator.
2. The **Creator** generates drafts, edits them and sends each post for review.
3. An **Approver** approves, requests changes or rejects, always with a reason. A request for changes, or a comment, can carry a **suggested edit**: the Creator sees the difference and applies it in one click, which saves a new version and tells the reviewer.
4. An Approver's approval waits for a **Manager's sign-off**. The Manager signs off (or still sends it back or rejects it); a Manager who reviews a post directly signs it off in one step.
5. The signed-off post is ready to schedule on the calendar.

Every notification opens the exact post it is about. Nobody decides a post they wrote.

Demo accounts (password `123456`):

- `creator@demo.dev` (Creator): drafts the campaigns assigned to them, applies suggested edits, sends posts for review and schedules their own signed-off posts
- `approver@demo.dev` (Approver): approves, rejects or requests changes, always with a reason, and can suggest edits
- `manager@demo.dev` (Manager): briefs and assigns campaigns, signs off approved posts, and runs the workspace (members, invites, brand and settings)
- `platform@demo.dev` (Platform Admin): operates the platform; belongs to no workspace and never sees or edits content
- `maya@demo.dev` and `dev@demo.dev`: a second Creator and Approver in the same workspace
- `lena@harbor.dev` (Manager) and `omar@harbor.dev` (Creator): a second workspace, Harbor Coffee, for checking that workspaces can't see each other

Signing up creates a new workspace with you as its Manager. A Manager invites people from **Team**; the invite gives a link (`/join?token=...`) that the new member opens to set a password and join.

## AI providers

The campaign copilot (`POST /api/v1/campaigns/{campaign_id}/chat`) and post generation ask a language model. Generation has two stages: `POST /api/v1/campaigns/{campaign_id}/generate` first writes a core message from the brief (kept until the brief or a pinned fact changes), then one post for each channel from that core message, one call per channel, within each channel's length and hashtag limits. In the studio a post can then be edited, refined (shorter, punchier, more formal, add a stat), regenerated with feedback, and sent for review (`/api/v1/pieces/{piece_id}/...`); every real change of text is a new version, labelled by what made it ("written by AI", "rewritten by AI: …", "refined: shorter", "edited"). Providers are tried in the order of `LLM_PROVIDERS` in `backend/.env`: OpenRouter, then Groq, then Gemini. One without an API key is skipped; one that fails is set aside for a minute and the next is tried. An offline model always answers last: the copilot and the brief checks still work with no keys, and generation then keeps the post's current text (no new version) and says that no AI model answered. Every call is logged with its provider, tokens and time, and uses one of the workspace's generations; the API answers 429 when the quota is used up.

To use a real model, put at least one key in `backend/.env` (`OPENROUTER_API_KEY`, `GROQ_API_KEY` or `GEMINI_API_KEY`) and restart the API. The default models are below; change one with `OPENROUTER_MODEL`, `GROQ_MODEL` or `GEMINI_MODEL`.

| Provider | Default model |
|---|---|
| OpenRouter | `nvidia/nemotron-3-ultra-550b-a55b:free` |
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
