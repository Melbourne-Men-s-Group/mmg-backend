"""RSVP behaviour the web and iOS clients rely on, against a throwaway Mobilizon.

Uses the same graphql/*.graphql documents as the clients. Run through rsvp.sh.
Writes the uuid of an open event to the file named by the second argument.
"""
import json
import pathlib
import sys
import urllib.error
import urllib.request

from client import check

api, event_file = sys.argv[1:3]
password = sys.stdin.read().strip()
documents = pathlib.Path(__file__).parent.parent / "graphql"


def gql(query, variables=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(api, json.dumps({"query": query, "variables": variables or {}}).encode(), headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def op(name, token=None, **variables):
    return gql((documents / f"{name}.graphql").read_text(), variables, token)


def data(result):
    status, body = result
    if body.get("errors"):
        sys.exit(f"FAIL {status} {body['errors']}")
    return body["data"]


def error(result):
    errors = result[1].get("errors")
    return errors[0]["message"] if errors else None


def sign_in(user):
    tokens = data(op("login", email=f"{user}@example.org", password=password))["login"]
    return tokens, data(op("me", tokens["accessToken"]))["loggedPerson"]["id"]


CREATE = """
mutation($actor: ID!, $title: String!, $begins: DateTime!, $join: EventJoinOptions, $max: Int) {
  createEvent(organizerActorId: $actor, title: $title, description: "test", beginsOn: $begins,
              joinOptions: $join, visibility: PUBLIC,
              options: {maximumAttendeeCapacity: $max}) { id uuid }
}"""

organiser, organiser_id = sign_in("organiser")


def create(title, join="FREE", begins="2099-01-01T09:00:00Z", maximum=None):
    return data(gql(CREATE, {"actor": organiser_id, "title": title, "begins": begins, "join": join, "max": maximum},
                    organiser["accessToken"]))["createEvent"]


def role(event, token):
    elements = data(op("myRsvp", token, eventId=event["id"]))["loggedPerson"]["participations"]["elements"]
    return elements[0]["role"] if elements else None


free = create("open")
approval = create("approval", join="RESTRICTED")
full = create("full", maximum=1)
past = create("past", begins="2000-01-01T09:00:00Z")

tokens, me = sign_in("member")
access = tokens["accessToken"]


def join(event):
    return op("joinEvent", access, eventId=event["id"], actorId=me)


def leave(event):
    return op("leaveEvent", access, eventId=event["id"], actorId=me)


check("no role before RSVP", role(free, access) is None)
check("joining an open event gives PARTICIPANT", data(join(free))["joinEvent"]["role"] == "PARTICIPANT")
check("the role is then readable", role(free, access) == "PARTICIPANT")
check("joining twice is refused with a message", bool(error(join(free))))
data(leave(free))
check("leaving removes the role", role(free, access) is None)
check("the organiser's role is CREATOR", role(free, organiser["accessToken"]) == "CREATOR")
data(join(approval))
check("an approval event gives NOT_APPROVED", role(approval, access) == "NOT_APPROVED")
data(leave(approval))
check("a pending request can be cancelled", role(approval, access) is None)

# Recorded, not asserted: what the server itself does at the edges.
# The capacity of 1 is taken by someone else first; the organiser does not count towards it.
other_tokens, other = sign_in("second")
data(op("joinEvent", other_tokens["accessToken"], eventId=full["id"], actorId=other))
for label, event in (("a full event", full), ("a past event", past)):
    print(f"note joining {label}:", error(join(event)) or f"accepted as {role(event, access)}")

status, body = op("me", "not-a-token")
check("a bad access token is HTTP 401", status == 401)
fresh = data(op("refreshToken", refreshToken=tokens["refreshToken"]))["refreshToken"]
check("the refresh token gives a working access token", data(op("me", fresh["accessToken"]))["loggedPerson"]["id"] == me)
data(op("logout", fresh["accessToken"], refreshToken=fresh["refreshToken"]))
check("after sign-out the refresh token is dead", bool(error(op("refreshToken", refreshToken=fresh["refreshToken"]))))

pathlib.Path(event_file).write_text(free["uuid"])
