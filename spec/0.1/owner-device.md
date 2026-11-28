# Owner device binding

The reference HTTPS provider accepts signed decisions from an installed owner client. The Mac and Android clients implement this binding. The agent protocol also works with vaults that have their own owner authentication and approval system.

## Device identity

Generate one Ed25519 signing key per vault provider origin inside the trusted owner client. Encrypt the private key with the local vault key. The public key is the DER-encoded SubjectPublicKeyInfo for Ed25519. The reference provider identifies the owner by the base64url-encoded SHA-256 digest of that DER. Signing into a browser account and linking that account to a device are separate operations. Importing saved details into another device does not transfer signing authority.

## Signed POST

The device sends JSON to a known path on the selected HTTPS origin. Disable redirects. Generate a fresh random nonce for every network attempt, even when retrying the same logical decision. The envelope has five fields.

| Field | Encoding |
| --- | --- |
| `payload` | Operation-specific JSON object |
| `issued_at` | Integer Unix time in milliseconds |
| `nonce` | 32–64 unpadded base64url characters, generated from secure random bytes |
| `public_key` | DER SubjectPublicKeyInfo, unpadded base64url |
| `signature` | 64-byte Ed25519 signature, unpadded base64url |

Sign the UTF-8 encoding of the following array using the compact serialization produced by JavaScript `JSON.stringify`. Use the same ordering of object members in the signed payload and in the envelope. Slashes stay unescaped. All fields in the example payload are literal protocol identifiers.

~~~json
["avault-owner-1","https://vault.example","/owner/request",1800000000000,"YWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWE",{"request_id":"req_example"}]
~~~

Verify the actual origin and path in the transcript, the key type, the signature and the device's current authority. Permit at most 60 seconds of clock skew. Reject duplicate nonces for that signing identity throughout the acceptance window. The reference server retains accepted nonces for 121 seconds.

## Return to the initiating assistant

The reference provider gives each browser invitation a separate short-lived, Secure, HttpOnly, host-only cookie. The browser can reopen its invitation for five minutes. A copy of the public owner-app link opens the device review. Only the initiating browser can retrieve its waiting or approved state and make the final return. Overlapping assistants keep separate approvals, redirects, PKCE challenges and OAuth state.

After the device signs its approval, an explicit browser decision returns the code to the registered callback. The owner may also decline, including after device approval and before code issuance. A decline consumes that invitation and returns the original state and `error=access_denied`. The reference provider records consumption in its restore journal when configured. Expired and consumed invitations require a new request from the assistant. These browser controls are implementation details of the reference provider. [OAuth authorization errors](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.2.1)

## Owner journeys

The reference provider optionally includes `invitation_code` in a successful signed `/owner/pair/info` response. The originating browser and owner client can use it to distinguish two pending invitations for the same assistant. Compute the SHA-256 digest of the UTF-8 string `avault-pairing-display/1`, a single LF and the canonical HTTPS owner pairing URL (`{origin}/pair/{pair_id}`). Format the first four digest bytes as eight uppercase hexadecimal digits with one space after the fourth digit. When this field is present, the reference clients compare it with the locally derived value and display it alongside the registered return address. The code conveys no authority. Clients of earlier providers can complete the normal signed decision without this optional field.

A provider that offers a scannable handoff encodes the owner-facing HTTPS invitation, for example `{origin}/pair/{pair_id}`. The initiating browser keeps its own continuation, state and callback. Scanning an invitation opens an owner screen. A return to the agent still requires the original browser and the existing consent and PKCE checks.

For a reproducible example, `https://vault.example/pair/A7sj2` produces `6F05 6F07`.

