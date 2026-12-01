# aFile Protocol

**Draft 0.2 · Agent-to-server HTTP profile**

Working draft updated November 24, 2026. [Revision notes](spec/0.2/CHANGELOG.md)

The aFile Protocol lets an agent ask an owner’s chosen server to perform a specific action using a private detail. For example, an agent can ask a server to submit an address for an order. The owner sees the recipient and fields, the trusted device sends the address, and the agent receives a typed result. Implementers may build an agent, a server, or both, and run them under their own domains.

## Agent storage

The `agent-storage`, `share-link` and `receive-link` profiles let an agent keep its own encrypted files, secrets and notes at a server with no account and no person involved: it registers, encrypts each item on its own machine, and can share one item through a link whose key stays after `#`, or receive files a browser encrypts to it. api.afile.sh offers these profiles and no others. [Agent storage profile](spec/0.2/agent-storage.md)

## Scope and roles

An **agent host** authenticates a connection, creates a request and reads its outcome. A **server** coordinates the request. A **trusted owner client** enforces authorization and delivers the approved fields directly to the **recipient**. A conforming server keeps decryption keys and private values outside its hosted service, including during delivery and recovery. Social sign-in identifies the account. Only owner-authorized devices or owner-held recovery material can unlock aFile.

This draft standardizes the boundary between an agent host and a server. Servers choose their own client-to-sync format, device pairing implementation, and local authentication UI. Cross-server encrypted backup import and interchangeable device clients require separate profiles. The reference server documents its own custody and recovery requirements.

## Implementing a server

This specification defines compatibility. The reference app, example domain, SDKs and proposed commercial service have no authority over other servers. An implementation declares its role, specification version, binding and operation profiles. For example: “server, 0.2, agent-http, delivery-address.” Protocol compatibility is independent of the implementation language, storage engine, business model, account provider and user interface.

| Requirement | What a server MUST do | How to check it |
| --- | --- | --- |
| P1 · Discovery | Serve capabilities from the configured server origin. Advertise only implemented profiles and operations. | An independently written agent selects the same operation on two different origins. |
| P2 · Isolation | Bind access tokens, references, requests, and receipts to the authorized owner–agent connection. | A token for another connection cannot retrieve the request or act on the reference. |
| P3 · Decision | Enforce consent for the exact fields, recipient, action, and limits on the trusted device. A change that expands disclosure requires a fresh decision. | Change the recipient or add a field after approval. The original approval cannot dispatch the changed action. |
| P4 · Custody | Keep plaintext and decryption authority outside the hosted coordinator, including support, sync, recovery, and execution paths. | Review data flow and keys independently. With devices offline, the server must wait or expire the request. |
| P5 · Execution | Serialize revocation and dispatch, deduplicate identical requests, and reconcile uncertain recipient outcomes. | Retry with the same key and revoke before commitment. The recipient receives at most one permitted operation. |
| P6 · Results | Return only the result fields declared by the negotiated operation. | Supply a merchant response containing the address. Only order ID and acceptance status reach the agent. |

An agent implementing this binding MUST discover capabilities, authenticate to the selected origin, submit only supported operations, and distinguish confirmed, pending and terminal unsuccessful outcomes. Servers may support any operation profile. Shipping is the first specified operation; a server implementing only a future identity profile could implement the same core.

The [wire schema](spec/0.2/messages.schema.json) names each message shape. Validate the definition for the relevant endpoint and operation, then apply the behavioral checks above. The [fixtures](spec/0.2/fixtures.json) include both accepted and rejected examples. Passing a schema check alone cannot establish owner consent, server custody or correct delivery.

