#!/usr/bin/env sh
# Deploy staging tren EC2: giu .env, fetch dung commit, compose up, doi /health/ready qua HTTPS.
set -eu

APP_ROOT=/home/ubuntu/ai-fast-track-v12
if [ -f "$APP_ROOT/.env" ]; then
  ROOT="$APP_ROOT"
else
  ROOT="$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
fi
cd "$ROOT"

if [ ! -f .env ]; then
  echo "Missing $ROOT/.env" >&2
  exit 1
fi

if [ "${DEPLOY_REF:-}" != "" ]; then
  git remote set-branches origin '*'
  git fetch origin --prune
  git fetch origin "$DEPLOY_REF"
  git checkout --force "$DEPLOY_REF"
fi

W7_PUBLIC_HOST="${W7_PUBLIC_HOST:-52.74.52.32}"
compose() {
  sudo env W7_PUBLIC_HOST="$W7_PUBLIC_HOST" docker compose \
    -f practice/week07/docker-compose.yml \
    -f practice/week07/docker-compose.https.yml "$@"
}

compose up -d --build
# Nap lai Caddyfile neu commit moi co sua. Chung chi nam trong volume nen khong xin lai.
compose restart caddy

i=1
while [ "$i" -le 18 ]; do
  if curl -fsS --connect-to "$W7_PUBLIC_HOST:8027:127.0.0.1:8027" "https://$W7_PUBLIC_HOST:8027/health/ready"; then
    echo
    echo "DEPLOY PASS"
    exit 0
  fi
  i=$((i + 1))
  sleep 10
done

compose logs --tail=80
echo "DEPLOY FAIL: https /health/ready not ready" >&2
exit 1
