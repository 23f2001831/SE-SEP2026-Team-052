# Vibe Studio

Multi-channel content studio: draft once, remix for every channel, review together, schedule.

This is the **M5 build**: the frontend runs on the backend API and a real database. It covers sign-in and roles, workspaces, teams and invites, brand kits, Manager-led campaigns and the copilot, generation and editing with a writer and critic, AI images and an image editor, review with suggested edits and a Manager's sign-off, scheduling and publishing to connected social accounts, insights and the platform console. A demo mode runs the same interface with no backend. A hosted copy runs at https://se-sep-2026-team-052.vercel.app.

## What's in it

- **Frontend** (`frontend/`): React + Vite + Tailwind + Motion.
  - Landing page, login and register.
  - A home page per role: the Creator's work and posts needing changes, the Approver's queue with waiting times, the Manager's pipeline, quota, queue and campaigns.
  - New campaign brief, and a campaign studio with a core message, one AI post per channel (blog, LinkedIn, Facebook, Instagram and Bluesky), edit and refine, regenerate with feedback, **Write with AI** (a writer drafts and a critic scores the draft), brand-kit checks, a channel preview, version history with diffs, a copilot with pinned context, and sending posts for review.
  - An image for each post: an AI image (checked by a vision critic), a gradient or a template, or an upload, with three picture ideas written from the post and an image editor that crops to each network's size and adds text, logos and shapes.
  - Review board with reasons, comments, versions and what changed since the last decision.
  - Calendar, Insights, Team, Integrations, workspace Settings, a notifications bell that opens the exact post, an invite link with a `/join` page, and the Platform Admin console, with one page each for reports (with CSV export), users, workspaces and quotas, the audit log and system health.
