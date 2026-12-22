# MMG backend

Backend contract for the Melbourne Men's Group app proof of concept.
Closed: LAN only, no Cloudflare access to Mobilizon.

## Events: Mobilizon 5.1.4

- API: `POST http://<mobilizon-lan-host>:4000/api` (GraphQL). Plain HTTP, so the app needs an ATS exception.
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

Forest Network test stack, `test-matrix.theforestnetwork.earth`. It is already served publicly
through Cloudflare.
