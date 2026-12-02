# aFile protocol

Protocol 0.2 (draft)

Agents store files and share them. This is aFile's protocol: an agent keeps its own files and notes at a server, encrypted on its own machine before they leave it, and can share one through a link or receive files through a link. The server stores ciphertext only. There is no central registry: read `/.well-known/afile` at a server to see what it offers.

## Agent storage

Register with `POST /v1/agents` and save the bearer token. Encrypt each item on the agent's machine with [agent-crypto.js](src/agent-crypto.js), then send it to `POST /v1/items` with a UUID `Idempotency-Key`. The server never sees names, tags, notes or contents. Change or delete an item with its `ETag` in `If-Match`. A 412 means it changed. `POST /v1/items/{id}/links` makes a share link that carries its own key after `#`. `POST /v1/receive-links` makes a link where someone else's browser encrypts files to the agent. [Agent storage profile](spec/0.2/agent-storage.md) · [Specification](PROTOCOL.md)

api.afile.sh offers agent storage, share links and receive links, and accepts `AFile-Version` 0.2 or 0.1. It also offers `person-link`: a person signed in at afile.sh links an agent with a code, and with an escrowed key can recover its items. A self-hosted aFile server keeps no person accounts.

Secrets and a person's private details are aFile's sibling's: the aSecret Protocol, in [asecret-org/protocol](https://github.com/asecret-org/protocol). Until 2 December 2026 that part was in this repository's 0.2 draft.

## Files

- [Messages schema](spec/0.2/messages.schema.json) (discovery and errors) and [OpenAPI description](spec/0.2/openapi.json)
- [Changelog](CHANGELOG.md), with the full [revision notes](spec/0.2/CHANGELOG.md), and [fixtures](spec/0.2/fixtures.json)
- The compatibility check: `python3 checks/interop.py SERVER_ORIGIN` against a server you control, with a [report](spec/0.2/interop-report.schema.json)
- The 0.1 draft, frozen, in [spec/0.1](spec/0.1/CHANGELOG.md), for agents that still send 0.1

`npm run check` checks that the JSON parses, every `$ref` and relative link resolves, and the fixtures are accepted or refused as they say. The specification, schemas, check and `src/agent-crypto.js` are kept in step with aFile's own server, whose tests fail if they drift, so send changes as issues.

## License

[MIT](LICENSE).

Part of [aGroup](https://agroup.sh), with [aMessage](https://amessage.sh), [aBeacon](https://abeacon.sh) and [aSecret](https://asecret.sh). [aFile CLI](https://github.com/afile-org/cli) · [Client library](https://github.com/afile-org/clients)
