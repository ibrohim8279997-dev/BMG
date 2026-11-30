#!/usr/bin/env bash
# BMG — bitta buyruq bilan serverni yangilash (CloudPanel, sayt foydalanuvchisi nomidan):
#
#   cd ~/htdocs/bmg.nexiolab.uz && bash deploy.sh
#
# git pull qiladi, oxirgi muvaffaqiyatli deploy'dan beri o'zgargan fayllarni ko'rsatadi va
# faqat kerakli qadamlarni bajaradi:
#   backend/requirements.txt        -> pip install (backend/.venv)
#   har safar                       -> migrate (yangi migratsiya bo'lmasa hech narsa qilmaydi)
#   backend/**                      -> check --deploy + PM2 restart bmg-backend (gunicorn, 127.0.0.1:8000)
#   frontend/package*.json          -> npm ci
#   frontend/ (src, public, next.config, tsconfig, package*.json) -> next build + PM2 restart bmg-frontend
# Frontend (Next.js) FRONTEND_PORT'da (standart 3002) ishlaydi; Django faqat 127.0.0.1'da,
# brauzer unga Next.js proxy (/api, /admin-api) orqali boradi.
# Oxirgi muvaffaqiyatli deploy commit'i .last-deploy faylida saqlanadi, shuning uchun yarim
# yo'lda to'xtagan deploy keyingi safar to'liq qaytadan bajariladi.
#
# GitHub token faqat birinchi pull'da so'raladi va ~/.git-credentials'da saqlanadi.
#
# Env: FORCE=1 (hamma qadamlar), SKIP_PULL=1, SKIP_FRONTEND=1, BRANCH (joriy branch),
#      PYTHON (python3), FRONTEND_PORT (3002), FRONTEND_HOST (0.0.0.0), BACKEND_PORT (8000),
#      GUNICORN_WORKERS (3), PM2_FRONTEND (bmg-frontend), PM2_BACKEND (bmg-backend).
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BRANCH="${BRANCH:-$(git -C "$APP_DIR" rev-parse --abbrev-ref HEAD)}"
PYTHON="${PYTHON:-python3}"
FRONTEND_PORT="${FRONTEND_PORT:-3002}"
FRONTEND_HOST="${FRONTEND_HOST:-0.0.0.0}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
GUNICORN_WORKERS="${GUNICORN_WORKERS:-3}"
PM2_FRONTEND="${PM2_FRONTEND:-bmg-frontend}"
PM2_BACKEND="${PM2_BACKEND:-bmg-backend}"
STATE_FILE="$APP_DIR/.last-deploy"

BACKEND="$APP_DIR/backend"
FRONTEND="$APP_DIR/frontend"
VENV="$BACKEND/.venv"

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
skip() { printf '\033[0;90m    o'\''tkazildi: %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m    DIQQAT: %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -ne 0 ]] || die "Root emas, sayt foydalanuvchisi nomidan ishga tushiring (su - <site-user>)."
cd "$APP_DIR"

for cmd in git "$PYTHON" node npm pm2 curl; do
    command -v "$cmd" >/dev/null 2>&1 || die "'$cmd' topilmadi. O'rnating (pm2: npm i -g pm2) va qayta ishga tushiring."
done
NODE_MAJOR="$(node -v | sed 's/^v//; s/\..*//')"
[[ "$NODE_MAJOR" -ge 18 ]] || die "Node.js >= 18 kerak (hozir $(node -v))."

