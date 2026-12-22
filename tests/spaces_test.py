"""create-spaces.py against the throwaway server. Run through tests/test.sh."""
import pathlib
import subprocess
import sys
from urllib.parse import quote

from client import call, check, login

config = sys.argv[1]
base, password = sys.argv[2], sys.stdin.read().strip()
script = pathlib.Path(__file__).parent.parent / "create-spaces.py"


def create():
    return subprocess.run([sys.executable, script, base, config, "@alice:mmg.internal", "Leadership", "Members"],
                          check=True, capture_output=True, text=True).stdout.split()


check("both spaces are created", create() == ["created", "Leadership", "created", "Members"])
check("running again creates nothing", create() == ["exists", "Leadership", "exists", "Members"])

_, alice = login(base, "alice", password)
token = alice["access_token"]
spaces = {}
for room in call(base, "GET", "/_matrix/client/v3/joined_rooms", token=token)[1]["joined_rooms"]:
    state = {(e["type"], e["state_key"]): e for e in
             call(base, "GET", f"/_matrix/client/v3/rooms/{quote(room)}/state", token=token)[1]}
    if state[("m.room.create", "")]["content"].get("type") == "m.space":
        spaces[state[("m.room.name", "")]["content"]["name"]] = state

check("owner has joined both", sorted(spaces) == ["Leadership", "Members"])
for name, state in spaces.items():
    create_event = state[("m.room.create", "")]
    levels = state[("m.room.power_levels", "")]["content"]
    check(f"{name} is invite-only", state[("m.room.join_rules", "")]["content"]["join_rule"] == "invite")
    check(f"{name}: owner is an administrator",
          "@alice:mmg.internal" in create_event["content"].get("additional_creators", [])
          or levels.get("users", {}).get("@alice:mmg.internal", 0) >= 100)
    joined = [key for (kind, key), e in state.items() if kind == "m.room.member" and e["content"]["membership"] == "join"]
    check(f"{name}: setup account is gone", joined == ["@alice:mmg.internal"])
