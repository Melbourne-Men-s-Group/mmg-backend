#!/usr/bin/env bash
# Start a throwaway copy of the chat server, run the smoke test against it, remove it.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
port=${MMG_TEST_PORT:-18118}
export MMG_PREFIX=mmg-test
compose() {
  docker compose -p mmg-test --env-file "$tmp/stack.env" \
    -f "$repo/docker-compose.yml" -f "$repo/tests/compose.test.yml" "$@"
}
cleanup() {
  [[ -f $tmp/stack.env ]] && compose down --volumes >/dev/null 2>&1
  rm -rf "$tmp"
}
trap cleanup EXIT

"$repo/setup.sh" "$tmp" "http://127.0.0.1:$port" >/dev/null
compose up -d --wait >/dev/null 2>&1 || { compose logs --tail 30 synapse; exit 1; }
password=$(openssl rand -hex 16)
for user in alice bob; do
  docker exec mmg-test-synapse register_new_matrix_user -c /data/homeserver.yaml \
    -u "$user" -p "$password" --no-admin http://127.0.0.1:8008 >/dev/null
done
python3 "$repo/tests/smoke.py" "http://127.0.0.1:$port" <<<"$password"
python3 "$repo/tests/spaces_test.py" "$tmp/synapse/homeserver.yaml" "http://127.0.0.1:$port" <<<"$password"
