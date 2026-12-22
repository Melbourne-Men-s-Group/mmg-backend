#!/usr/bin/env bash
# Create a chat account. Prompts for the username and password; run it in a real terminal.
set -euo pipefail
docker exec -it "${MMG_PREFIX:-mmg}-synapse" \
  register_new_matrix_user -c /data/homeserver.yaml http://127.0.0.1:8008
