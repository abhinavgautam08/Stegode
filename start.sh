#!/bin/sh

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"
export PYTHONPATH="$APP_DIR"
export MALLOC_ARENA_MAX=2
export PYTHONDONTWRITEBYTECODE=1

if [ -x /app/.venv/bin/python ]; then
    PY=/app/.venv/bin/python
    GUNICORN=/app/.venv/bin/gunicorn
else
    PY=python
    GUNICORN=gunicorn
fi

if [ -n "${DATA_DIR:-}" ]; then
    mkdir -p "$DATA_DIR" 2>/dev/null || true
    if [ ! -f "$DATA_DIR/db.sqlite3" ] && [ -f "$APP_DIR/db.sqlite3" ]; then
        cp "$APP_DIR/db.sqlite3" "$DATA_DIR/db.sqlite3" 2>/dev/null || true
    fi
fi

"$PY" manage.py migrate --noinput || echo "[start.sh] migrate skipped"

exec "$GUNICORN" blog_project.wsgi:application \
    --chdir "$APP_DIR" \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers 1 \
    --threads 2 \
    --timeout 60 \
    --max-requests 500 \
    --max-requests-jitter 50 \
    --access-logfile - \
    --error-logfile -
