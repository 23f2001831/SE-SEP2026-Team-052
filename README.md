# Vibe Studio

Multi-channel content studio: draft once, remix for every channel, review together, schedule.

This is the **M2 build**: the full frontend running on mock data, plus the stub API that later milestones grow into the real backend.

## What's in it

- **Frontend** (`frontend/`): React + Vite + Tailwind + Motion.
  - Landing page, login and register.
  - A home page per role: the Creator's work and posts needing changes, the Approver's queue with waiting times, the Manager's pipeline, quota, queue and campaigns.
  - New campaign brief, and a campaign studio with a core message, three AI options per channel, edit and refine, regenerate with feedback, brand-kit checks, a channel preview, version history with diffs, a copilot with pinned context, and sending posts for review.
  - Review board with reasons, comments, versions and what changed since the last decision.
  - Calendar, Insights, Team, workspace Settings, a notifications bell, and the Platform Admin console (reports with CSV export, users, workspaces and quotas, audit log, system health).
- **Backend** (`backend/`): FastAPI with in-memory mock data (`app/store.py`). Endpoints: `GET /health`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `GET /api/v1/auth/me`, `GET /api/v1/campaigns`, `GET /api/v1/content`.

Data resets on every API restart. There is no database yet.

## Demo mode (no backend, no login)

Demo mode is on by default. The frontend answers every API call in the browser from one shared mock data set (`frontend/src/demo/`), so you only need the frontend:

```bash
cd frontend
npm install
npm run dev
```

It signs you in as the Manager automatically. Use **Viewing as** in the header to switch between Creator, Approver, Manager and Platform Admin; the role rules (no self-approval, reasons on every decision, editing only drafts and returned posts) still apply. Changes you make last until you reload the page.

To run against the stub API instead, start the backend below and set `VITE_DEMO_MODE=false` (for example in `frontend/.env.local`). The stub API covers login, campaigns, content, review, calendar, insights, team and settings; the studio, notifications and platform console need demo mode until their endpoints land in M3.

## Run with the stub API

Backend (port 8000, needs Python 3.11 or newer):

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --port 8000
```

There's no seed step: the demo accounts and sample data below are created in memory (`app/store.py`) every time the API starts, and restarting the API resets them. If `python3 -m venv` fails with `ensurepip is not available` (some Ubuntu and Debian installs), install the venv module first with `sudo apt install python3-venv`.

Frontend (port 5173):

```bash
cd frontend
npm install
npm run dev
```

With `VITE_DEMO_MODE=false`, open http://localhost:5173 for the landing page, or go to `/login` and use a quick demo login. Demo accounts (password `123456`):

- `creator@demo.dev` (Creator): writes, edits and submits posts, schedules their own approved posts
- `approver@demo.dev` (Approver): approves, rejects or requests changes, always with a reason
- `manager@demo.dev` (Manager): runs the workspace (members, invites, brand and settings) and can also create and approve
- `platform@demo.dev` (Platform Admin): operates the platform; belongs to no workspace and never sees or edits content

Nobody approves their own post. Signing up creates a new workspace with you as its Manager.

## Tests

```bash
cd backend
.venv/bin/python -m pytest
```

## Contributing

`develop` is the base branch; nothing is merged into `main`. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a branch: it covers branch names, commit messages, co-authoring, reviews and the [CHANGELOG.md](CHANGELOG.md) ledger.