- **Backend** (`backend/`): FastAPI, SQLAlchemy and Alembic on SQLite (default) or PostgreSQL. Passwords are Argon2 hashes; sign-in issues short-lived access tokens and single-use refresh tokens. Every route checks the caller's workspace and role on the server. The interactive API reference is at http://localhost:8000/docs while the API runs.
  - On the database: sign-up, sign-in, refresh and sign-out; team members, roles and invites; workspace settings; brand kits with logo files, saved corrections and the brand check; campaign briefs and the brief check; the campaign copilot with pinned facts; generating, editing and refining posts and sending them for review; the review board with decisions, comments and brand flags; and notifications for review requests, decisions and comments.
  - The copilot calls a GenAI model through OpenRouter, Groq or Gemini, in that order, and falls back to an offline model, so it works with no keys (see [AI providers](#ai-providers)).
  - The calendar and insights read the database. Insights show output and review figures; no reach figures (impressions, clicks) are shown.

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
- **Publishing:** the API publishes each scheduled post when its time comes, checking every `PUBLISH_INTERVAL_SECONDS` (10; `0` turns it off). The post goes to its channel's integration, which a Manager sets up on the **Integrations** page:
  - Bluesky, Mastodon, LinkedIn, Facebook and Instagram with a saved login or token: the post goes to the real account. Facebook and Instagram use Meta's Graph API, and Instagram fetches the image from a link, so it needs the API at a public address (`PUBLIC_BASE_URL`).
  - An integration with an endpoint URL (such as the Instavibe demo platform): the post and its image are sent there.
  - A connected integration with neither: the post is recorded in Vibe Studio (the built-in simulator).
  - An integration that isn't connected: the post is marked Failed and a notification is sent. A Manager can publish it again from the calendar.

  Every attempt is kept with the post. Several API processes can run the scheduler: each post is claimed once.
- **Long lists:** activity, the audit log and notifications come a page at a time. Campaigns, posts, the review board and the platform's users and workspaces do too when asked with `?limit=`. The `X-Next-Cursor` response header is the `before` value for the next page.
- **Deploying:** set `APP_ENV=production` and a long `SECRET_KEY`. The API then refuses to start with the development secret or a wildcard CORS origin, and the seed refuses to run. Swagger, ReDoc and `/openapi.json` are switched off unless `DOCS_ENABLED=true`, and responses add `Strict-Transport-Security`. Behind a reverse proxy, start uvicorn with `--proxy-headers` so the sign-in and sign-up limits count each visitor's own address.

## How a post gets approved

1. A **Manager** briefs a campaign: the brief, the channels, constraints every draft must keep, private notes for the Creator, and who drafts it. Only a Manager creates or deletes campaigns; reassigning a campaign tells the new Creator.
2. The **Creator** generates drafts, edits them and sends each post for review.
3. An **Approver** approves or requests changes, always with a reason. A request for changes, or a comment, can carry a **suggested edit**: the Creator sees the difference and applies it in one click, which saves a new version and tells the reviewer.
4. An Approver's approval waits for a **Manager's sign-off**. The Manager signs off (or still sends it back or drops it); a Manager who reviews a post directly signs it off in one step. Only a Manager can drop a post, and a dropped post is final.
5. A **Manager** schedules the signed-off post on the calendar, or publishes it at once.

Every notification opens the exact post it is about. Nobody decides a post they wrote, except a workspace's only Manager once nobody else can.

Demo accounts (password `123456`):

- `creator@demo.dev` (Creator): drafts the campaigns assigned to them, adds images, applies suggested edits and sends posts for review
- `approver@demo.dev` (Approver): approves or requests changes, always with a reason, and can suggest edits
- `manager@demo.dev` (Manager): briefs and assigns campaigns, signs off or drops posts, schedules and publishes, and runs the workspace (members, invites, brand, integrations and settings)
- `platform@demo.dev` (Platform Admin): operates the platform; belongs to no workspace and never sees or edits content
- `maya@demo.dev` and `dev@demo.dev`: a second Creator and Approver in the same workspace
- `lena@harbor.dev` (Manager) and `omar@harbor.dev` (Creator): a second workspace, Harbor Coffee, for checking that workspaces can't see each other

Signing up creates a new workspace with you as its Manager. A Manager invites people from **Team**; the invite gives a link (`/join?token=...`) that the new member opens to set a password and join.

## AI providers

The campaign copilot (`POST /api/v1/campaigns/{campaign_id}/chat`) and post generation ask a language model. Generation has two stages: `POST /api/v1/campaigns/{campaign_id}/generate` first writes a core message from the brief (kept until the brief or a pinned fact changes), then one post for each channel from that core message, one call per channel, within each channel's length and hashtag limits. In the studio a post can then be edited, refined (shorter, punchier, more formal, add a stat), regenerated with feedback, and sent for review (`/api/v1/pieces/{piece_id}/...`); every real change of text is a new version, labelled by what made it ("written by AI", "rewritten by AI: …", "refined: shorter", "edited"). The copilot tries providers in the order of `LLM_PROVIDERS` in `backend/.env` (OpenRouter, then Groq, then Gemini); drafts try `WRITER_PROVIDERS` first (Gemini, then Groq, then OpenRouter). One without an API key is skipped; one that fails is set aside for a minute and the next is tried. An offline model always answers last: the copilot and the brief checks still work with no keys, and generation then keeps the post's current text (no new version) and says that no AI model answered. Every call is logged with its provider, tokens and time, and uses one of the workspace's generations; the API answers 429 when the quota is used up.

To use a real model, put at least one key in `backend/.env` (`OPENROUTER_API_KEY`, `GROQ_API_KEY` or `GEMINI_API_KEY`) and restart the API. The default models are below; change one with `OPENROUTER_MODEL`, `GROQ_MODEL` or `GEMINI_MODEL`.

| Provider | Default model |
|---|---|
| OpenRouter | `nvidia/nemotron-3-ultra-550b-a55b:free` |
| Groq | `openai/gpt-oss-20b` |
| Gemini | `gemini-3.6-flash` |

### Write with AI and the critic

**Write with AI** on a post (`POST /api/v1/pieces/{piece_id}/ai-draft`) runs a writer and a critic. The writer drafts; the critic scores the draft from 1 to 5 on brand tone, clarity, channel fit, facts from the brief and call to action (and on following the instruction, when one is given). A draft passes when every score is 4 or more and the brand and length checks raise nothing; otherwise the writer revises, for at most three rounds, and the best draft is kept. The critic tries `CRITIC_PROVIDERS` (a Groq model, `qwen/qwen3.8-27b`, then OpenRouter, then Gemini) and tries the writer's own provider last, so a model doesn't grade its own draft while another one answers.

### Images

`POST /api/v1/pieces/{piece_id}/images/ai` draws a post's image in one of four styles (photo, illustration, 3D, minimal) at the channel's size. Image services are tried in the order of `IMAGE_PROVIDERS`: Cloudflare Workers AI (`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`), Together AI (`TOGETHER_API_KEY`), OpenRouter (with `OPENROUTER_IMAGE_MODEL` set) and Pollinations (works without a key). A vision critic scores the picture and asks for one redraw if it falls short; if no service answers, the API returns 502 and nothing is saved. Images and logos are stored in `backend/uploads`, or in Cloudflare R2 when the `R2_*` settings are filled in.

## API document

[`docs/api/openapi.yaml`](docs/api/openapi.yaml) describes every endpoint: inputs, responses and error codes, the user stories each one serves, as revised in M5 (`x-user-stories`), and the GenAI APIs the backend calls (`x-integrated-apis`). It is generated from the code, the same document the API serves at `/docs`. After changing a route, regenerate it from the repository root with the backend's Python:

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