# ── 1. Kod ──────────────────────────────────────────────────────────────────────────────
if [[ "${SKIP_PULL:-0}" != "1" && "${DEPLOY_REEXEC:-0}" != "1" ]]; then
    log "Kod yangilanmoqda ($BRANCH)"
    if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
        git status --short --untracked-files=no >&2
        die "Serverda commit qilinmagan o'zgarishlar bor — avval tekshiring (git diff)."
    fi
    # HTTPS remote: GitHub login/tokenni birinchi marta so'raydi va ~/.git-credentials'ga
    # saqlaydi (fayl faqat shu foydalanuvchiga ochiq, 600). Keyingi safar so'ramaydi.
    if [[ "$(git remote get-url origin)" == https://* && -z "$(git config --get credential.helper || true)" ]]; then
        git config credential.helper "store --file=$HOME/.git-credentials"
        echo "GitHub bir marta so'raydi: Username — GitHub login, Password — token. Keyin eslab qoladi."
    fi
    git fetch --prune origin "$BRANCH"
    git checkout -q "$BRANCH"
    git merge --ff-only "origin/$BRANCH"

    # deploy.sh o'zi yangilangan bo'lsa, yangi versiyasini ishga tushiramiz.
    exec env DEPLOY_REEXEC=1 BRANCH="$BRANCH" bash "$APP_DIR/deploy.sh"
fi

NEW_REV="$(git rev-parse HEAD)"
OLD_REV=""
if [[ -f "$STATE_FILE" ]]; then
    OLD_REV="$(tr -d '[:space:]' < "$STATE_FILE")"
    git cat-file -e "${OLD_REV}^{commit}" 2>/dev/null || OLD_REV=""
fi

# ── 2. Nima o'zgardi ────────────────────────────────────────────────────────────────────
FULL=0
[[ "${FORCE:-0}" == "1" || -z "$OLD_REV" ]] && FULL=1

if [[ "$FULL" == "1" ]]; then
    log "To'liq deploy ($([[ -z "$OLD_REV" ]] && echo 'oldingi deploy topilmadi' || echo 'FORCE=1'))"
    CHANGED="$(git ls-files)"
elif [[ "$OLD_REV" == "$NEW_REV" ]]; then
    log "Yangi o'zgarish yo'q ($(git log -1 --format='%h %s')). Hammasini qayta bajarish: FORCE=1 bash deploy.sh"
    exit 0
else
    log "Yangi commitlar"
    git --no-pager log --oneline --no-decorate "$OLD_REV..$NEW_REV"
    log "O'zgargan fayllar"
    git --no-pager diff --stat=120 "$OLD_REV" "$NEW_REV" | tail -n 40
    CHANGED="$(git diff --name-only "$OLD_REV" "$NEW_REV")"
fi

changed() { grep -Eq "$1" <<< "$CHANGED"; }

NEED_PIP=0; NEED_BACKEND=0; NEED_NPM=0; NEED_FRONTEND=0
{ changed '^backend/requirements\.txt$' || [[ ! -x "$VENV/bin/gunicorn" ]]; } && NEED_PIP=1
changed '^backend/' && NEED_BACKEND=1
{ changed '^frontend/package(-lock)?\.json$' || [[ ! -d frontend/node_modules ]]; } && NEED_NPM=1
{ changed '^frontend/(src/|public/|package(-lock)?\.json$|next\.config\.|tsconfig)' || [[ ! -d frontend/.next ]]; } && NEED_FRONTEND=1
[[ "${SKIP_FRONTEND:-0}" == "1" ]] && NEED_NPM=0 && NEED_FRONTEND=0

# ── 3. Env fayllar (sirlar faqat serverda, git'da emas) ─────────────────────────────────
if [[ ! -f "$BACKEND/.env" ]]; then
    cp "$BACKEND/.env.example" "$BACKEND/.env"
    die "backend/.env namunadan yaratildi. Uni to'ldiring (DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, SITE_URL ...) va qayta ishga tushiring."
fi
grep -qE '^DJANGO_SECRET_KEY=(change-me-long-random)?[[:space:]]*$' "$BACKEND/.env" \
    && die "backend/.env ichida DJANGO_SECRET_KEY o'rnatilmagan."
env_value() { grep -E "^$1=" "$BACKEND/.env" | tail -n 1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//; s/[[:space:]]*$//' || true; }
if [[ ! -f "$FRONTEND/.env.production" ]]; then
    cat > "$FRONTEND/.env.production" <<EOF
BACKEND_URL=http://127.0.0.1:$BACKEND_PORT
NEXT_PUBLIC_SITE_URL=$(env_value SITE_URL)
EOF
    log "frontend/.env.production yaratildi (BACKEND_URL, NEXT_PUBLIC_SITE_URL)"
    NEED_FRONTEND=1
fi

# ── 4. Backend ──────────────────────────────────────────────────────────────────────────
cd "$BACKEND"

log "Backend: pip"
if [[ "$NEED_PIP" == "1" ]]; then
    [[ -d "$VENV" ]] || "$PYTHON" -m venv "$VENV"
    "$VENV/bin/pip" install --quiet --upgrade pip
    "$VENV/bin/pip" install --quiet -r requirements.txt
else
    skip "requirements.txt o'zgarmagan"
fi

mkdir -p logs
MEDIA_DIR="$(env_value PRIVATE_MEDIA_ROOT)"
if [[ -n "$MEDIA_DIR" && ! -d "$MEDIA_DIR" ]]; then
    mkdir -p "$MEDIA_DIR" 2>/dev/null \
        || die "$MEDIA_DIR yaratib bo'lmadi (ruxsat yo'q). backend/.env da PRIVATE_MEDIA_ROOT ni uy papkangizga o'zgartiring, masalan: PRIVATE_MEDIA_ROOT=$HOME/bmg_private_media"
    chmod 750 "$MEDIA_DIR"
fi

# Yangi migratsiya bo'lmasa ham bajariladi (qolib ketgani bo'lsa qo'llanadi, bo'lmasa — hech narsa qilmaydi).
log "Backend: migratsiyalar"
"$VENV/bin/python" manage.py migrate --noinput

log "Backend: restart"
if [[ "$NEED_BACKEND" == "1" || "$NEED_PIP" == "1" ]] || ! pm2 describe "$PM2_BACKEND" >/dev/null 2>&1; then
    "$VENV/bin/python" manage.py check --deploy
    pm2 delete "$PM2_BACKEND" >/dev/null 2>&1 || true
    pm2 start "$VENV/bin/gunicorn" --name "$PM2_BACKEND" --cwd "$BACKEND" --interpreter none -- \
        config.wsgi:application --bind "127.0.0.1:$BACKEND_PORT" \
        --workers "$GUNICORN_WORKERS" --timeout 120 --access-logfile -
else
    skip "backend/ o'zgarmagan"
fi

# ── 5. Frontend ─────────────────────────────────────────────────────────────────────────
cd "$FRONTEND"
log "Frontend (port $FRONTEND_PORT)"
start_frontend() {
    pm2 delete "$PM2_FRONTEND" >/dev/null 2>&1 || true
    NODE_ENV=production PORT="$FRONTEND_PORT" \
        pm2 start "$FRONTEND/node_modules/next/dist/bin/next" --name "$PM2_FRONTEND" --cwd "$FRONTEND" -- \
        start -p "$FRONTEND_PORT" -H "$FRONTEND_HOST"
}
if [[ "$NEED_FRONTEND" == "1" ]]; then
    if [[ "$NEED_NPM" == "1" ]]; then
        npm ci --no-audit --no-fund --loglevel=error
    else
        skip "npm ci (package-lock.json o'zgarmagan)"
    fi
    # Eski build .next.bak'da saqlanadi; build xato bo'lsa avtomatik qaytariladi.
    rm -rf .next.bak
    [[ -d .next ]] && cp -a .next .next.bak
    if ! NODE_ENV=production npm run build; then
        if [[ -d .next.bak ]]; then rm -rf .next && mv .next.bak .next; fi
        die "Frontend build xato bilan tugadi — eski build qaytarildi, sayt eski versiyada ishlashda davom etadi."
    fi
    start_frontend
elif ! pm2 describe "$PM2_FRONTEND" >/dev/null 2>&1; then
    start_frontend
else
    skip "frontend fayllari o'zgarmagan"
fi
pm2 save >/dev/null

# ── 6. Tekshiruv ────────────────────────────────────────────────────────────────────────
log "Health check: http://127.0.0.1:$FRONTEND_PORT/ru"
ok=0
for _ in $(seq 1 30); do
    if curl -fsS -o /dev/null "http://127.0.0.1:$FRONTEND_PORT/ru"; then ok=1; break; fi
    sleep 2
done
if [[ "$ok" != "1" ]]; then
    pm2 logs --lines 40 --nostream || true
    die "Frontend :$FRONTEND_PORT javob bermadi (loglar yuqorida). Port band bo'lishi mumkin: FRONTEND_PORT=... bilan boshqa port bering."
fi

cd "$APP_DIR"
echo "$NEW_REV" > "$STATE_FILE"
log "Tayyor: $(git log -1 --format='%h %s') — frontend :$FRONTEND_PORT, backend 127.0.0.1:$BACKEND_PORT"
echo "Loglar: pm2 logs"
[[ -d frontend/.next.bak ]] && echo "Frontend'ni orqaga qaytarish: cd frontend && rm -rf .next && mv .next.bak .next && pm2 restart $PM2_FRONTEND"
echo "Server qayta yuklanganda PM2 o'zi ko'tarishi uchun (bir marta): pm2 startup"
exit 0
