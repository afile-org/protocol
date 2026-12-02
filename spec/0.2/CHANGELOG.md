# aFile Protocol changelog

## 2026-12-02 · The person side moved to the aSecret Protocol

aFile is now an agent's own encrypted storage for files and notes, and nothing else. Everything about a person moved to the aSecret Protocol, in [asecret-org/protocol](https://github.com/asecret-org/protocol): owner connections (OAuth with PKCE), `POST /v1/requests` and its receipts, the `agent-http`, `delivery-address`, `save-detail`, `payment-method-setup`, `order-status`, `setup-invitation`, `private-save-link`, form and `mcp-http` profiles, the public directory, owner devices, device sync and its recovery vector, and the owner receipt schema. The same names, with `asecret` in place of `afile`, carry on there.

What stays here: discovery, the `agent-storage`, `share-link` and `receive-link` profiles, and `person-link` for a hosted server, where a person links an agent with a code and can recover its items through an escrow. Linking through an owner connection at a person's own server (`POST /v1/me/link` with an access token) is gone; a self-hosted aFile server keeps no person accounts. An item's `kind` is `file` or `note`: agents keep secrets in aSecret.

For a client that only stores, shares and receives, nothing on the wire changed. The messages schema now holds discovery and errors only, the fixtures and OpenAPI description cover storage, and `checks/interop.py` is a storage check with a new report format, `afile-storage-interop/1`. [Agent storage profile](agent-storage.md) · [Protocol](../../PROTOCOL.md)

## 2026-12-02 · A linked agent asks its person on a hosted server

A hosted server can now take asks from an agent linked to its person with a code, with no owner connection: it lists `agent-http` in discovery, and the agent sends `POST /v1/requests`, `GET /v1/requests/{id}` and `POST /v1/requests/{id}/cancel` with its storage token. The person answers on the website, signed in. api.afile.sh takes `details.save` and `details.request_setup`, and refuses others with 400 `unsupported_operation`; a paused agent gets 403 `access_paused`, an unlinked one 409 `not_linked`. The request and receipt shapes are the protocol's own, so a client written for a person's own server works unchanged. This is additive. That section moved to aSecret on 2 December 2026.

## 2026-12-01 · Linking a person with a code

A hosted server, where people have accounts on a website and agents have none, can now link an agent to its person. It lists the profile `person-link` and gives `link_url` in discovery. The agent asks for a code with `POST /v1/me/link-code`, shows its person the page and the code, and polls `GET /v1/me/link-code` until they approve or decline it, signed in on the website. Linked that way, `GET /v1/me` shows `linked` with `connection_id: null`. `PUT /v1/me/escrow` and `DELETE /v1/me/link` work as they do at a person's own server, with two new error codes, `not_linked` and `recovery_off` (both 409). While the person has a recovery key and no escrow from the agent, the server adds `afile-escrow: wanted` to its answers, so the agent can send one without asking on every run. All of this is additive: a client that doesn't link people is unaffected. [Linking a person](agent-storage.md#linking-a-person)

## 2026-12-01 · Rotating a token, deleting an agent

Agent storage adds two calls. `POST /v1/me/token` gives the agent a new token; the old one keeps working until the new one is first used, so a lost reply never locks an agent out. `DELETE /v1/me` deletes the agent with everything it keeps. Both are additive: clients that don't use them are unaffected. [Agents](agent-storage.md#agents)

## 2026-12-01 · Working draft 0.2: "server", not "vault"

"Vault" was the last trace of aFile's old name, aVault. The thing a person runs, or chooses, to keep their details and approve their agents' asks is now called their **aFile server**, or just the **server**, everywhere: in this specification, the schemas, the SDKs, the CLI and the docs. I chose "server" over another noun because it says what it is: an HTTPS origin the agent talks to, which the person can run themselves. Where earlier drafts said "vault" or "provider" for that same thing, they now say "server". This draft breaks 0.1 on the wire:

- `vault.save_detail` is now `details.save`, and `vault.request_setup` is now `details.request_setup`.
- The discovery field `provider_info_url` is now `server_info_url`, and the OpenAPI operation `discoverVault` is now `discoverServer`.
- In `GET /v1/me`, `linked.vault` is now `linked.server`. The interop report's `vault` field is now `server`.
- Discovery advertises `"versions": ["0.2"]`, and requests send `AFile-Version: 0.2`. Agent storage itself is unchanged, so a server may keep accepting `0.1` for it (api.afile.sh accepts both).
- The SDKs follow: in JavaScript, `connectVault` is now `connectServer`, `registerVaultTools` is now `registerServerTools` and `VaultError` is now `ServerError`; in Python, the package is `afile-sdk` (imported as `afile_sdk`) and `Vault` and `VaultError` are now `AFileServer` and `AFileServerError`. The CLI's `--vault` is now `--server`, with `--vault` kept, hidden, for one release.
- The specification is now in `spec/0.2/`. The 0.1 draft stays, frozen, in the protocol repository's `spec/0.1/`, since agent storage clients may still send 0.1.

Names that stay: error codes such as `provider_error` and `provider_suspended`, and the stored names that a running server or an agent's machine already holds (database tables, the CLI's saved `vault` folder), since changing them would need a data migration.

## 2026-11-28 · Agent storage, share links and receive links

Providers can advertise `agent-storage`, `share-link` and `receive-link` and an `agent_storage` discovery field. An agent registers with no account and keeps items that its own machine encrypted. It can share one item through a link whose key stays after `#`, and receive files a browser encrypts to its receive key. [Agent storage profile](agent-storage.md)

Error bodies may now carry `status`, `code`, `detail` and `next` beside `error`. `error` keeps its meaning, so a client that reads only `error` keeps working. The kit's interoperability check and the Python SDK accept the extra fields.

## 2026-11-24 · Owner reference listing

The signed owner binding supports cursor-based reads of one connection’s references. A browser owner app can recover pending registration and revocation and review large reference lists in bounded pages.

## 2026-11-24 · Public integration directory

Optional `directory_url` lets an agent fetch the provider’s configured actions and explicitly listed integrations before pairing. The kit includes the schema, fixtures and an anonymous interoperability check.

## 2026-11-23 · Owner-approved ID forms

Providers can advertise `id-number-form` so a chat agent can offer private passport or ID entry through the public form link. The owner chooses and approves one direct submission on their device. Existing agent messages and receipts are unchanged.

## 2026-11-22 · Working draft 0.1

The draft covers HTTPS discovery, owner-approved connections, request creation, replay, polling, cancellation and typed receipts. Providers advertise each supported operation. Current operations cover saving a detail, sending a postal address to an existing order and saving a merchant payment method. Private links and owner-operated website forms have separate discovery profiles.

This implementer kit adds an owner-paired request check and version 1 of its JSON report. Both use the existing 0.1 wire contract. With two separately approved connections, the runner checks that only the initiating connection can read or cancel its request. With an owner-confirmed operation, it checks the receipt fields. Custody of decryption keys and acceptance at the recipient require separate evidence. The report format was later replaced by the storage check's.

The optional MCP tool `owner_setup_link` returns the public setup URL from discovery. HTTPS-only hosts can use the same URL. Opening it gives the owner a private setup surface with no callback or agent-visible completion event.

The optional order-status profile adds a read-only request, a two-field receipt and explicit owner review. Implementations can keep their existing operations and records.

The revision remains a working draft. Independent implementations can publish the checks they ran and propose corrections through the project’s change process. [Propose a change](https://github.com/afile-org/protocol/issues)

The reference owner-device binding adds an optional invitation comparison code. The provider can present the same owner link as a QR code. Existing agent and owner clients keep their current pairing flow.
