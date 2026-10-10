# AI Multi-Channel Content Studio

Write one campaign brief and get on-brand drafts for blog, LinkedIn, Facebook, Instagram, X and email. A human reviews every piece before it is scheduled and published.

**Stack:** FastAPI · SQLAlchemy (SQLite or Postgres) · APScheduler · React 18 · Vite · Tailwind · Motion · TanStack Query.

---

## 1. Prerequisites

| Tool | Version |
|---|---|
| Python | 3.12 or newer |
| Node.js | 20 or newer (with npm) |
| Git | any |
| Docker (optional) | 24 or newer, with Compose |

You don't need an LLM API key to run the app. The built-in **fake** model returns realistic placeholder copy.

---

## 2. Install and run locally (recommended)

### Backend: API on http://localhost:8000

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env              # edit if needed (see §4)
.venv/bin/python seed.py          # demo users + sample campaign
.venv/bin/uvicorn app.main:app --reload --port 8000
```

On Windows, use `.venv\Scripts\` instead of `.venv/bin/`.

The backend uses SQLite (`backend/dev.db`) by default and creates the tables on startup. Interactive API docs are at http://localhost:8000/docs.

### Frontend: web app on http://localhost:5173

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

If the API runs somewhere else, start the frontend with `VITE_API_BASE=http://host:port npm run dev`.

### Demo accounts (created by `seed.py`)

| Role | Email | Password |
|---|---|---|
| Creator | `rishav+creator@demo.dev` | `123456` |
| Reviewer | `rishav+reviewer@demo.dev` | `123456` |
| Admin | `rishav+admin@demo.dev` | `123456` |

In dev builds, the login page has one-click buttons for each role.

---

## 3. Run with Docker (Postgres)

```bash
cp .env.example .env              # set JWT_SECRET; keep DATABASE_URL pointing at "db"
docker compose up --build
docker compose exec api alembic upgrade head
docker compose exec api python seed.py
```

This starts the API on :8000, the web app on :5173 and Postgres on :5432.

---

## 4. Configuration (`backend/.env`)

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_URL` | `sqlite+aiosqlite:///./dev.db` | Database. For Postgres use `postgresql+asyncpg://user:pass@host:5432/db` |
| `JWT_SECRET` | `dev-secret-change-me` | Signs login tokens. Use 32 or more random characters outside dev |
| `LLM_MODE` | `fake` | `fake` = offline placeholder copy; `real` = call the providers in `LLM_TIERS` |
| `LLM_TIERS` | OpenRouter → Gemini → Groq | Comma-separated `provider:model` list, tried in order with automatic fallback |
| `OPENROUTER_API_KEY` / `GEMINI_API_KEY` / `GROQ_API_KEY` | empty | Provider keys. They stay on the server and are never sent to the browser |
| `CORS_ORIGINS` | `*` | Allowed web origins, comma-separated |
| `OPEN_ROLE_SIGNUP` | `false` | `true` lets people choose their role at sign-up (demos only). Otherwise everyone starts as a creator |
| `APP_ENV` | `development` | `production` refuses to start with a default secret, `CORS_ORIGINS=*` or open role signup |

### Using real AI models

1. Get a free key at https://openrouter.ai/keys.
2. In `backend/.env`, set `LLM_MODE=real` and `OPENROUTER_API_KEY=sk-or-...`.
3. Restart the API. Free models can take 30–60 seconds per call, so the Studio shows live progress while it works.

---

## 5. How to use it

### Roles

- **Creator:** writes campaigns, generates and edits drafts, submits them for review, schedules approved posts.
- **Reviewer:** approves, rejects or requests changes on other people's posts.
- **Admin:** has reviewer powers, manages the team and roles, sees LLM health and usage.

New sign-ups are creators. An admin can promote them on the **Team** page. Nobody can approve their own content.

### The workflow

1. **Create a campaign** (Home → *Multi-channel campaign* or *Quick post*). Add a title and brief, pick channels and optionally a brand kit.
2. **Chat with the copilot** (Studio, left panel) to sharpen the angle. Click the 📌 pin to paste source facts; they are kept as grounding for generation.
3. **Generate.** The shared *core message* (headline, key points, audience, call to action) is created first, then every channel in parallel.
4. **Pick and polish each channel:**
   - Choose one of the **3 options**.
   - Pick a **gradient** and edit the **image text**. Download it with **PNG**.
   - Fix **brand-check flags** (too long, too many hashtags, banned word) with one click, or use the quick tweaks (*Shorter*, *Punchier*, *More formal*…) or *Edit* by hand.
5. **Submit for review.** Reviewers get a notification 🔔.
6. **Review** (Review board): read the post and its version diff, comment, then **Approve**, **Reject** or **Request changes**. After a change request, the creator uses **Rewrite** in the Studio, which sends the post back to review.
7. **Schedule** (Calendar): drag an approved post onto a day, or click it to choose a time. Click a scheduled post to move or unschedule it. The mock publisher publishes posts when they're due; it checks every 30 seconds.
8. **Track** on **Insights**: pipeline, approval rate, time to approval, engagement and LLM usage.

Other places to look:
- **Admin:** brand kits, LLM provider health and recent calls.
- **Team:** members, roles, posts waiting for review and activity.
- **Sun/moon button:** switches between light and dark mode.

> Engagement numbers and publishing are mocked. Real LinkedIn and Meta posting needs business OAuth apps, which are outside the scope of this project.

---

## 6. Tests and checks

```bash
cd backend && .venv/bin/pytest -q          # API, permissions, workflow, scheduling, generation
cd frontend && npm run build               # type-check + production build
```

CI (`.github/workflows/ci.yml`) runs both on pushes to `test-demo`.

---

## 7. Project layout

```
backend/
  app/api/v1/        REST endpoints (auth, campaigns, content, review, schedule, team, insights, admin)
  app/core/          config, auth, access rules, rate limiting
  app/services/      generation pipeline, brand checks, LLM router + providers, jobs, image renderer, publishers
  app/models/        SQLAlchemy models
  alembic/           migrations
  seed.py            demo data
  tests/             pytest suite
frontend/src/
  routes/            pages (Dashboard, Studio, Review, Calendar, Insights, Team, Admin, auth)
  features/          page-specific components
  components/        shared UI (buttons, cards, dialogs, theme toggle, notifications)
  lib/               API client, auth context, theme, animation helpers
docs/                requirements, architecture, API reference, Postman collection
```

---

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'app'` when running pytest | Run it from `backend/` |
| Login fails for the demo users | Run `.venv/bin/python seed.py` again, which resets their passwords |
| Port already in use | Stop the other process, or use `--port 8001` / `npm run dev -- --port 5174` together with `VITE_API_BASE` |
| Blank page after pulling | Restart `npm run dev`; Tailwind config changes need a restart |
| Generation stuck or "failed" with real models | Check `OPENROUTER_API_KEY`. Free models rate-limit, and the router falls back to the next tier and logs it under **Admin → Recent LLM calls** |
| `Rate limit exceeded` on login | 50 attempts per minute per IP; wait a minute |

API reference: [`docs/api.md`](docs/api.md) · Architecture: [`docs/architecture.md`](docs/architecture.md)
