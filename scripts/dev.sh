#!/usr/bin/env bash
# Run Vibe Studio locally: the API on http://localhost:8000 and the app on http://localhost:5173.
#
#   scripts/dev.sh            set up what's missing, then start both
#   scripts/dev.sh --reset    the same, but empty the database and seed the demo data again
#
# The first run creates backend/.venv, installs the Python and npm packages, creates the tables
# and seeds the demo accounts (password 123456). Later runs only apply new migrations.
# Ctrl+C stops both servers.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESET=0
for arg in "$@"; do
  case "$arg" in
    --reset) RESET=1 ;;
    -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $arg (try --help)" >&2; exit 2 ;;
  esac
done

say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31mError:\033[0m %s\n' "$*" >&2; exit 1; }

# ---------- tools ----------
PYTHON=""
for candidate in python3.13 python3.12 python3.11 python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PYTHON="$candidate"; break
  fi
done
[ -n "$PYTHON" ] || fail "Python 3.11 or newer is needed (see README: Set up your machine)."
command -v node >/dev/null 2>&1 || fail "Node.js 20.19 or newer is needed (see README: Set up your machine)."
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>22||(a===22&&b>=12)||(a===20&&b>=19)?0:1)' ||
  fail "Node.js $(node --version) is too old; Vite needs 20.19+ or 22.12+."

# ---------- backend ----------
cd "$ROOT/backend"
if [ ! -d .venv ]; then
  say "Creating backend/.venv"
  "$PYTHON" -m venv .venv || fail "Couldn't create the venv. On Ubuntu or Debian: sudo apt install python3-venv"
fi
if [ -x .venv/bin/python ]; then VPY=.venv/bin/python; else VPY=.venv/Scripts/python.exe; fi

STAMP=.venv/.requirements-installed
if [ ! -f "$STAMP" ] || [ requirements.txt -nt "$STAMP" ]; then
  say "Installing Python packages"
  "$VPY" -m pip install --quiet --upgrade pip
  "$VPY" -m pip install --quiet -r requirements.txt
  touch "$STAMP"
fi

say "Applying database migrations"
"$VPY" -m alembic upgrade head

if [ "$RESET" = 1 ]; then
  say "Emptying the database and seeding the demo data"
  "$VPY" -m app.seed --reset
elif "$VPY" -m app.seed >/dev/null 2>&1; then
  say "Seeded the demo data (every password is 123456)"
else
  say "The database already has data (run with --reset to start again)"
fi

# ---------- frontend ----------
cd "$ROOT/frontend"
if [ ! -d node_modules ] || [ package-lock.json -nt node_modules/.package-lock.json ]; then
  say "Installing npm packages"
  npm ci --no-audit --no-fund
fi

# ---------- run both ----------
PIDS=()
stop() {
  trap - INT TERM EXIT
  echo
  say "Stopping"
  for pid in "${PIDS[@]}"; do
    pkill -TERM -P "$pid" 2>/dev/null || true   # uvicorn's reloader and vite run as children
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap stop INT TERM EXIT

say "Starting the API on http://localhost:8000 (docs at /docs)"
(cd "$ROOT/backend" && exec "$VPY" -m uvicorn app.main:app --reload --port 8000 --no-server-header) &
PIDS+=($!)

say "Starting the app on http://localhost:5173"
(cd "$ROOT/frontend" && exec npm run dev) &
PIDS+=($!)

say "Sign in as manager@demo.dev, approver@demo.dev or creator@demo.dev (password 123456). Ctrl+C stops both."
wait -n "${PIDS[@]}" 2>/dev/null || wait
