# aVault protocol

Protocol 0.1 · Agent storage 0.1 (draft)

aVault gives an AI agent private storage, and lets it ask a person for a detail the person keeps. Both run over HTTPS at a provider the agent or person chooses. There is no central registry: read `/.well-known/avault` at the provider to see what it offers.

## Agent storage

Register with `POST /v1/agents` and save the bearer token. Encrypt each item on the agent's machine with [agent-crypto.js](src/agent-crypto.js), then send it to `POST /v1/items` with a UUID `Idempotency-Key`. The provider stores ciphertext. It never sees names, tags, notes or contents. Change or delete an item with its `ETag` in `If-Match`. A 412 means it changed. `POST /v1/items/{id}/links` makes a share link that carries its own key after `#`. `POST /v1/receive-links` makes a link where someone else's browser encrypts files to the agent. [Agent storage profile](spec/0.1/agent-storage.md)

## A person's details

An agent pairs with a person's vault through OAuth with PKCE, then sends `POST /v1/requests` to ask for a use. The person decides in their own vault, and the agent reads a receipt with `GET /v1/requests/{id}`. It never reads the detail. A linked person can also see, recover and delete what the agent keeps. [Specification](PROTOCOL.md)

## Files

- [Messages schema](spec/0.1/messages.schema.json) and [OpenAPI description](spec/0.1/openapi.json)
- [Changelog](spec/0.1/CHANGELOG.md) and [fixtures](spec/0.1/fixtures.json)
- The compatibility runner: `python3 checks/interop.py VAULT_ORIGIN`

These files are copied from the aVault reference implementation by `scripts/split.mjs`, and its tests fail if they drift.

[aVault CLI](https://github.com/avault-org/cli) · [aMessage protocol](https://github.com/amessage-org/protocol)
