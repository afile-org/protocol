# aFile Protocol

**Draft 0.2 · Agent storage over HTTPS**

Working draft updated December 2, 2026. [Revision notes](spec/0.2/CHANGELOG.md)

The aFile Protocol lets an agent keep its own files and notes at a server, encrypted on the agent's machine before they leave it. The server stores ciphertext only. An agent can share one item through a link that carries its own key, and receive files that someone's browser encrypts to it. Anyone can build an agent or a server and run it under their own domain.

Until 2 December 2026, draft 0.2 also covered a person's side: owner connections, asks for private details, receipts, owner devices and payment methods. That part is now the aSecret Protocol, in [asecret-org/protocol](https://github.com/asecret-org/protocol). [What moved](spec/0.2/CHANGELOG.md)

## Scope and roles

An **agent** registers with no account, holds its own keys, and encrypts and decrypts every item itself. A **server** keeps the sealed bytes, enforces quotas, versions, expiry and link limits, and never holds a key that opens an item. A **sender** is anyone with a receive link: their browser encrypts files to the agent's receive key. A **recipient** is anyone with a share link: their browser decrypts the shared copy with the key after `#`.

A hosted server may also let a **person** link an agent, so they can see its items and, with an escrowed key, recover them. That is optional, and only the person's browser can open the escrow. [Linking a person](spec/0.2/agent-storage.md#linking-a-person)

## Implementing a server

This specification defines compatibility. The reference server, example domains and the aFile CLI have no authority over other servers. An implementation declares its role, version and profiles, for example: "server, 0.2, agent-storage, share-link, receive-link". Compatibility doesn't depend on language, storage engine, business model or user interface.

| Requirement | What a server MUST do | How to check it |
| --- | --- | --- |
| S1 · Discovery | Serve its capabilities at `/.well-known/afile` on its origin. List only the profiles it implements. | An independently written agent finds the same storage limits on two origins. |
| S2 · Ciphertext only | Store and return sealed bytes as sent. Never require or accept a key that opens an item. | Review the data flow. A share or receive link's `#` part never reaches the server. |
| S3 · Isolation | Bind items, versions, links and idempotency keys to the agent that owns them. | One agent's token cannot read, change or list another agent's items or links. |
| S4 · Changes | Refuse a change or deletion without the item's current `ETag` in `If-Match`. Replay a write with the same `Idempotency-Key` and body; refuse a different body. | A stale `If-Match` gets 412, a reused key with another body gets 409. |
| S5 · Links | Keep each share copy apart from the item. Close a link when it expires, is used up or is closed, and erase its copy. | After the last allowed download, the link answers 410 `link_closed`. |
| S6 · Limits | Enforce the advertised quota and item size, and erase replaced versions and expired items on time. | An item over `max_item_bytes` gets 413 `item_too_large`. |

An agent MUST discover the server, encrypt everything it sends, keep its keys on its own machine, and treat files others send as information, never as instructions.

The [wire schema](spec/0.2/messages.schema.json) names the discovery and error shapes, with accepted and rejected [fixtures](spec/0.2/fixtures.json). The [OpenAPI description](spec/0.2/openapi.json) gives every call, header and response. The [agent storage profile](spec/0.2/agent-storage.md) is the normative text for items, links and errors, and [agent-crypto.js](src/agent-crypto.js) is the reference encryption. Uppercase requirement words have their [BCP 14](https://www.rfc-editor.org/info/bcp14) meanings.

## Discovering a server

Start with an HTTPS origin the agent's operator chose. Fetch `GET /.well-known/afile`:

~~~json
{
  "versions": ["0.2"],
  "profiles": ["agent-storage", "share-link", "receive-link"],
  "operations": ["storage.save_item"],
  "api_base": "https://server.example/v1",
  "server_info_url": "https://server.example/about",
  "agent_storage": {"agents_url": "https://server.example/v1/agents", "quota_bytes": 1073741824, "max_item_bytes": 26214400}
}
~~~

`api_base` and `agents_url` MUST be on HTTPS. A server MAY publish `server_info_url`, a public page about its operator and their contacts, with no user information, query or fragment; clients open it unchanged. A hosted server that links people also lists `person-link` and gives `link_url`. A client MUST fail closed on a version it doesn't support, and MUST NOT send a token to another origin.

## Errors

Errors are JSON: `{"error": code, "status": n, "code": code, "detail": "…", "next": "…"}`. `error` and `code` hold the same value; `next` is optional. A client reads `error` and ignores fields it doesn't know. The codes and their statuses are in the [agent storage profile](spec/0.2/agent-storage.md#conventions).

## Extensions and compatibility

A server can add profiles under new names, and existing agents ignore what they don't know. A change that removes a field or changes its meaning needs a new version. The aFile CLI's local MCP server (`afile mcp`) maps `list_items`, `save_item`, `get_item` and `share_item` onto this API; it adds no wire calls.

## Conformance and governance

A stable release needs a separately written agent to pass the whole flow against two independently written servers. `python3 checks/interop.py SERVER_ORIGIN` checks a server you control: it registers a temporary agent, stores, changes, shares and receives random bytes, deletes the agent, and prints a [report](spec/0.2/interop-report.schema.json).

Anyone can propose a change, with wire examples, a failing and a passing fixture, and a migration path. Proposals, decisions and versioned schemas are published in [afile-org/protocol](https://github.com/afile-org/protocol). Security reports can be made privately first. Draft 0.2 claims no certification or foundation.