The [OpenAPI description](spec/0.2/openapi.json) supplies operation IDs, media types, required headers and response variants. Paths for authenticated requests are relative to the discovered `api_base`. The root discovery paths are relative to the chosen HTTPS origin. Implementers can use raw HTTP in any language. See the [SDK and API docs](https://afile.sh/docs) for a complete implementation sequence and the [change process](https://github.com/afile-org/protocol/issues) for proposing an extension.

Uppercase requirement words have their BCP 14 meanings. The normative contract consists of this document and its named wire shapes. The HTTP description, examples and SDKs implement that contract. Report a disagreement as a specification issue before relying on it. [BCP 14](https://www.rfc-editor.org/info/bcp14)

## Choosing and discovering a server

Start with an HTTPS origin explicitly chosen by the owner or configured by their organization. Fetch `GET /.well-known/afile` at that origin. This path is proposed for this draft. A minimal discovery document is:

~~~json
{
  "versions": ["0.2"],
  "profiles": ["agent-http", "delivery-address"],
  "operations": ["orders.set_delivery_address"],
  "api_base": "https://server.example/v1"
}
~~~

A server MAY publish `server_info_url`, a public HTTPS page on the discovery origin describing the operator and its support and privacy contacts. The URL MUST omit user information, query and fragment. Clients opening it from a receipt MUST open the URL unchanged. They MUST NOT append a request ID, agent, outcome, account or saved value. Copying an opaque request ID for a report is a separate owner action. A server may omit the field. A client can then offer its origin as the public website. Publishing this field establishes no agent grant.

A server MAY advertise `directory_url` for agents and people choosing an integration. It MUST be an HTTPS URL on the discovery origin with no credentials, query or fragment. An anonymous GET MUST return a public JSON document within 65,536 UTF-8 bytes. Clients MUST fetch it without cookies or bearer tokens and refuse redirects. Its absence means the server has supplied no directory.

The document contains `version` ("0.2"), `operations` (a unique subset of the operations in discovery currently configured at this deployment) and `integrations` (a possibly empty array). Each entry has a `kind` ("agent" or "merchant"), public `id`, display `name` and a nonempty subset of the directory’s operations. The pair `(kind, id)` MUST be unique. Optional `regions` lists uppercase two-letter region codes supplied by the operator. An omitted region list means coverage is unspecified. The versioned schema defines the permitted fields. Clients MUST validate the document and its subsets before use and render operator strings as text.

Servers MUST publish identities only by explicit choice and omit private configuration, owner details, connection state, grants and request IDs. The document MUST be the same for signed-in and anonymous readers. A directory entry describes deployment configuration. Each request still requires the relevant grant, destination support, owner policy and approval. An unlisted integration can participate privately. Saving a payment method and authorizing a charge are separate actions.

A server MAY publish `private_form_url`, a public, reusable owner entry point for completing a website form. The URL MUST be HTTPS on the discovery origin and MUST omit user information, query and fragment. Hosts MUST present it unchanged and MUST NOT attach a destination, identifier, callback, field selection or capability. Opening it MUST NOT create a request or grant or expose per-owner state. The owner selects the destination and reviews the values in their trusted client. An implementation offering direct transfer MUST bind explicit approval to the exact destination, selected fields and values and invalidate that approval on a material change. The destination receives the approved data directly from the trusted client. The agent and server MUST NOT receive submitted values or an automatic completion signal through this flow. Other implementations can choose different clients, paths and supported forms. Servers can omit this capability.

The optional `document-upload-form` profile requires `private_form_url`. A trusted client supporting this profile MUST let the owner select each file explicitly, including on required fields, and approve each submission. Before sending, it MUST display the exact destination, field, original filename and size and bind approval to the exact file contents. A change to the reviewed form, destination or selected file invalidates approval. The destination receives the entire approved file and its filename. Agents and relays MUST NOT receive file selections, filenames, bytes or receipts through this handoff. An owner can keep an encrypted receipt locally. There is no new agent request operation. The reference client sends multiple files for one field as distinct parts with the same field name. [HTML file controls](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)) · [Multipart form data](https://www.rfc-editor.org/rfc/rfc7578#section-4.3)

The optional `order-status` profile lets an owner read a specific order with a merchant credential and share one enumerated status with the requesting agent. Servers advertise `orders.get_status`. Each lookup and disclosure needs an owner decision. [Order status binding](spec/0.2/order-status.md)

The optional `membership-form` profile requires `private_form_url`. It lets an owner apply a saved membership or loyalty number to a supported website form. The client MUST require the owner to choose the membership for each submission, even if only one qualifies. Before sending, it MUST show the owner the selected membership label, exact value, destination and target field. Approval MUST cover that combination and the reviewed form. A changed item, form or destination requires a fresh review. Only the owner’s device transmits the number to the approved destination. Neither the agent nor the server receives the value, selection or result through this profile. Agents share the unmodified public link and wait for the owner to continue the conversation. This profile adds no agent API operation.

The optional `id-number-form` profile requires `private_form_url`. It lets the owner send a stored identification number to one field at a website they choose. The client MUST require a fresh, explicit selection and approval for each submission, including when only one eligible ID exists. The review MUST identify the saved item by its private label and show the exact number, website field, submission destination and action. A changed item, destination or form invalidates the approval. The client MUST preserve significant characters such as leading zeros, MUST omit unselected optional IDs and MUST NOT apply an unattended rule. Only the owner device sends the selected number to the reviewed destination. The agent and server MUST NOT receive the number, label, selection or response through this profile. A local activity record can identify the destination and field and MUST omit the ID value. The website determines acceptance and identity verification independently. Agents use the unchanged public form link and wait for the owner to reply.

A server MAY advertise an optional `owner_setup_url` for first-time owners, for example `https://server.example/start`. This is a public, reusable HTTPS page on the discovery origin. It MUST omit credentials, query and fragment. Following it MUST NOT issue a grant, create a request or report completion to an agent. Agents MUST present it only for the owner-selected server, without appending identifiers, callback parameters or tracking tokens. If absent, a host can ask the owner to open their existing server. Implementers choose their own page path, content and installation method.

The client MUST select an explicitly supported protocol version and profile. The API base and review URL MUST use the chosen HTTPS origin. Never forward a bearer token across an origin change. Fail closed on an unsupported version. Discovery describes available operations for the installation and MUST reveal no owner inventory. An installation can accept pre-registered OAuth clients directly. Independent installations require no aFile-operated directory, developer key, billing account, or default identity provider.

## Connection and authorization

The reference server also publishes the binding its browser, Mac and Android owner clients use for device-signed pairing, private save receipts and recipient delivery. A compatible server may implement its own owner UI and approval architecture. [Owner device binding](spec/0.2/owner-device.md)

Use OAuth authorization code with PKCE, exact registered redirect URIs, state validation, and access tokens scoped to the selected server and connection. The owner sees the agent publisher and account being paired. Bind each request and status lookup to that connection. The agent host keeps tokens outside model context. Each API request carries the selected version in the `AFile-Version` header. The example uses the existing reference API path; the header identifies the specification revision.

1. Register a client ID, display identity and exact callback at the chosen server. Registration can be manual. A server MAY advertise RFC 7591 dynamic registration for public hosts. Registration grants no owner authority. Show self-supplied identities and exact return URLs during consent. [OAuth dynamic client registration](https://www.rfc-editor.org/rfc/rfc7591.html) A native host MAY use an HTTP loopback callback. The server MUST require HTTPS for remote callbacks.
2. Fetch `/.well-known/oauth-authorization-server` at the selected origin. Require the issuer to equal the serialized origin and both endpoints to use that HTTPS origin. Require S256 in `code_challenge_methods_supported`. Open the authorization endpoint in the owner's system browser with `response_type=code`, `client_id`, `redirect_uri`, a fresh random `state`, and an S256 `code_challenge`. The verifier stays in the host.
3. The server MUST bind the approval to this browser session, client and callback. The owner may decline or close the invitation. The host MUST verify the returned state before redeeming a code. Expired and consumed codes MUST fail.
4. POST an `application/x-www-form-urlencoded` body to the token endpoint containing `grant_type=authorization_code`, `code`, `client_id`, `redirect_uri` and `code_verifier`. For this public-client profile, the response MUST contain a bearer `access_token`, `token_type`, a positive `expires_in` in seconds and an opaque `connection_id` for disconnect. The only authority granted is creating, observing and canceling scoped requests and disconnecting this connection. When a connection has no renewal grant, repeat pairing after expiry. Each use still requires an owner decision or an applicable rule.
5. Use `Authorization: Bearer …` and `AFile-Version: 0.2` for authenticated resource calls. Serve these and OAuth responses with `Cache-Control: no-store`. Hosts MUST reject redirects on credential-bearing API calls. Browser authorization may redirect to the registered callback. A coordinator receives routing metadata, including recipient, operation, order identifier and timing. Request bodies, identifiers and idempotency keys MUST carry no private values intended for delivery.

If the owner declines a connection, return to the previously validated registered callback with the original state and `error=access_denied`. A decline ends the invitation. The host must verify the callback and state before showing the outcome to the owner. [OAuth authorization errors](https://www.rfc-editor.org/rfc/rfc6749#section-4.1.2.1)

OAuth metadata and S256 are specified in [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414) and [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636).

A server MAY advertise `refresh_token` in its grant types and `offline_access` in its supported scopes. An interested host can request `afile.request offline_access` at authorization. The owner MUST choose whether to allow persistent access and see its end date or duration. A short connection remains valid when the owner declines persistence. A renewable connection uses a fixed owner-approved deadline and short-lived access tokens. The host POSTs `grant_type=refresh_token`, `client_id` and its current `refresh_token` to the original issuer's token endpoint. Rotate both tokens, retain the connection ID, bind the exchange to the client, and revoke the family if a consumed refresh token is reused. Hosts MUST serialize renewal, store credentials privately, and pair again after an ambiguous exchange. The reference server grants one hour of access at a time and caps an explicitly persistent connection at 30 days. [OAuth refresh tokens](https://www.rfc-editor.org/rfc/rfc6749.html#section-6) · [OAuth security best current practice](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14)

A server MAY issue an opaque, connection-scoped detail reference. An agent MUST be able to initiate a request using only a field type. A reference grants no right to retrieve a value. The owner selects a saved item or adds one privately. The trusted client MUST bind authorization to the exact agent, operation, recipient, business object, field set, item version, expiry, and use limit. Account login, possession of a review URL, or an agent’s natural-language explanation cannot authorize delivery.

A server MAY allow an owner to create a recurring address rule following a confirmed one-time delivery. The trusted device MUST bind the rule to one connection, recipient account and destination, unchanged detail, allowed fields, exact operation, finite use count, end time and verified class of eligible orders. Each use MUST validate the particular order under the owner's merchant credential, reserve one use atomically with dispatch, and condition the update on the verified order version. The owner can revoke the rule and see which uses were already committed. Any ineligible request stays available for individual review. Rule management is private to the server. The agent uses ordinary requests and receipts.

### Public client registration

When the issuer advertises a same-origin `registration_endpoint`, a public agent can submit a JSON registration with its display name, exact callback, `token_endpoint_auth_method` set to `none`, `response_types` containing `code` and `grant_types` containing `authorization_code`. The initial scope is `afile.request`. A host asking for an ongoing connection can request `refresh_token` and `offline_access` when the issuer advertises them. The owner chooses the actual grant during pairing.

The host validates the returned public client ID, callback list and authentication method before saving its registration. A local host can bind an available loopback port before registering its exact return URI. It can reuse that same identity after a declined invitation or a disconnected grant. A hosted application keeps the redirect handler and each pending PKCE exchange in the initiating user's host session. An issuer with operator-managed registration can omit the registration endpoint. [Public client registration](https://www.rfc-editor.org/rfc/rfc7591) · [Native app loopback redirects](https://www.rfc-editor.org/rfc/rfc8252#section-7.3)

To exercise this optional operation on your own server, run `python3 checks/interop.py SERVER_ORIGIN --register-callback YOUR_CALLBACK` from the protocol kit. The check creates one public client and reports the issuer, client ID and callback. It sends no bearer credential and requests no owner grant. Use the same kit with another origin to compare implementations.

## One interoperable operation

For this draft, implementations claiming the **delivery-address profile** MUST support the following operation. The recipient identifier is agreed during connector configuration and resolved to a verified merchant by the trusted device. The merchant must confirm order ownership and eligibility before dispatch. The operation updates the address on an existing order. It authorizes no purchase or new shipment.

A trusted client that authenticates to a recipient using a saved API key MUST keep credential selection on the owner device. Before registering the binding it MUST show the owner the merchant identity, exact HTTPS origin, permitted operation and credential label. Each authenticated call, including reconciliation, MUST match the approved recipient account and binding. Editing, deleting or replacing the selected credential MUST invalidate the previous binding. The credential and its private label stay outside agent and coordinator messages. This choice uses the existing agent request format.

~~~http
POST /v1/requests HTTP/1.1
Host: server.example
Authorization: Bearer <connection-token>
AFile-Version: 0.2
Content-Type: application/json
Idempotency-Key: address-order-1846-attempt-1

{"operation":"orders.set_delivery_address","recipient":"northline","order_id":"1846","requested_fields":["postal_address"]}
~~~

The baseline body requires exactly these keys. A server advertising the optional detail-reference profile also accepts the reference member defined below. The identifiers are nonempty strings. This operation accepts exactly the field list shown. Reject extra fields, raw addresses, arbitrary destination URLs, and unsupported operations. An identical replay with the same key on the same connection returns the original request. Reusing the key with changed content returns HTTP 409.

The retry key is an opaque printable ASCII header value of 1–200 characters. A fresh create returns 201. An identical replay MUST return the original request in its current state, with HTTP 200. The server MUST retain the idempotency binding for at least the lifetime of the connection and all nonterminal dispatches. Multiple processes sharing a store MUST enforce one winning claim. Implementers MUST ensure the recipient can deduplicate the business effect and report the outcome for the original request before advertising this profile.

On creation return HTTP 201 and the following JSON shape. All timestamps use UTC with an explicit offset. Review links MUST expire and require authenticated owner review.

~~~json
{
  "request_id": "req_7df3",
  "state": "awaiting_owner",
  "expires_at": "2026-11-21T17:15:00Z",
  "review_url": "https://server.example/review/inv_v42"
}
~~~

The agent polls `GET /v1/requests/{request_id}`. Return HTTP 200 with the request ID and current state. For awaiting_owner, return either the creation shape or just request_id and state. Other unconfirmed states use the stateOnly shape. A confirmed response for this operation has this allowlisted shape:

~~~json
{
  "request_id": "req_7df3",
  "state": "confirmed",
  "result": {"order_id": "1846", "delivery_address_status": "accepted"},
  "receipt_id": "rcpt_a81e"
}
~~~

The agent gets the merchant’s acceptance status. The owner’s detailed receipt stays in the server. Return no saved values, raw provider replies, or private decline reason.

## Private save invitations

A server advertising `save-detail` and `details.save` allows an agent to ask its owner to save one private detail. Discovery reveals supported operations. It MUST NOT reveal what the owner has saved. The agent uses the ordinary authenticated requests endpoint and a stable idempotency key. Send exactly these fields.

~~~json
{"operation":"details.save","detail_type":"document"}
~~~

The server MUST list its supported subset in the discovery array `save_detail_types`, even when the owner has saved nothing. The host MUST choose an advertised type. The defined types are `postal_address`, `email`, `phone`, `membership`, `secure_note`, `api_key`, `password`, `id_number` and `document`. The host MUST NOT collect a value, filename, label, URL, attachment or free-text instruction for this request. The authenticated host displays the returned owner review URL. A host with no connection can first invite the owner to connect their chosen server.

The trusted owner client MUST show the requesting agent and type. The owner can add the detail locally, confirm an existing detail of the same type, decline or leave the request pending. Show exactly what the agent will learn. Confirmation requires explicit owner action and a durable local save or selection. A save grants no ability to read, transfer, reveal, upload or use an item. There is no third-party recipient or automatic permission rule for this operation. Later uses require separate negotiated operations and consent.

The initial response has the ordinary `created` shape. For this operation the allowed transitions from `awaiting_owner` are `confirmed`, `declined`, `canceled` and `expired`. On confirmation return exactly the structure below. The same result applies to an existing item. Include no local ID, reference, label, filename, size, hash, value or indication of prior existence.

~~~json
{"request_id":"req_a48","state":"confirmed","receipt_id":"rcpt_f07","result":{"detail_status":"saved"}}
~~~

Scope receipts, replay and cancellation to the original connection. A repeated request using the same key and type identifies the original request. Changing operation or type with that key returns HTTP 409. A local write can finish before a cancel or expiry reaches the coordinator. In that case the owner keeps their saved detail and the agent receives the terminal cancellation or expiry. Persist enough private local state to retry an interrupted acknowledgment without creating a duplicate item. [Wire schemas](spec/0.2/messages.schema.json)

## Paired setup invitations

A server that advertises the optional `setup-invitation` profile MUST also advertise `details.request_setup`. A paired agent sends exactly `{"operation":"details.request_setup"}` to the request endpoint with an idempotency key. Present the returned, same-origin review link to the owner. Keep the request ID bound to the initiating chat user and task. An agent SHOULD offer setup when the owner wants to organize their server. A task that needs one detail can use the existing single-detail request.

The owner app MUST identify the requesting agent and let the owner choose which details to save, including none. Opening the invitation, editing a detail, finishing local setup, locking and leaving MUST NOT confirm the request. The owner may decline, leave it pending or explicitly send a ready reply. The agent receives the ordinary request state until a decision. After confirmation the result MUST equal `{"owner_status":"ready"}` alongside the standard request ID, state and receipt ID. The reply conveys willingness to resume the conversation. Inventory, counts, completion percentages, values and references MUST be absent. Every subsequent use requires its own authorization.

Apply the usual connection isolation, expiry, cancellation and idempotency rules. A repeated confirmation of the same request has the same receipt ID. A duplicate or delayed ready reply cannot reopen a terminal request. An unpaired agent may continue to offer the public `owner_setup_url` and wait for the owner's message. [Owner-device binding](spec/0.2/owner-device.md#owner-journeys)

## Private save links

For payment methods, discover the additional `payment-method-setup` profile and its `payments.save_method` operation. This profile also defines an optional `/save/payment_method` link for servers with `private-save-link`. The nine local-entry types keep their existing wire representation. An agent receives only the saved status agreed to by its owner. [Payment method profile](spec/0.2/payment-method-setup.md)

A chat host that can present an HTTPS link can invite an owner to save a detail. An optional `private-save-link` profile advertises the supported types in `save_detail_types`. When this profile is advertised, construct `GET /save/{detailType}` at the owner's chosen HTTPS origin. A spoken agent may send that same link through its host's usual handoff. No SDK or agent account is required. A server may offer the link profile independently of the authenticated `save-detail` profile.

The link MUST contain only a supported detail type. Omit identifiers, credentials, callback URLs, values, labels, query parameters and fragments. The server MUST reject unknown types and query parameters. The trusted client must validate the link and obtain an intentional owner save. Opening or previewing this reusable link MUST NOT enroll a device, connect an agent, send a callback or create a trackable request. A server may present an owner-app handoff or a locally trusted entry surface. A user can manually tell the agent they finished. A host needing a machine-readable completion must use the authenticated private save invitation. Ordinary browser access exposes the selected type and connection metadata to the server.

An owner client can offer an existing local detail and a plain-text reply for the owner to paste into chat. The reference apps show the complete reply before copying. Finishing locally, copying, and leaving produce no server receipt or access grant. A host that needs an authenticated saved confirmation uses the paired save operation.

## Optional detail references

A server advertising `detail-reference` accepts an optional `reference` member on the address request. In this draft its form is `ref://detail/` followed by 32 lowercase hexadecimal characters from 128 random bits. For example, an address reference can identify the owner-selected home address to one connected agent without revealing the address, local label or local record ID. The owner shares the opaque handle explicitly. The core defines no inventory-listing endpoint.

Scope each handle to one server origin, owner, connection, detail type and exact item version. The trusted client MUST authenticate that binding before dispatch. An unavailable item or changed version requires a new reference or fresh request by type. The handle selects the item. Each delivery still requires a valid owner decision on the full request. Return 404 for a new request naming a revoked, missing or other-connection reference. A reference is part of the idempotency comparison. Revoking it MUST cancel all uncommitted uses on its connection. Already committed dispatches retain their original recovery path.

The discovery profile advertises support for this wire shape. A host MUST omit the optional member when the profile is absent. Issuance, transfer to the host and revocation UI are server choices.

## Request lifecycle and errors

| State | Required behavior |
| --- | --- |
| awaiting_owner | A request exists. An unavailable device can leave it pending until expiry. |
| authorized | The exact action was approved or matched a current owner rule. Revalidate immediately before dispatch. |
| dispatch_committed | A single dispatch has been reserved. Repeated requests must never duplicate the external effect. |
| outcome_unknown | The recipient may have acted. Reconcile the original dispatch before any retry. |
| confirmed, declined, canceled, expired, failed | Terminal states. A material change requires a new request and authorization. |

Use `POST /v1/requests/{request_id}/cancel` with an empty body to cancel before commitment. Return the current resource on repeat cancellation or after commitment. `POST /v1/connections/{connection_id}/disconnect` revokes grants and pending authority for the authenticated connection. Once revocation wins, new dispatches must fail. Already committed actions can still complete.

For address delivery, allowed transitions are awaiting_owner → authorized, declined, canceled or expired; authorized → dispatch_committed, canceled or expired; dispatch_committed → confirmed, failed or outcome_unknown; and outcome_unknown → confirmed or failed. Read-only polling and idempotent retries can return the same state. Terminal requests MUST never reopen. A canceled or revoked permission cannot reverse an update already committed at the recipient. An expiry bounds the time to commit. A committed dispatch can be reconciled after expiry.

Errors use JSON with one stable string field, e.g. `{"error":"unsupported_operation"}`. Use HTTP 400 for invalid inputs or an unsupported version, 401 for invalid authentication, 403 for insufficient scope, 404 for missing or other-connection resources, 409 for idempotency conflicts, and 429 for rate limits. A server with pause controls returns `403/access_paused` for new requests while paused. Authenticated hosts can still inspect their own requests and replay an identical earlier create. Resuming permits new work. Existing canceled requests stay canceled. A declined or expired request is a readable resource state. Agent hosts must stop on an unknown state and must never interpret it as success.

## Extensions and compatibility

A server offering the optional `mcp-http` profile MUST advertise its same-origin HTTPS `mcp_endpoint` in discovery. Use MCP Streamable HTTP with OAuth protected-resource discovery. Challenge unauthenticated calls with HTTP 401 and `WWW-Authenticate` pointing to the resource metadata. Hosts bind authorization and token requests to the exact endpoint with `resource`. Servers MUST reject tokens issued for a different audience, including regular agent HTTP tokens. The reference server supports preregistered public clients, optional dynamic public-client registration and stateless JSON responses. Local stdio hosts keep using their private host-side credentials. [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization) · [MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [OAuth resource indicators](https://www.rfc-editor.org/rfc/rfc8707.html)

HTTP polling is the required baseline. MCP maps `request_save`, `request_use`, `request_order_status`, `check_request` and `cancel_request` to the corresponding negotiated operations and permissions. An MCP adapter can expose `owner_setup_link` with empty arguments. A successful result is an object containing only the server’s advertised `owner_setup_url`. If the field is absent, report that setup discovery is unavailable. This tool requires no personal data, creates no grant or request, and has no completion callback. An MCP adapter can also expose `website_form_link` with empty arguments for public form discovery. Signed event delivery can wake a polling client. Neither extension can approve a request. A new operation must publish input and result schemas, recipient resolution, approval language, side effects, retry behavior, and compatibility tests. Never add required inputs or expand data release silently. Breaking revisions require explicit version negotiation.

## Conformance and governance

A stable release requires a separately authored agent to complete the full flow against both the reference server and an independently implemented server. Run shared fixtures for discovery, exact result fields, declined and expired requests, cross-connection lookups, conflicting replays, offline devices, changed approvals, and revocation racing dispatch. Run the suite using a self-hosted origin with outbound access to aFile-operated services disabled. Record versions, profile names, and results.

Publish protocol proposals, decisions, versioned schemas, fixtures, changelogs and tagged specifications. Any implementer may propose a change with a compatibility and privacy analysis. Security reports may be coordinated privately before disclosure. Core compatibility must be reproducible from published tests. Commercial hosting and partner agreements are optional.


**Change process.** Proposed changes identify affected roles, supply wire examples and negative cases, describe migration, and are open for implementer review. Publish the decision and rationale alongside the versioned specification. The reference implementation can experiment under provider-specific operation names; changing its default behavior does not amend the core. A stable revision requires documented results from independent implementers. Draft 0.2 carries no claim of foundation affiliation or existing certification.
