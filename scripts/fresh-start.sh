#!/usr/bin/env bash
# Fresh-start check (AP-8.3): clone into an empty folder, start with the three README
# commands, wait for the app and run the smoke test against the recorded demo repositories.
# Usage: scripts/fresh-start.sh [repository URL or path] [branch]
set -euo pipefail

source="${1:-https://github.com/Angelorogerson/gitv-platform.git}"
branch="${2:-main}"
work="$(mktemp -d)"
port="${GITV_APP_PORT:-8000}"
# Own project name: "down -v" below must never touch the volumes of a local checkout
# (that project is called gitv-platform as well).
export COMPOSE_PROJECT_NAME="gitv-fresh-$$"
export GITV_POSTGRES_PORT="${GITV_POSTGRES_PORT:-15432}"
cleanup() {
  (cd "$work/gitv-platform" 2>/dev/null && docker compose --profile demo down -v >/dev/null 2>&1) || true
  rm -rf "$work"
}
trap cleanup EXIT

echo "1/3 git clone into $work"
git clone --quiet --branch "$branch" "$source" "$work/gitv-platform"
cd "$work/gitv-platform"
echo "2/3 docker compose --profile demo up --build (detached)"
GITV_APP_PORT="$port" docker compose --profile demo up --build --detach --wait
echo "3/3 smoke test"
docker compose --profile demo exec -T demo python -m gitv.tools.smoke http://127.0.0.1:8000 \
  --repo https://github.com/demo/npm --repo https://github.com/demo/python --timeout 120
echo "fresh start OK"
