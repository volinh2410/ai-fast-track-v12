#!/usr/bin/env sh
# CI local: lint -> unit/integration -> eval/safety -> build image
# Deploy staging nam o GitHub Actions job deploy / practice/week07/deploy_staging.sh
set -eu
ROOT="$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

echo "== lint =="
python -m compileall -q practice/week07 app/mock_jira.py

echo "== unit/integration + safety =="
python scripts/smoke_test.py
pytest -q tests/test_mock_jira.py
pytest -q practice/week07/tests

echo "== eval/safety =="
python practice/week07/evaluate_security.py

echo "== build image =="
if ! command -v docker >/dev/null 2>&1; then
  echo "docker not on PATH; image build is required"
  exit 1
fi
docker build -f practice/week07/Dockerfile -t delivery-assistant-w7:local .

echo "PIPELINE PASS"
