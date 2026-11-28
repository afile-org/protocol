# Payment method setup

Draft 0.1 defines a way for a personal agent to ask an owner to save a payment method privately. A calendar assistant and a travel assistant can both use it. Each receives a confirmation only for its own invitation.

## Agent and provider contract

The provider declares `payment-method-setup` in discovery and `payments.save_method` in `operations`. A connected agent POSTs the object below to the discovered requests endpoint with its existing agent token, version header and idempotency key. Additional properties MUST be rejected. In particular, an agent cannot choose a merchant, send a processor URL, name a customer, supply card details or specify an amount.

~~~json
{"operation":"payments.save_method"}
~~~

Creation, replay, cancellation, expiry and connection isolation follow the private save invitation lifecycle. The provider MUST return an owner review URL for a new request. A trusted owner client can select an existing saved method or complete private enrollment with a merchant the owner chooses. Card entry belongs on a processor-controlled surface outside the agent. Only after that step can the owner authorize the saved confirmation. A canceled, declined or expired request receives only its final state and request ID. A confirmed request has exactly the following shape.

~~~json
{"request_id":"req_example","state":"confirmed","receipt_id":"rcpt_example","result":{"detail_status":"saved"}}
~~~

The receipt MUST omit the merchant, processor, card brand, last four, expiry, tokens, alias and existing-item status. This operation confers no purchase, billing, verification, refund or delegation authority. Persist a verified method independently of the notification and retry lost acknowledgments without another enrollment. Disconnect and expiry apply to pending agent requests. They cannot undo a completed merchant enrollment.

If the vault also supports `private-save-link`, a chat assistant can present `/save/payment_method` on the owner's vault origin. Opening that URL creates no request, embeds no merchant and returns no completion. Existing `save_detail_types` describe the separate private entry operation. Implementations can support the payment profile with any processor that meets its guarantees. [Base protocol](../../PROTOCOL.md) · [Message schema](messages.schema.json)

## Reference merchant binding

The reference adapter replaces a customer’s earlier unclaimed invitation when the merchant issues a fresh one. Sessions already claimed retain their individual device bindings. If a customer reports an exposed link, the merchant should also check for an already-open Checkout Session in its processor account and expire it if needed.

Hosted entry requires a browser controlled by the owner. An assistant or extension with access to the browser's screen, keystrokes or page contents can observe entry there. Keep these permissions outside the agent environment. A provider can supply an independently trusted owner device for the same agent profile.

This optional binding connects a trusted owner device to a merchant-operated Stripe adapter. The merchant maps a signed-in customer to a Stripe customer on its own backend, generates a random invitation and privately delivers `https://merchant.example/card-setup#INVITATION` to that customer. The 43-character base64url fragment represents 32 random bytes. A customer ID supplied by an agent, URL parameter or unverified body is insufficient proof of customer ownership.

The owner selects the merchant link on their device and confirms its HTTPS origin. The device independently generates and encrypts a 32-byte random proof and contacts that same origin directly. All POSTs use HTTPS with redirects disabled, a JSON content type, `Authorization: Bearer DEVICE_PROOF` and exactly `{"invitation":"INVITATION"}`. Keep both secrets out of access logs, tracing, support exports and analytics.

Browser implementations pin participating merchant origins through the owner's client configuration. The reference merchant enables cross-origin POST requests only for explicitly configured HTTPS owner-client origins, with Authorization and Content-Type request headers. The client omits cookies and referrers and opens the verified hosted checkout with its opener detached. Closing or returning from checkout leaves confirmation pending. The owner client can resume using its encrypted device proof and check the original session directly with the merchant.

| Device call | Merchant behavior |
| --- | --- |
| `POST /card-setup/start` | Atomically bind an unclaimed invitation to the hash of the first device proof before contacting the processor. A 15-minute claim window limits unused links. Retry one stable, setup-only Checkout creation for that merchant customer. |
| `POST /card-setup/status` | Authenticate the same invitation and proof. Retrieve the bound Checkout Session from the processor. The merchant can recover a claimed session for seven days. |
| `GET /card-setup/return` | Display instructions for returning to the vault. Visiting this page has no effect on enrollment or the agent request. |

An open response is `{"state":"open","session":"cs_test_example","checkout_url":"https://checkout.stripe.com/c/pay/cs_test_example"}`. The reference client allows only the Stripe Checkout origin and the exact matching session path. It opens the system browser after an owner gesture. A pending verification returns `{"state":"processing"}`. An expired session returns `{"state":"expired"}`. For an unknown, expired or differently claimed invitation, return the same 404. Return a retryable failure when processor verification is unavailable. The merchant adapter limits attempts by client address and invitation.

For completion, verify the exact session, live/test mode, setup mode, merchant customer and client reference, a completed session with no payment required, the bound SetupIntent metadata and its succeeded status, and an expanded card PaymentMethod attached to that customer. Store the processor ID only inside the merchant service. Atomically assign a merchant-local alias, persist the mapping and cache the receipt. Repeat requests return the same receipt. A reference response follows.

~~~json
{"state":"saved","method":{"processor":"stripe","merchant":"https://merchant.example","reference":"pmt_0123456789abcdef0123456789abcdef","brand":"visa","last4":"4242","exp_month":3,"exp_year":2036,"live":false}}
~~~

The vault MUST validate the origin and field set before encrypting the method. Possession of the alias alone MUST confer no authority. Expiry and card brand are point-in-time display metadata. Removing the local item or deleting the vault account does not delete the customer's card at the merchant. The owner manages that separately under the merchant’s terms. A copied, still-unused merchant invitation can be claimed by the first holder. The merchant must deliver it through an authenticated private customer channel and offer a replacement path.

The reference adapter uses Stripe Checkout setup mode and a retry-stable idempotency key. Stripe documents the merchant’s responsibility for permission to save payment methods and terms for future use. Operator assurance depends on the merchant’s account controls, consent text, restricted credentials and redaction. [Create a Checkout Session](https://docs.stripe.com/api/checkout/sessions/create) · [Retrieve a Checkout Session](https://docs.stripe.com/api/checkout/sessions/retrieve) · [SetupIntent](https://docs.stripe.com/api/setup_intents/object) · [Idempotent requests](https://docs.stripe.com/api/idempotent_requests) · [Save and reuse payment methods](https://docs.stripe.com/payments/save-and-reuse)
