#!/usr/bin/env sh
# Deploy staging tren EC2: giu .env, fetch dung commit, compose up, doi /health/ready.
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

sudo docker compose -f practice/week07/docker-compose.yml up -d --build

i=1
while [ "$i" -le 18 ]; do
  if curl -fsS http://127.0.0.1:8027/health/ready; then
    echo
    echo "DEPLOY PASS"
    exit 0
  fi
  i=$((i + 1))
  sleep 10
done

sudo docker compose -f practice/week07/docker-compose.yml logs --tail=80
echo "DEPLOY FAIL: /health/ready not ready" >&2
exit 1
