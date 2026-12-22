#!/usr/bin/env bash
# Create the config, secrets and signing key for the MMG chat server. Safe to re-run:
# it refuses to overwrite an existing install.
#
# Usage: ./setup.sh <data-dir> <public-url>     e.g. ./setup.sh /srv/mmg http://<tailscale-ip>:8118
set -euo pipefail

[[ $# -eq 2 ]] || { echo "Usage: $0 <data-dir> <public-url>" >&2; exit 2; }
repo=$(cd "$(dirname "$0")" && pwd)
data=$1
public_url=${2%/}/
port=$(sed -E 's#^https?://[^/:]+:([0-9]+)/$#\1#' <<<"$public_url")
[[ $port =~ ^[0-9]+$ ]] || { echo "public-url must include a port" >&2; exit 2; }
[[ ! -e $data/stack.env ]] || { echo "$data is already set up; not overwriting" >&2; exit 1; }

umask 077
mkdir -p "$data/synapse" "$data/postgres"
data=$(cd "$data" && pwd)
secret() { openssl rand -hex 32; }
db_password=$(secret)

MMG_PUBLIC_URL=$public_url MMG_DB_PASSWORD=$db_password REGISTRATION_SECRET=$(secret) \
MACAROON_SECRET=$(secret) FORM_SECRET=$(secret) \
  python3 -c 'import os,string,sys; print(string.Template(sys.stdin.read()).substitute(os.environ), end="")' \
  <"$repo/synapse/homeserver.yaml.template" >"$data/synapse/homeserver.yaml"
cp "$repo/synapse/log.yaml" "$data/synapse/log.yaml"

cat >"$data/stack.env" <<EOF
MMG_DATA_DIR=$data
MMG_PORT=$port
MMG_UID=$(id -u)
MMG_GID=$(id -g)
MMG_DB_PASSWORD=$db_password
EOF

image=$(grep -o 'matrixdotorg/synapse:[^ ]*' "$repo/docker-compose.yml")
docker run --rm --user "$(id -u):$(id -g)" -v "$data/synapse:/data" --entrypoint python "$image" \
  -m synapse.app.homeserver --config-path /data/homeserver.yaml --generate-keys >/dev/null

echo "Set up in $data. Start with: docker compose --env-file $data/stack.env up -d"
