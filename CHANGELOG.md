# Changelog

## v0.3.0 (2 December 2026): files and notes; the person side moved to aSecret

aFile's protocol is agent storage now: discovery, `agent-storage`, `share-link`, `receive-link`, and `person-link` (link codes and escrow, for recovery) on a hosted server. Owner connections, requests and receipts, owner devices, device sync, payment methods, order status and the forms and directory profiles moved to the aSecret Protocol, in [asecret-org/protocol](https://github.com/asecret-org/protocol). The wire version stays 0.2: nothing changed for a client that stores, shares and receives.

- Removed from `spec/0.2/`: `device-sync.md`, `owner-device.md`, `order-status.md`, `payment-method-setup.md`, `owner-receipt.schema.json` and `device-recovery-vector.json`, and `checks/recovery-vector.py`.
- `messages.schema.json` holds discovery and errors; `fixtures.json` and `openapi.json` cover storage. `POST /v1/me/link` with an owner connection's access token is gone.
- `checks/interop.py` is a storage check, with the report format `afile-storage-interop/1`.
- An item's `kind` is `file` or `note`. Agents keep secrets in aSecret.

Full notes: [spec/0.2/CHANGELOG.md](spec/0.2/CHANGELOG.md).

## v0.2.0 (1 December 2026): "server", not "vault"

Working draft 0.2. A person's own aFile server is called a **server** everywhere, not a "vault" (the last trace of aFile's old name, aVault) or a "provider". It breaks 0.1 on the wire:

- `vault.save_detail` is now `details.save`, and `vault.request_setup` is now `details.request_setup`.
- The discovery field `provider_info_url` is now `server_info_url`; the OpenAPI operation `discoverVault` is now `discoverServer`.
- `GET /v1/me` returns `linked.server` instead of `linked.vault`; the interop report's `vault` field is now `server`.
- Discovery advertises `"versions": ["0.2"]`, and requests send `AFile-Version: 0.2`. Agent storage is unchanged, so a server may keep accepting 0.1 for it; api.afile.sh accepts both.
- The specification moved to `spec/0.2/`. `spec/0.1/` stays, frozen.
- Error codes such as `provider_error` keep their names.

Also new here: this changelog, `npm run check`, `checks/recovery-vector.py` (gone in v0.3.0), and the MIT License (it replaces Apache 2.0 for the code and CC BY 4.0 for the text). Full notes: [spec/0.2/CHANGELOG.md](spec/0.2/CHANGELOG.md).

## 0.1 (22–28 November 2026)

Working draft 0.1: discovery, owner-approved connections, requests and receipts, then agent storage, share links and receive links. Notes: [spec/0.1/CHANGELOG.md](spec/0.1/CHANGELOG.md).
