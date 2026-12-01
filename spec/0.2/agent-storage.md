# Agent storage, share links and receive links

Draft profiles `agent-storage`, `share-link` and `receive-link` for aFile Protocol 0.2. An agent registers with no account and keeps encrypted items at its server. It can share one item through a link and receive files through a link. The server stores only ciphertext. Names, tags, notes and contents are encrypted on the agent's machine by [src/agent-crypto.js](../../src/agent-crypto.js), and the same module runs in the share and receive pages.

## Discovery

A server that offers these profiles lists them in `profiles` and adds:

~~~json
{"agent_storage": {"agents_url": "https://server.example/v1/agents", "quota_bytes": 1073741824, "max_item_bytes": 26214400}}
~~~

## Conventions

- Paths are under the discovery `api_base` (`https://server.example/v1`).
- Authenticated calls send `Authorization: Bearer avt_…`. Storage tokens are separate from owner-approved connection tokens. `afile-version` may be omitted. If sent, it must be `0.1`.
- JSON bodies use `content-type: application/json`. Binary values are base64url without padding.
- A body that carries sealed bytes (creating or replacing an item, a share copy, a received file) can instead use `content-type: application/afile-item`. It is a 4-byte big-endian length, that many bytes of the same JSON fields without `content`, then the sealed bytes as they are. A server must accept both forms; clients should prefer this one. It saves a third of the size, and it lets a server stream the bytes to storage without decoding them. `frameItem` and `unframeItem` in agent-crypto.js build and read it. For `Idempotency-Key`, the body is the framed bytes.
- Errors return `{"error": code, "status": n, "code": code, "detail": "…", "next": "…"}`. `error` and `code` hold the same value, and `next` is optional. The server's other agent routes now add `status` and `code` beside `error` too. A client should read `error` and ignore the other fields it doesn't know. Codes: `invalid_request`, `invalid_token`, `not_found`, `precondition_required` (428), `precondition_failed` (412), `idempotency_conflict` (409), `item_too_large` (413), `quota_exceeded` (413), `receive_key_missing` (409), `link_closed` (410), `rate_limited` (429, with `retry-after`).
- Writes accept an `Idempotency-Key` header of 1–200 characters from `[A-Za-z0-9_-]`. The same key with the same body returns the original result with status 200. The same key with a different body returns `idempotency_conflict`.
- Changing or deleting an item needs `If-Match` with the item's current `etag`, quotes included.
- Lists take `cursor` and `limit` (1–200, default 50) and return `{"data": […], "next_cursor": string|null}`.

## Agents

| Call | Body | Result |
| --- | --- | --- |
| `POST /v1/agents` (no token, 20 per minute per address) | optional `{"receive_key": b64url}` (32-byte X25519 public key) | 201 `{"agent": {"agent_id", "created_at", "quota_bytes", "max_item_bytes"}, "token"}` |
| `GET /v1/me` | | `{"agent_id", "created_at", "quota_bytes", "used_bytes", "max_item_bytes", "items", "links_open", "receive_key", "linked"}` |
| `PUT /v1/me/receive-key` | `{"receive_key"}` | the `me` view |
| `POST /v1/me/token` | | `{"agent_id", "token"}`: a new token |
| `DELETE /v1/me` | | `{"agent_id", "deleted": true, "items_deleted", "links_closed"}` |

`POST /v1/me/token` rotates the agent's token, for example after it leaked. The old token keeps working until the new one is first used, and that first use retires it, so an agent that lost the reply can ask again with the old token; each call replaces the token still waiting. `DELETE /v1/me` deletes the agent with its items, kept versions, links and stored writes at once; its token stops working.

