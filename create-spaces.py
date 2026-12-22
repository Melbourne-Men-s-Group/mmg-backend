#!/usr/bin/env python3
"""Create private spaces administered by an existing user. Safe to re-run.

A temporary account creates them, joins the owner, then is deactivated, so the
owner's password is never needed.

Usage: ./create-spaces.py <homeserver-url> <homeserver.yaml> <owner-id> <name>...
"""
import hashlib
import hmac
import json
import re
import secrets
import sys
import urllib.parse
import urllib.request


def call(base, method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base.rstrip("/") + path, data, headers, method=method)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def register_temporary_admin(base, config_path):
    with open(config_path) as config:
        shared = re.search(r'^registration_shared_secret: "(.+)"$', config.read(), re.M).group(1)
    nonce = call(base, "GET", "/_synapse/admin/v1/register")["nonce"]
    username, password = f"setup-{secrets.token_hex(4)}", secrets.token_hex(32)
    mac = hmac.new(shared.encode(), "\0".join([nonce, username, password, "admin"]).encode(), hashlib.sha1)
    return call(base, "POST", "/_synapse/admin/v1/register",
                {"nonce": nonce, "username": username, "password": password, "admin": True, "mac": mac.hexdigest()})


def space_names(base, token, owner):
    rooms = call(base, "GET", f"/_synapse/admin/v1/users/{urllib.parse.quote(owner)}/joined_rooms", token=token)
    details = (call(base, "GET", f"/_synapse/admin/v1/rooms/{urllib.parse.quote(r)}", token=token)
               for r in rooms["joined_rooms"])
    return {d["name"] for d in details if d["room_type"] == "m.space"}


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__.strip().splitlines()[-1])
    base, config_path, owner, *names = sys.argv[1:]
    helper = register_temporary_admin(base, config_path)
    token = helper["access_token"]
    try:
        call(base, "GET", f"/_synapse/admin/v2/users/{urllib.parse.quote(owner)}", token=token)  # fails if no such user
        existing = space_names(base, token, owner)
        for name in names:
            if name in existing:
                print(f"exists   {name}")
                continue
            # trusted_private_chat gives the invited owner the same power as the creator.
            room = call(base, "POST", "/_matrix/client/v3/createRoom",
                        {"name": name, "preset": "trusted_private_chat", "invite": [owner],
                         "creation_content": {"type": "m.space"}}, token)["room_id"]
            call(base, "POST", f"/_synapse/admin/v1/join/{urllib.parse.quote(room)}", {"user_id": owner}, token)
            print(f"created  {name}")
    finally:
        call(base, "POST", f"/_synapse/admin/v1/deactivate/{urllib.parse.quote(helper['user_id'])}",
             {"erase": False}, token)


if __name__ == "__main__":
    main()
