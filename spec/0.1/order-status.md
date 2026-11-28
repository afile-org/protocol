# Order status

An assistant can ask, “Has my order shipped?” With this optional profile the owner checks one existing order at a merchant they connected. The owner reads the result before deciding whether their assistant may receive it.

## Agent binding

A conforming provider MUST advertise both `order-status` in `profiles` and `orders.get_status` in `operations`. The agent uses the negotiated agent HTTP binding, an active connection, and a stable idempotency key. It submits the following closed request shape to `POST /requests`.

~~~json
{"operation":"orders.get_status","recipient":"northline","order_id":"AV-1846"}
~~~

The order identifier is one to 128 ASCII characters. The first is alphanumeric. Subsequent characters may also be periods, underscores or hyphens. The recipient is an operator-enabled identifier, resolved against an independently configured merchant account on the owner device. Clients MUST reject arbitrary destination URLs, HTTP methods, headers, payloads, fields or credential references supplied as extra arguments. Reusing a key with a different order, recipient or operation MUST produce an idempotency conflict.

The agent presents the review link and polls the ordinary request resource. A confirmed response has the following shape.

~~~json
{"request_id":"req_example","state":"confirmed","receipt_id":"rc_example","result":{"order_id":"AV-1846","order_status":"shipped"}}
~~~

The status MUST be one of `pending`, `processing`, `shipped`, `delivered`, `canceled` or `unknown`. It describes the whole order at the time of the merchant lookup. Owners can share `unknown` when the merchant cannot map its internal state. The agent MUST NOT infer delivery progress from `unknown`. A later lookup requires a fresh request and a new owner decision.

## Owner and merchant binding

1. Show the assistant, order number, merchant identifier, independently bound HTTPS origin and local credential label before contacting the merchant. The owner decides whether to check. An account credential must stay on the owner device until sent directly to the approved merchant.
2. Under the reference binding the device makes one credentialed `GET /orders/{order_id}/status` on that merchant origin over TLS. Use the owner-selected merchant credential. Disable redirects and caching, bound the response size, and omit ambient cookies. The recipient MUST verify token scope, account and order ownership, tenancy and revocation. Its success response is HTTP 200 with a JSON object containing exactly `order_id` and `order_status`. Require the requested order and a recognized status. Reject other responses without disclosing their content to the agent.
3. Show the exact status and order to the owner, identifying the assistant and the provider that will receive them. The assistant cannot observe that the owner looked up the order or closed the result. The owner may leave the request pending or explicitly decline it. A delivery-address grant, rule or previous lookup MUST NOT authorize sharing.
4. Recheck the request, connection, deadline and local merchant credential binding before lookup and before sharing. A changed account or request requires fresh review. In the reference signed-device binding the device posts `{"request_id":"req_example","order_status":"shipped"}` to `/owner/orders/status/share`. The provider derives the assistant, merchant and order from the original request. Only a live, pending request can acquire its first confirmed result. Commit the result, receipt and audit event atomically. Repeating the same accepted decision returns its existing confirmation. Conflicting results MUST NOT replace it.
5. The agent and provider can see the approved order identifier and status. The provider already knows the assistant, registered recipient, request state and timing. The merchant sees its authenticated account, requested order and lookup time. The account key, catalog, line items, internal notes, tracking numbers and raw merchant response MUST NOT enter the agent transcript, receipt or provider request.

MCP adapters MAY expose `request_order_status` with `recipient`, `order_id` and `idempotency_key`. Check capability discovery before offering this action. [Wire schemas](messages.schema.json) · [Implement an assistant](../../IMPLEMENTING.md#check-an-order-status)
