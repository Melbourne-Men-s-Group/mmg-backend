#!/usr/bin/env bash
# Start a throwaway Mobilizon, test RSVP against it, remove it.
# Any arguments are then run as a command against the same server, with
# MMG_TEST_API, MMG_TEST_EMAIL, MMG_TEST_PASSWORD and MMG_TEST_EVENT set.
# With MMG_TEST_GROUPS_ONLY=1 the server only allows group events (as media-server configures the real
# one), there is also a site admin `boss`, and only the command is run.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
export MZ_PORT=${MMG_TEST_MZ_PORT:-18400}
MZ_SECRET=$(openssl rand -hex 40)
export MZ_SECRET
files=(-f "$repo/tests/compose.mobilizon.yml")
compose() { docker compose -p mmg-mz-test "${files[@]}" "$@"; }
envfile=$(mktemp)
config=$(mktemp -d)
cleanup() {
  compose down --volumes >/dev/null 2>&1 || true
  rm -rf "$envfile" "$config"
}
trap cleanup EXIT

if [[ ${MMG_TEST_GROUPS_ONLY:-} ]]; then
  docker run --rm --entrypoint cat kaihuri/mobilizon:5.1.4 /etc/mobilizon/config.exs >"$config/config.exs"
  printf '\nconfig :mobilizon, :restrictions, only_groups_can_create_events: true, only_admin_can_create_groups: true\n' >>"$config/config.exs"
  chmod 755 "$config" && chmod 644 "$config/config.exs"
  printf 'services: {mobilizon: {volumes: ["%s/config.exs:/etc/mobilizon/config.exs:ro"]}}\n' "$config" >"$config/compose.yml"
  files+=(-f "$config/compose.yml")
fi

compose up -d --wait >/dev/null 2>&1 || { compose logs --tail 30; exit 1; }
password=$(openssl rand -hex 16)
for user in organiser member second; do
  docker exec mmg-mz-test mobilizon_ctl users.new "$user@example.org" -p "$password" \
    --profile-username "$user" --profile-display-name "$user" >/dev/null
done

export MMG_TEST_API="http://127.0.0.1:$MZ_PORT/api"
if [[ ${MMG_TEST_GROUPS_ONLY:-} ]]; then
  docker exec mmg-mz-test mobilizon_ctl users.new boss@example.org -p "$password" \
    --profile-username boss --profile-display-name boss --admin >/dev/null
  MMG_TEST_PASSWORD=$password "$@"
  exit
fi
python3 "$repo/tests/rsvp.py" "$MMG_TEST_API" "$envfile" <<<"$password"
if (($#)); then
  # Mobilizon allows only a few sign-ins a minute and counts them in memory: start the command afresh.
  compose restart mobilizon >/dev/null 2>&1
  compose up -d --wait >/dev/null 2>&1
  MMG_TEST_EMAIL=member@example.org MMG_TEST_PASSWORD=$password MMG_TEST_EVENT=$(<"$envfile") "$@"
fi
