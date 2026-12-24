# MMG backend

Backend contract for the Melbourne Men's Group app proof of concept.
Closed: reached over Tailscale (or the LAN), never through Cloudflare for Mobilizon.

## Events: Mobilizon 5.1.4

- API: `POST http://<tailscale-host>:4000/api` (GraphQL). Plain HTTP, so the app needs an ATS exception.
- Operations: `graphql/`. Check them with `./check.py <api-url>`.
- Sign in with the `login` mutation. Browser OAuth does not suit plain HTTP: the web pages
  send `upgrade-insecure-requests`.
- Send `Authorization: Bearer <accessToken>`. On 401, use `refreshToken`.
- `actorId` for RSVP comes from `me`.
- Media and event URLs come back on `https://events.evanroth.dev`, which is behind Cloudflare
  Access. Rewrite the scheme, host and port to the API's before loading.
- Without `beginsOn`, `listEvents` shows upcoming events. There are none at present, and the one
  existing event is in the past, so pass an early `beginsOn` to see it.
- Do not create test data. `joinEvent` and `leaveEvent` write to the real instance.

## Chat: Matrix

MMG's own Synapse and Postgres (`docker-compose.yml`), private to the LAN and Tailscale, and not federated.

- Homeserver URL: `http://<tailscale-host>:8118`. Plain HTTP, so the app needs an ATS exception.
- Server name: `mmg.internal`, so users are `@name:mmg.internal`. It cannot be changed later;
  a server for real members needs a fresh install under a real domain.
- Sign-in is username and password. There is no Matrix Authentication Service.
- No push notifications yet (that needs Sygnal and an Apple push key).

| Task | Command |
|---|---|
| First-time setup | `./setup.sh <data-dir> <public-url>` |
| Start | `docker compose --env-file <data-dir>/stack.env up -d` |
| Add an account | `./create-user.sh` |
| Create private spaces | `./create-spaces.py <url> <data-dir>/synapse/homeserver.yaml @you:mmg.internal Leadership Members` |
| Test on a throwaway copy | `tests/test.sh` |
| Test RSVP on a throwaway Mobilizon | `tests/rsvp.sh` |

Mobilizon refuses joins on a full event but accepts them on a past or cancelled one, so clients must not offer RSVP for either.
`updateEvent` resets whatever it is not given, so clients send `eventForEdit`'s values back with every change.

The real server is set to allow only group events, with only site admins creating groups, so only a
group's admins and moderators can create events. Clients ask with `mayCreate`.

### Removing a room from a space

Send `{"via": []}` as the content of both `m.space.child` and `m.space.parent`. Never send `{}`
or redact the event: Element X cannot read a link without `via`, and its sync fails and
retries in a loop.
