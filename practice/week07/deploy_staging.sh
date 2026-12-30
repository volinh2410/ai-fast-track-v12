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

# CI gui token GHCR tam thoi qua stdin; dang xuat ngay khi script ket thuc.
if [ "${GHCR_USER:-}" != "" ]; then
  trap 'sudo docker logout ghcr.io >/dev/null 2>&1 || true' EXIT
  sudo docker login ghcr.io -u "$GHCR_USER" --password-stdin
fi

if [ "${DEPLOY_REF:-}" != "" ]; then
  git remote set-branches origin '*'
  git fetch origin --prune
  git fetch origin "$DEPLOY_REF"
  git checkout --force "$DEPLOY_REF"
fi

W7_PUBLIC_HOST="${W7_PUBLIC_HOST:-52.74.52.32}"
compose() {
  sudo env W7_PUBLIC_HOST="$W7_PUBLIC_HOST" W7_IMAGE="${W7_IMAGE:-}" docker compose \
    -f practice/week07/docker-compose.yml \
    -f practice/week07/docker-compose.https.yml "$@"
}

if [ "${W7_IMAGE:-}" != "" ]; then
  # Chay dung image CI da build. Pull truoc khi thay container; loi thi ban cu van chay.
  sudo docker image inspect "$W7_IMAGE" >/dev/null 2>&1 || sudo docker pull -q "$W7_IMAGE"
  compose up -d --no-build
else
  compose up -d --build
fi
# Nap lai Caddyfile neu commit moi co sua. Chung chi nam trong volume nen khong xin lai.
compose restart caddy

i=1
while [ "$i" -le 18 ]; do
  if curl -fsS --connect-to "$W7_PUBLIC_HOST:8027:127.0.0.1:8027" "https://$W7_PUBLIC_HOST:8027/health/ready"; then
    echo
    echo "DEPLOY PASS"
    if [ "${W7_IMAGE:-}" != "" ]; then
      # Giu 3 image gan nhat de rollback, xoa ban cu hon cho do day o. Image dang chay khong bi xoa.
      sudo docker images "${W7_IMAGE%:*}" --format '{{.Repository}}:{{.Tag}}' | tail -n +4 | xargs -r sudo docker rmi || true
    fi
    exit 0
  fi
  i=$((i + 1))
  sleep 10
done

compose logs --tail=80
echo "DEPLOY FAIL: https /health/ready not ready" >&2
exit 1
