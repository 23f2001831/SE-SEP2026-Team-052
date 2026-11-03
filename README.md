# Vibe Studio

Multi-channel content studio: draft once, remix for every channel, review together, schedule.

This branch is the **M2 skeleton**: the frontend shell and a stub API so the app runs end to end.
Features are added milestone by milestone.

## What's in the skeleton

- **Frontend** (`frontend/`): React + Vite + Tailwind + Motion. A glassmorphism landing page at `/`, login, register, a home page listing mock campaigns, and placeholder screens for Review, Calendar, Insights, Team and Admin.
- **Backend** (`backend/`): FastAPI with in-memory mock data (`app/store.py`). Endpoints: `GET /health`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `GET /api/v1/auth/me`, `GET /api/v1/campaigns`, `GET /api/v1/content`.

Data resets on every API restart. There is no database yet.

## Run locally

Backend (port 8000):

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Frontend (port 5173):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 for the landing page, or go to `/login` and use a quick demo login. Demo accounts (password `123456`):

- `rishav+creator@demo.dev` (Creator)
- `rishav+reviewer@demo.dev` (Managing Director)
- `rishav+admin@demo.dev` (Admin)

## Tests

```bash
cd backend
.venv/bin/pytest
```