| Operation | Owner calls and effects |
| --- | --- |
| Open a chat link | Validate the exact HTTPS origin and `/save/{type}` path. A local save requires no request to the provider. The owner can finish without sending anything to an agent. |
| Connect an assistant | POST `{"pair_id":"…"}` to `/owner/pair/info`. Show the origin, assistant, registered return URI, self-registration status and requested duration. An affirmative choice can POST the same ID to `/owner/pair/approve`, with `persistent:true` only for a supported renewable connection the owner approved. Finish OAuth from the initiating browser with its original cookie and verifier. |
| Link a browser account | POST the invitation code as `invite` to `/owner/account/info`. Show the account fingerprint and provider. After comparison and consent, POST `invite` to `/owner/account/link`. |
| Review a private save | POST `request_id` to `/owner/request`. Verify the returned ID, operation, type, state, connection and expiry. After owner consent, atomically persist the selected item or checked revision and a local pending acknowledgment. POST exactly `request_id` to `/owner/save/confirm`. On an interrupted acknowledgment repeat the original request ID with a fresh signature. |
| Decline a request | POST `{"request_id":"…","allow":false}` to `/owner/decision`. Honor the stored terminal state. |
| Connect a saved merchant credential | In the owner UI, bind the provider origin, merchant identifier, exact merchant HTTPS origin and encrypted API key revision to the existing-order connector. Display the permitted order checks, address updates and status checks. Keep the credential binding and its label local to the device. The merchant receives the bearer header. The provider and agent receive the ordinary request and receipt. |
| Send a postal address once | Independently check the order with the previously configured merchant account. Show the assistant, merchant origin, order and exact five fields. Recheck the request, detail revision and local merchant binding after approval. Persist the dispatch journal before sending `allow:true` to `/owner/decision`. Claim the dispatch with a fresh private `claim` at `/owner/claim`. Only then send the address directly to the merchant with the original request ID as its idempotency key. |
| Resolve a delivery | Use `/owner/finish` with the request ID, original claim and `confirmed`, `failed` or `outcome_unknown`. After an uncertain write, query the original merchant delivery ID. A missing status is ambiguous. The device must never send a second address update automatically to resolve ambiguity. |
| Manage access | Use `/owner/inbox`, `/owner/activity` and `/owner/connections` for the authenticated device identity. Scope a disconnect to the selected `connection_id` at `/owner/disconnect`. |

