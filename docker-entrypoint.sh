#!/bin/sh
# Sensible defaults so the image runs with no configuration; any GROUPPROOF_* variable overrides them.
set -e

DATA_DIR="${GROUPPROOF_DATA_DIR:-/app/data}"
mkdir -p "$DATA_DIR"

export GROUPPROOF_DATABASE_URL="${GROUPPROOF_DATABASE_URL:-sqlite:///$DATA_DIR/groupproof.db}"

# The key signs sessions and derives the encryption key for stored tokens, so it must survive restarts.
if [ -z "$GROUPPROOF_SECRET_KEY" ]; then
  KEY_FILE="$DATA_DIR/secret_key"
  if [ ! -s "$KEY_FILE" ]; then
    python -c "import secrets; print(secrets.token_urlsafe(48))" > "$KEY_FILE"
    chmod 600 "$KEY_FILE"
  fi
  GROUPPROOF_SECRET_KEY="$(cat "$KEY_FILE")"
  export GROUPPROOF_SECRET_KEY
fi

# Render serves every app over HTTPS.
if [ -n "$RENDER" ] && [ -z "$GROUPPROOF_COOKIE_SECURE" ]; then
  export GROUPPROOF_COOKIE_SECURE=true
fi

alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
