#!/usr/bin/env bash
# BMG deploy (Ubuntu/Debian + systemd). Run on the server from inside the repo:
#   bash scripts/deploy.sh
# First run creates systemd services; later runs = git pull + rebuild + restart.
# Frontend (Next.js) listens on FRONTEND_PORT (default 3002, public);
# Django (gunicorn) listens on 127.0.0.1:BACKEND_PORT and is reached only through Next.js.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BRANCH="${BRANCH:-$(git -C "$APP_DIR" rev-parse --abbrev-ref HEAD)}"
FRONTEND_PORT="${FRONTEND_PORT:-3002}"
FRONTEND_HOST="${FRONTEND_HOST:-0.0.0.0}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
GUNICORN_WORKERS="${GUNICORN_WORKERS:-3}"
SERVICE_USER="${SERVICE_USER:-$(id -un)}"
PYTHON="${PYTHON:-python3}"
SKIP_PULL="${SKIP_PULL:-0}"

BACKEND="$APP_DIR/backend"
FRONTEND="$APP_DIR/frontend"
VENV="$BACKEND/.venv"

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# ---------- 0. prerequisites
for cmd in git "$PYTHON" node npm curl sudo systemctl; do
  command -v "$cmd" >/dev/null 2>&1 || fail "'$cmd' topilmadi. O'rnating va qayta ishga tushiring."
done
NODE_MAJOR="$(node -v | sed 's/^v//; s/\..*//')"
[ "$NODE_MAJOR" -ge 18 ] || fail "Node.js >= 18 kerak (hozir $(node -v))."

# ---------- 1. env files (secrets stay on the server, never in git)
if [ ! -f "$BACKEND/.env" ]; then
  cp "$BACKEND/.env.example" "$BACKEND/.env"
  fail "backend/.env yaratildi namunadan. Uni to'ldiring (DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, SITE_URL ...) va qayta ishga tushiring."
fi
if [ ! -f "$FRONTEND/.env.production" ]; then
  cat > "$FRONTEND/.env.production" <<EOF
BACKEND_URL=http://127.0.0.1:$BACKEND_PORT
NEXT_PUBLIC_SITE_URL=$(grep -E '^SITE_URL=' "$BACKEND/.env" | cut -d= -f2- | sed 's/[[:space:]]*#.*//')
EOF
  log "frontend/.env.production yaratildi (BACKEND_URL, NEXT_PUBLIC_SITE_URL)"
fi
grep -qE '^DJANGO_SECRET_KEY=(change-me-long-random)?$' "$BACKEND/.env" \
  && fail "backend/.env ichida DJANGO_SECRET_KEY o'rnatilmagan."

# ---------- 2. code
if [ "$SKIP_PULL" != "1" ]; then
  log "git pull ($BRANCH)"
  git -C "$APP_DIR" fetch origin "$BRANCH"
  git -C "$APP_DIR" pull --ff-only origin "$BRANCH"
fi

# ---------- 3. backend
log "Backend: virtualenv + dependencies"
[ -d "$VENV" ] || "$PYTHON" -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet -r "$BACKEND/requirements.txt"

MEDIA_DIR="$(grep -E '^PRIVATE_MEDIA_ROOT=' "$BACKEND/.env" | cut -d= -f2- | sed 's/[[:space:]]*#.*//' || true)"
if [ -n "$MEDIA_DIR" ] && [ ! -d "$MEDIA_DIR" ]; then
  sudo mkdir -p "$MEDIA_DIR" && sudo chown "$SERVICE_USER" "$MEDIA_DIR" && chmod 750 "$MEDIA_DIR"
fi
mkdir -p "$BACKEND/logs"

log "Backend: migrate + checks"
( cd "$BACKEND" && "$VENV/bin/python" manage.py migrate --noinput && "$VENV/bin/python" manage.py check --deploy )

# ---------- 4. frontend
log "Frontend: npm ci + build"
( cd "$FRONTEND" && npm ci --no-audit --no-fund && npm run build )

# ---------- 5. systemd services
log "systemd: bmg-backend, bmg-frontend"
sudo tee /etc/systemd/system/bmg-backend.service >/dev/null <<EOF
[Unit]
Description=BMG Django backend (gunicorn)
After=network.target

[Service]
User=$SERVICE_USER
WorkingDirectory=$BACKEND
ExecStart=$VENV/bin/gunicorn config.wsgi:application --bind 127.0.0.1:$BACKEND_PORT --workers $GUNICORN_WORKERS --timeout 120 --access-logfile -
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/bmg-frontend.service >/dev/null <<EOF
[Unit]
Description=BMG Next.js frontend (port $FRONTEND_PORT)
After=network.target bmg-backend.service
Wants=bmg-backend.service

[Service]
User=$SERVICE_USER
WorkingDirectory=$FRONTEND
Environment=NODE_ENV=production
Environment=PORT=$FRONTEND_PORT
ExecStart=$(command -v node) $FRONTEND/node_modules/next/dist/bin/next start -p $FRONTEND_PORT -H $FRONTEND_HOST
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --quiet bmg-backend bmg-frontend
sudo systemctl restart bmg-backend bmg-frontend

# ---------- 6. health check
log "Health check"
ok=0
for _ in $(seq 1 30); do
  if curl -fsS -o /dev/null "http://127.0.0.1:$FRONTEND_PORT/ru"; then ok=1; break; fi
  sleep 2
done
if [ "$ok" != 1 ]; then
  sudo journalctl -u bmg-backend -u bmg-frontend -n 40 --no-pager || true
  fail "Frontend :$FRONTEND_PORT javob bermadi (loglar yuqorida)."
fi

log "Tayyor: frontend http://<server-ip>:$FRONTEND_PORT  (backend 127.0.0.1:$BACKEND_PORT)"
echo "Loglar:   sudo journalctl -u bmg-frontend -u bmg-backend -f"
echo "Holat:    systemctl status bmg-frontend bmg-backend"
