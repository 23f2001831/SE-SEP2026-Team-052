# Vibe Studio

Multi-channel content studio: draft once, remix for every channel, review together, schedule.

This branch is the **M2 skeleton**: the frontend shell and a stub API so the app runs end to end.
Features are added milestone by milestone.

## What's in the skeleton

- **Frontend** (`frontend/`): React + Vite + Tailwind + Motion. A glassmorphism landing page at `/`, login, register, a home page listing mock campaigns, and placeholder screens for Review, Calendar, Insights, Team and Settings.
- **Backend** (`backend/`): FastAPI with in-memory mock data (`app/store.py`). Endpoints: `GET /health`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `GET /api/v1/auth/me`, `GET /api/v1/campaigns`, `GET /api/v1/content`.

Data resets on every API restart. There is no database yet.

## Run locally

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

Open http://localhost:5173 for the landing page, or go to `/login` and use a quick demo login. Demo accounts (password `123456`):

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