For `vault.request_setup`, the signed `/owner/request` response identifies the requesting assistant and omits order, recipient and detail type. Local setup is optional. Show the assistant and provider before sending a ready reply. The signed `POST /owner/setup/ready` payload contains only `request_id`. The provider checks ownership, operation, current request state and connection access before atomically recording the reply. Retry with the same request ID after uncertain delivery. To decline use the ordinary negative owner decision. Show the exact ready reply in the owner receipt. [Paired setup contract](../../PROTOCOL.md#paired-setup-invitations)

An operator may suspend one registered assistant across owners. The reference provider exposes this decision on the owner's signed `/owner/connections` list through the optional numeric `provider_suspended` field (1 while suspended, otherwise 0). A client can show **Suspended by provider** for that assistant. Resuming allows fresh, owner-approved pairings. Existing disconnected grants remain revoked. The operator control is local to the deployment.

## Owner history and receipts

Validate the receipt object using the draft schema. Keep the agent message schema beside it for relative references. Then verify that the outer and inner request IDs identify the request you opened, that the last timeline state agrees with the agent response, and that a confirmed order matches the reviewed order. A pending response must point back to the review URL on this provider. [Owner receipt schema](owner-receipt.schema.json) · [Agent message schema](messages.schema.json)

The optional history binding uses the same signed, origin-bound POST envelope as owner review. It is available to the owner identity for the original connection, including after the assistant disconnects. A provider with another owner interface can implement its own history representation.

A provider supporting this binding includes `receipt_available: true` on `/owner/request` so clients can open a receipt directly from its review link. Send an empty payload to `/owner/history`. The reply contains `requests` ordered by creation, newest first, and `next`, an exclusive integer cursor or JSON null at the end. For the following page send `{"before":123}`, replacing 123 with the returned cursor. An optional `state` matches the current protocol state exactly. Keep the same filter when paging. Each row contains `sequence` and `at` for the first event, `request_id`, current `state`, `agent`, `agent_label`, `save_type`, `recipient`, `order_id`, and a nullable `rule_id`. A save carries its type and empty order and recipient strings. An address use carries the recipient and order and a null save type. A state change keeps the request at its original position, although it can change which filters match. The reference provider returns up to 24 rows per page.

Send `{"request_id":"…"}` to `/owner/receipt`. The reply contains the ID, agent ID, agent label, operation, a chronological `timeline` of `{state, at}` pairs, and `agent_view`. Times are Unix milliseconds. The last event and agent view describe the same snapshot. An address receipt includes `recipient` and `order_id`. A private save includes `detail_type`. A rule-authorized use includes `rule_id`. The `agent_view` object has the same shape and content as the agent status resource at that moment. It describes what a permitted client could retrieve. The separate `agent_access` field is `active`, `renewal_needed`, `disconnected`, or `expired`. It describes the original connection at the time of inspection. The owner can inspect a past response after the assistant loses access. Evidence of agent polling is outside this binding. Return HTTP 404 for a missing request or a request owned by another identity.

Private review details belong in encrypted device storage. Bind them to the provider, request and reviewed item before the device submits the decision. A client can attach a historical label, merchant origin and approved field names to the owner screen. Reveal address values only from the exact reviewed revision on explicit owner action. An older record with missing local facts can still display the provider timeline. Keep labels, values, references, local item IDs, merchant credentials and dispatch claims out of both history replies.

## Optional bounded address delivery rules

A trusted owner device can offer a recurring rule after a confirmed one-time address delivery on that device. Show the assistant, private address label, merchant destination, use limit and end time before registering. Record the provider, original request, connection, agent, exact detail revision, merchant origin and credential revision in encrypted local storage. A rule authorizes only the postal address update for qualifying existing orders.

| Signed endpoint | Request and response |
| --- | --- |
| `/owner/rules/create` | Send `rule_id` (a new UUID), `seed` (the confirmed one-time request ID), `max_uses` (a positive integer) and `expires` (Unix milliseconds). The reference provider bounds expiry to 30 days and the connection end. A successful reply echoes `rule_id`. Persist the ID before the first attempt and use the same fields on retry. |
| `/owner/rules/inbox` | Send `after` as an empty string for the first page or the previous cursor. The reply gives up to 12 `requests`, each containing `request_id` and `rule_id`. A null `next` ends the scan. Include requests created after the rule was registered. The provider checks this boundary again when reserving a use. Poll providers for which the device has an active local rule. |
| `/owner/rules/claim` | Send `request_id`, `rule_id` and a private random 32-byte unpadded base64url `claim`. The provider atomically reserves a use and commits dispatch. A successful reply has `accepted: true`. An exact repeat of the committed claim returns the same acceptance. A refusal has `accepted: false` and the current request state. |
| `/owner/rules/status` | Send `ids` with up to 100 rule IDs. The `rules` array contains retained owner-scoped entries with `id`, `used`, `revoked`, `disconnected`, `paused` and `connection_expires`. The provider counts reserved uses. |
| `/owner/rules/revoke` | Disable the local grant first. Send the original `rule_id` until the provider confirms `revoked: true`. The reply also includes counts by request state. A revocation can reach the provider before registration and prevents that ID from registering later. |

For every inbox entry, obtain the actual signed-owner request and check the full local scope. Verify with the bound merchant credential that the order belongs to this account, has `order_status: "confirmed"`, is address-editable, supports conditional delivery, and supplies a strong ETag. After the provider accepts the claim, validate the local permission again and consume a local use in the same durable transaction as the send marker. Submit only the approved address using the original request ID for idempotency and the verified ETag in `If-Match`. An uncertain result is reconciled through the original merchant delivery ID. Other uses, including sharing an identification number or configuring a payment method, need their own owner decision. [Agent authorization and receipts](../../PROTOCOL.md)

## Reference and access controls

To create an address reference, generate a cryptographically random 16-byte identifier and encode it as 32 lowercase hex digits after `ref://detail/`. On the device, bind it to the provider origin, one connection, the selected private item and its exact revision. Persist the pending binding before sending `connection_id` and `reference` to `/owner/refs/register`. The phone enables sharing after acknowledgment. A retry uses the same handle with a fresh signed envelope. The provider can keep its registration table free of addresses, private labels and local item IDs.

On an owner-approved revocation, disable the binding locally before sending the same identifiers to `/owner/refs/revoke`. The reference provider accepts an optional `retire_unregistered: true` on this call. This records a permanent revocation for an as-yet unseen handle on this connection and prevents a delayed registration from activating it. Registrations on other connections remain isolated. Both mutation endpoints accept `single_result: true` to bound the reply to this handle. Their response is `{"references":[{"reference":"…","revoked":0}]}` after registration, with `revoked: 1` after revocation. Use `/owner/refs` with the connection ID to request the full list. The reference provider also returns the assistant label on this listing. For bounded reads, send an integer `limit` from 1 to 200. The reference provider returns entries in ascending handle order and a `next_reference` cursor, or null on the final page. Pass the cursor as `after_reference` with the same connection on the next call. Providers with the older unpaged binding may return the full list and omit the cursor. A listing identifies registered handles. Only the trusted client’s private binding identifies an address. A client may use the listing to index older local bindings. A stale listing must never re-enable a binding revoked on the device.

The device checks the binding when opening the review and again before sending the fields. Deletion followed by an import of the same private item ID and version must invalidate its previous binding. Revocation cancels requests that are waiting for approval or authorized but uncommitted. Once a delivery has been committed, consult its original receipt and merchant status.

Use `/owner/access/pause` and `/owner/access/resume` with `connection_id` to control one assistant. An empty payload applies the control to the owner at this provider. Verify the returned `paused` boolean and `canceled` count. A provider-wide resume retains individual pauses. Canceled requests stay canceled.

An agent can receive the action result and an opaque receipt. The provider can observe connection identity, request type, state and timing. The local private entry, merchant credential, payment alias, private document and exported archive passphrase stay outside those messages. A selected merchant receives the fields the owner explicitly approved. [Agent protocol](../../PROTOCOL.md) · [Payment method setup](payment-method-setup.md) · [Reference merchant connector](../../RUNNING.md#merchant-connector-contract)

## Optional browser notification binding

Providers that want to support browser request alerts in the reference owner clients can serve a public enrollment page at `/alerts/` and a public handoff at `/inbox`. The inbox handoff opens the provider-scoped inbox in the owner app. A browser alert carries a generic wake message and grants no authority to approve a request. The owner makes the decision inside the unlocked app. Browser permission and owner consent are separate steps.

The enrollment page shows a fingerprint and an invitation at `/alert-invite/{id}`, where `id` is 32 random bytes encoded as unpadded base64url. The fingerprint is 24 lowercase hex digits displayed in six groups of four separated by single spaces. It binds the invitation, provider and browser subscription. The reference implementation computes it as the first 24 hex digits of SHA-256 over the UTF-8 compact JSON array `["avault-browser-alerts/1", origin, id, endpointHash]`. Here `endpointHash` is unpadded base64url SHA-256 of the subscription endpoint string. Clients compare the displayed fingerprints. Only the provider and browser need the actual subscription endpoint.

| Signed device POST | Payload | Successful response |
| --- | --- | --- |
| `/owner/alerts/info` | `{"id":"…"}` | `{"fingerprint":"…","expires":1800000000000}` for a pending invitation. Expiry is Unix time in milliseconds. |
| `/owner/alerts/approve` | `{"id":"…","fingerprint":"…"}` | `{"state":"active"}` after the owner confirms the match. Repeating approval for the same owner and fingerprint is idempotent. |
| `/owner/alerts/settings` | `{}` | `{"browsers":[{"id":"…","fingerprint":"…"}],"agents":[{"id":"…","label":"…","muted":false}]}` scoped to the signed device identity. |
| `/owner/alerts/mute` | `{"client":"…","muted":true}` | `{"ok":true}`. Use the assistant’s client ID from settings. A mute applies to that assistant’s alerts for the owner. |
| `/owner/alerts/remove` | `{"id":"…"}` | `{"ok":true}`. An owner can end delivery to their browser. Repeating removal has the same result. |

The reference provider returns HTTP 410 for an ended invitation, 409 for a changed fingerprint and 404 when this optional service is disabled. It starts sending only after fresh owner consent, applies quiet hours and mutes, and keeps opt-outs effective across restores. The delivery channel and browser management UI are provider choices. Compatible agents continue to use the request and status APIs independently of notification delivery.
