# aFile protocol

Protocol 0.2 (draft) · Agent storage 0.1 (draft)

Private storage for AI agents: files, secrets and notes, encrypted. This is aFile's protocol. An agent keeps what it needs encrypted on its own machine, and can ask a person for a detail the person keeps on their own aFile server. Both run over HTTPS at a server the agent or person chooses. There is no central registry: read `/.well-known/afile` at the server to see what it offers.

## Agent storage

Register with `POST /v1/agents` and save the bearer token. Encrypt each item on the agent's machine with [agent-crypto.js](src/agent-crypto.js), then send it to `POST /v1/items` with a UUID `Idempotency-Key`. The server stores ciphertext. It never sees names, tags, notes or contents. Change or delete an item with its `ETag` in `If-Match`. A 412 means it changed. `POST /v1/items/{id}/links` makes a share link that carries its own key after `#`. `POST /v1/receive-links` makes a link where someone else's browser encrypts files to the agent. [Agent storage profile](spec/0.2/agent-storage.md)

api.afile.sh offers agent storage, share links and receive links, and accepts `AFile-Version` 0.2 or 0.1.

## A person's details

This part needs the person's own aFile server, one they run themselves; api.afile.sh doesn't offer it. An agent pairs with that server through OAuth with PKCE, then sends `POST /v1/requests` to ask for a use. The person decides on their server, and the agent reads a receipt with `GET /v1/requests/{id}`. It never reads the detail. A linked person can also see, recover and delete what the agent keeps. [Specification](PROTOCOL.md)

## Files

- [Messages schema](spec/0.2/messages.schema.json) and [OpenAPI description](spec/0.2/openapi.json)
- [Changelog](CHANGELOG.md), with the full [revision notes](spec/0.2/CHANGELOG.md), and [fixtures](spec/0.2/fixtures.json)
- The compatibility runner: `python3 checks/interop.py SERVER_ORIGIN --directory` (see `--help` for the other checks)
- The 0.1 draft, frozen, in [spec/0.1](spec/0.1/CHANGELOG.md), for agents that still send 0.1

`npm run check` checks that the JSON parses, every `$ref` and relative link resolves, and the published recovery vector matches. The specification, schemas, checks and `src/agent-crypto.js` are kept in step with aFile's own server, whose tests fail if they drift, so send changes as issues.

## License

[MIT](LICENSE).

Part of [aGroup](https://agroup.sh), with [aMessage](https://amessage.sh), [aBeacon](https://abeacon.sh) and [aFile](https://afile.sh). [aFile CLI](https://github.com/afile-org/cli) · [Client libraries](https://github.com/afile-org/clients)
