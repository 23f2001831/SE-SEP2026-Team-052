# AI Multi-Channel Content Studio

## Run locally (no Docker, no API keys)

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py          # demo users: creator@ / reviewer@ / admin@demo.dev, password demo1234
.venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

`LLM_MODE=fake` (default) returns readable placeholder copy, so the full flow works offline:
create campaign → chat → Generate → Submit for review → (reviewer) approve / request changes → (creator) Rewrite → schedule on calendar → mock publisher publishes when due.

Tests: `cd backend && .venv/bin/pytest -q`