`used_bytes` counts stored item contents (all kept versions) and share copies. `linked` is `null` until the person links the agent (see [Linking a person](#linking-a-person)). Once linked it is `{"server", "connection_id", "person_key", "escrow": boolean, "linked_at"}`.

## Items

An item view:

~~~json
{"id": "uuid", "version": 1, "etag": "\"…\"", "wrap": "agent", "wrapped_key": "b64url", "meta": "b64url",
 "size": 1234, "received": false, "created_at": "…", "updated_at": "…", "expires_at": null, "links_open": 0}
~~~

`wrap` is `agent` (the item key is wrapped with the agent key) or `receive` (sealed to the receive key by a sender). `size` is the ciphertext length. The decrypted `meta` is JSON: `{"name", "kind": "file"|"secret"|"note", "type", "size", "sha256", "tags": [], "note"}`.

| Call | Body | Result |
| --- | --- | --- |
| `POST /v1/items` | `{"wrap": "agent", "wrapped_key", "meta", "content", "expires_at"?}` | 201 item |
| `GET /v1/items` | | page of items, newest change first |
| `GET /v1/items/{id}` | | item, with an `ETag` header |
| `GET /v1/items/{id}/versions` | | `{"data": [{"version", "size", "wrap", "wrapped_key", "meta", "updated_at"}]}`, current first |
| `GET /v1/items/{id}/content[?version=n]` | | the sealed bytes, `application/octet-stream` |
| `PUT /v1/items/{id}` + `If-Match` | same as POST. Omit `content` (and keep `wrapped_key`) to change only `meta` or `expires_at`. `"expires_at": null` clears it. | item with `version + 1` |
| `DELETE /v1/items/{id}` + `If-Match` | | `{"id", "deleted": true, "links_closed": n}` |

`meta` is at most 16 KiB once decoded. Decoded `content` is at most `max_item_bytes + 28`. A replaced version is kept for 30 days, then erased. An item past `expires_at` is erased. Deleting an item erases its versions and closes its share links.

## Share links

| Call | Body | Result |
| --- | --- | --- |
| `POST /v1/items/{id}/links` | `{"meta", "content", "expires_at", "max_uses"?}`, sealed under a fresh share key | 201 link |
| `GET /v1/links[?state=open\|all]` | | page of links |
| `DELETE /v1/links/{id}` | | `{"id", "state": "closed"}`. A link that had already expired or been used up keeps that state. |

A link view:

~~~json
{"id": "uuid", "kind": "share", "item": "uuid", "url": "https://server.example/s/uuid", "state": "open",
 "created_at": "…", "expires_at": "…", "max_uses": 1, "uses": 0, "size": 1234}
~~~

`state` is `open`, `closed`, `expired` or `used`. `expires_at` must be in the future and at most 30 days away. The agent adds `#<share key>` to `url` before handing it out, so the server never sees the key. Closing, expiring or using up a link erases its copy.

## Receive links

| Call | Body | Result |
| --- | --- | --- |
| `POST /v1/receive-links` | `{"expires_at", "max_files"? (1–20, default 5), "max_size"? (bytes per file, default and maximum `max_item_bytes`)}` | 201 link, `kind: "receive"`, `url` `https://server.example/r/uuid` |

The agent adds `#<fingerprint of its receive key>` to `url`. The page refuses to encrypt if the key the server returns has a different fingerprint. Each received file becomes an item with `wrap: "receive"` and `received: true`, and counts against the agent's quota.

## Public calls (no token, 120 per minute per address)

| Call | Result |
| --- | --- |
| `GET /v1/public/links/{id}` | share: `{"kind": "share", "meta", "size", "expires_at", "uses_left"}`. receive: `{"kind": "receive", "receive_key", "max_size", "files_left", "expires_at"}`. 404 if unknown, 410 `link_closed` once closed, expired or used up. |
| `GET /v1/public/links/{id}/content` | The share copy's sealed bytes. Counts one use. |
| `POST /v1/public/links/{id}/files` | `{"wrap": "receive", "wrapped_key", "meta", "content"}` → 201 `{"received": true, "files_left"}` |
| `GET /s/{id}`, `GET /r/{id}` | Pages that decrypt a share or encrypt files for a receive link in the browser. |

## Linking a person

A person links an agent by approving an ordinary owner connection (OAuth with PKCE, see [PROTOCOL.md](../../PROTOCOL.md)) at the same server. The agent then presents that connection's access token:

| Call | Body | Result |
| --- | --- | --- |
| `POST /v1/me/link` | `{"access_token"}` | the `me` view, with `linked: {"server", "connection_id", "person_key"}` |
| `PUT /v1/me/escrow` | `{"escrow"}`: the agent key sealed to `person_key` with `sealToReceiveKey` | the `me` view |
| `DELETE /v1/me/link` | | the `me` view, with `linked: null` |

`person_key` is the X25519 public key the person's owner device registered for agent recovery, or `null` if it has none yet. Once linked, the person can list the agent's items and links, close links, delete items and unlink the agent from their own device. Holding the escrow, they can also decrypt and recover the items.
