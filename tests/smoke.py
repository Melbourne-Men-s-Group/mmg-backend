"""What the app needs from the chat server. Run through tests/test.sh."""
import json
import sys
import urllib.error
import urllib.request

base, password = sys.argv[1], sys.stdin.read().strip()


def call(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(base + path, data, headers, method=method), timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def check(name, condition):
    print("ok  " if condition else "FAIL", name)
    if not condition:
        sys.exit(1)


def login(user, secret):
    return call("POST", "/_matrix/client/v3/login",
                {"type": "m.login.password", "identifier": {"type": "m.id.user", "user": user}, "password": secret})


_, versions = call("GET", "/_matrix/client/versions")
check("simplified sliding sync is offered", versions["unstable_features"].get("org.matrix.simplified_msc3575"))
_, flows = call("GET", "/_matrix/client/v3/login")
check("password login is offered", any(f["type"] == "m.login.password" for f in flows["flows"]))
status, _ = call("POST", "/_matrix/client/v3/register", {"username": "stranger", "password": password})
check("public sign-up is refused", status == 403)
status, _ = login("alice", "wrong-password")
check("wrong password is refused", status == 403)
status, alice = login("alice", password)
check("correct password signs in", status == 200 and alice["user_id"] == "@alice:mmg.internal")
_, bob = login("bob", password)
status, room = call("POST", "/_matrix/client/v3/createRoom", {"invite": [bob["user_id"]]}, alice["access_token"])
check("room can be created", status == 200)
status, _ = call("POST", f"/_matrix/client/v3/join/{room['room_id']}", {}, bob["access_token"])
check("invited user can join", status == 200)
status, _ = call("PUT", f"/_matrix/client/v3/rooms/{room['room_id']}/send/m.room.message/1",
                 {"msgtype": "m.text", "body": "hello"}, alice["access_token"])
check("message can be sent", status == 200)
_, sync = call("POST", "/_matrix/client/unstable/org.matrix.simplified_msc3575/sync",
               {"lists": {"all": {"ranges": [[0, 9]], "required_state": [], "timeline_limit": 5}}}, bob["access_token"])
events = sync.get("rooms", {}).get(room["room_id"], {}).get("timeline", [])
check("other user receives it over sliding sync", any(e.get("content", {}).get("body") == "hello" for e in events))
