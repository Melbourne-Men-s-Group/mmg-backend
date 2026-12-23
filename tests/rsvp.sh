#!/usr/bin/env bash
# Start a throwaway Mobilizon, test RSVP against it, remove it.
# Any arguments are then run as a command against the same server, with
# MMG_TEST_API, MMG_TEST_EMAIL, MMG_TEST_PASSWORD and MMG_TEST_EVENT set.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
export MZ_PORT=${MMG_TEST_MZ_PORT:-18400}
MZ_SECRET=$(openssl rand -hex 40)
export MZ_SECRET
compose() { docker compose -p mmg-mz-test -f "$repo/tests/compose.mobilizon.yml" "$@"; }
envfile=$(mktemp)
cleanup() {
  compose down --volumes >/dev/null 2>&1 || true
  rm -f "$envfile"
}
trap cleanup EXIT

compose up -d --wait >/dev/null 2>&1 || { compose logs --tail 30; exit 1; }
password=$(openssl rand -hex 16)
for user in organiser member second; do
  docker exec mmg-mz-test mobilizon_ctl users.new "$user@example.org" -p "$password" \
    --profile-username "$user" --profile-display-name "$user" >/dev/null
done

export MMG_TEST_API="http://127.0.0.1:$MZ_PORT/api"
python3 "$repo/tests/rsvp.py" "$MMG_TEST_API" "$envfile" <<<"$password"
if (($#)); then
  MMG_TEST_EMAIL=member@example.org MMG_TEST_PASSWORD=$password MMG_TEST_EVENT=$(<"$envfile") "$@"
fi
