#!/usr/bin/env python3
"""Black-box checks for the aVault 0.1 agent-http, delivery-address and save-detail profiles."""
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import os
import re
import ssl
import sys
import time
import uuid
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler, Request


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def origin(url):
    require(isinstance(url, str) and url.isascii() and not any(ord(c) <= 32 or ord(c) == 127 for c in url)
            and "\\" not in url, "Expected a trusted HTTPS origin")
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        raise ValueError("Expected a trusted HTTPS origin") from None
    require(u.scheme == "https" and u.hostname and "#" not in url and port != 0
            and re.fullmatch(r"(?:[A-Za-z0-9_.-]+|\[[a-fA-F0-9:.]+\])(?::[0-9]+)?", u.netloc),
            "Expected a trusted HTTPS origin")
    return (u.scheme, u.hostname, port or 443)


ERROR_FIELDS = {"error", "status", "code", "detail", "next"}


def refused(result, status, code):
    """A refusal with this status and error code. Providers may add problem details beside "error"."""
    found, body = result
    return (found == status and isinstance(body, dict) and body.get("error") == code
            and set(body) <= ERROR_FIELDS and body.get("code", code) == code)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", help="Owner-chosen HTTPS provider origin")
    parser.add_argument("--recipient")
    types = ["postal_address","email","phone","membership","secure_note","api_key","password","id_number","document","payment_method"]
    parser.add_argument("--pair", action="store_true", help="Obtain a temporary test grant through owner consent and disconnect it after the check")
    parser.add_argument("--isolation", action="store_true", help="With --pair, ask the owner to pair a second test connection and verify isolation")
    parser.add_argument("--client-id", help="Use an existing public client instead of registering one")
    parser.add_argument("--callback", help="Exact registered HTTP loopback return for --client-id")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--directory", action="store_true", help="Read the provider’s public integration directory before pairing")
    mode.add_argument("--order-status", choices=["pending", "processing", "shipped", "delivered", "canceled", "unknown"],
                      help="Check a read-only order request. Supply the shop’s expected public status for --complete.")
    mode.add_argument("--setup", action="store_true", help="Check a paired private setup invitation and the owner’s optional ready reply")
    mode.add_argument("--save-type", choices=types, help="Check authenticated private save invitations")
    mode.add_argument("--link-type", choices=types, help="Check an unpaired private save link without an agent token")
    mode.add_argument("--form-profile", choices=["membership-form", "document-upload-form", "id-number-form"],
                      help="Verify website form discovery without an account or a submission")
    mode.add_argument("--register-callback", metavar="URL", help="Create one public client at a provider offering registration. No owner grant is requested.")
    parser.add_argument("--implementation", metavar="NAME_VERSION", help="Public implementation name and version to include in the request-check report")
    parser.add_argument("--order", help="Dedicated merchant test order")
    parser.add_argument("--ca", help="Optional additional CA certificate")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--complete", dest="outcome", action="store_const", const="confirmed", help="Have the owner approve one update to the dedicated test order")
    action.add_argument("--decline", dest="outcome", action="store_const", const="declined", help="Have the owner decline the request")
    action.add_argument("--expire", dest="outcome", action="store_const", const="expired", help="Leave the owner offline until the request expires")
    parser.set_defaults(outcome="canceled")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    public_check = args.directory or args.form_profile or args.link_type or args.register_callback
    if args.implementation is not None:
        name = args.implementation
        if public_check or not 1 <= len(name) <= 120 or name.strip() != name or not name.isprintable():
            parser.error("Use a visible public implementation name and version with a request check")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.pair and public_check:
        parser.error("--pair is for a private save or order check")
    if (args.isolation or args.client_id or args.callback) and not args.pair:
        parser.error("--isolation, --client-id and --callback require --pair")
    if bool(args.client_id) != bool(args.callback):
        parser.error("Supply both --client-id and --callback for an existing registration")
    if args.setup and (args.order or args.recipient):
        parser.error("A setup invitation takes no order or recipient")
    if not (args.setup or args.save_type or public_check or (args.recipient and args.order)):
        parser.error("Choose --directory, --setup, --form-profile, --link-type, --save-type, --register-callback or supply both --recipient and --order")
    if args.directory and (args.recipient or args.order or args.outcome != "canceled"):
        parser.error("A directory check takes only the provider origin and optional CA")
    if args.form_profile and (args.recipient or args.order or args.outcome != "canceled"):
        parser.error("Website form discovery has no recipient, order or agent-visible outcome")
    if args.register_callback and (args.recipient or args.order or args.outcome != "canceled"):
        parser.error("Client registration creates a public identity only")
    if args.link_type and (args.recipient or args.order or args.outcome != "canceled"):
        parser.error("Private save links have no recipient, order or observable completion")
    profile = "private-save-link" if args.link_type else ("save-detail" if args.save_type else "delivery-address")
    operation = "vault.save_detail" if args.save_type else "orders.set_delivery_address"
    if args.setup:
        profile, operation = "setup-invitation", "vault.request_setup"
    if args.order_status:
        profile, operation = "order-status", "orders.get_status"
    payment = "payment_method" in (args.save_type, args.link_type)
    if payment:
        operation = "payments.save_method"
        if args.save_type:
            profile = "payment-method-setup"
    base_origin = origin(args.vault)
    require(urlsplit(args.vault).path in ("", "/") and "?" not in args.vault, "Supply only an origin")
    _, host, port = base_origin
    host = "[" + host + "]" if ":" in host else host
    args.vault = "https://" + host + (f":{port}" if port != 443 else "")
    token = None if args.pair else os.environ.get("AVAULT_ACCESS_TOKEN")
    if not (public_check or args.pair):
        require(bool(token), "Set AVAULT_ACCESS_TOKEN for a dedicated test connection")
    ctx = ssl.create_default_context()
    if args.ca:
        ctx.load_verify_locations(args.ca)
    transport = build_opener(NoRedirect(), HTTPSHandler(context=ctx))

    current_token = object()
    def call(url, method="GET", data=None, extra=None, bearer=current_token):
        if bearer is current_token:
            bearer = token
        require(origin(url) == base_origin, "Refusing a cross-origin request")
        headers = {"AVault-Version": "0.1", "Accept": "application/json"}
        if bearer:
            headers["Authorization"] = "Bearer " + bearer
        if data is not None:
            headers["Content-Type"] = "application/json"
        headers.update(extra or {})
        req = Request(url, json.dumps(data).encode() if data is not None else None, headers, method=method)
        try:
            response = transport.open(req, timeout=15)
        except HTTPError as e:
            response = e
        with response:
            require(response.headers.get_content_type() == "application/json", "Response must be JSON")
            raw = response.read(65537)
            require(len(raw) <= 65536, "Oversized response")
            return response.status, json.loads(raw)

    code, doc = call(args.vault.rstrip("/") + "/.well-known/avault", bearer=None)
    require(code == 200 and "0.1" in doc["versions"] and "agent-http" in doc["profiles"], "Missing agent-http support")
    if args.directory:
        url = doc.get("directory_url")
        require(origin(url) == base_origin and "?" not in url, "Expected a public directory on the vault origin")
        code, listing = call(url, bearer=None)
        require(code == 200 and isinstance(listing, dict) and set(listing) == {"version", "operations", "integrations"}
                and listing["version"] == "0.1", "Invalid public directory")
        ops = listing["operations"]
        require(isinstance(ops, list) and all(isinstance(op, str) and op in doc["operations"] for op in ops)
                and len(set(ops)) == len(ops), "Invalid directory operation")
        entries = listing["integrations"]
        require(isinstance(entries, list), "Expected a public integration list")
        seen = set()
        for entry in entries:
            fields = {"kind", "id", "name", "operations"}
            require(isinstance(entry, dict) and fields <= set(entry) <= fields | {"regions"}
                    and entry["kind"] in ("assistant", "merchant"), "Invalid public listing")
            for key in ("name", "id"):
                value = entry[key]
                require(isinstance(value, str) and 1 <= len(value) <= 200
                        and not re.search(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]", value),
                        "Invalid public listing name or ID")
            supported = entry["operations"]
            require(isinstance(supported, list) and supported and all(op in ops for op in supported)
                    and len(set(supported)) == len(supported), "Unlisted integration operation")
            if "regions" in entry:
                regions = entry["regions"]
                require(isinstance(regions, list) and regions
                        and all(isinstance(r, str) and re.fullmatch(r"[A-Z]{2}", r) for r in regions)
                        and len(set(regions)) == len(regions), "Invalid integration regions")
            key = (entry["kind"], entry["id"])
            require(key not in seen, "Duplicate public listing")
            seen.add(key)
        print(json.dumps({"vault": args.vault, "directory": "passed", "operations": len(ops), "integrations": len(entries)}))
        return
    if args.form_profile:
        require(args.form_profile in doc["profiles"], "Missing requested website form profile")
        link = doc.get("private_form_url")
        require(isinstance(link, str) and origin(link) == base_origin and "?" not in link
                and "\\" not in link and all(ord(c) > 32 and ord(c) != 127 for c in link),
                "Expected a public form URL on the selected vault origin")
        print(json.dumps({"vault": args.vault, "profile": args.form_profile, "url": link,
                          "discovery": "passed", "owner_delivery": "unverified"}))
        return
    if args.register_callback:
        callback = args.register_callback
        target = urlsplit(callback)
        require(target.hostname and target.username is None and target.password is None
                and "?" not in callback and "#" not in callback and all(ord(c) > 32 and ord(c) != 127 for c in callback)
                and (target.scheme == "https" or (target.scheme == "http" and target.hostname in ("127.0.0.1", "::1") and target.port)),
                "Choose your own exact HTTPS or loopback callback")
        issuer = args.vault.rstrip("/")
        code, oauth = call(issuer + "/.well-known/oauth-authorization-server", bearer=None)
        require(code == 200 and oauth.get("issuer") == issuer and "S256" in oauth.get("code_challenge_methods_supported", []),
                "Expected the selected OAuth issuer with S256 pairing")
        endpoint = oauth.get("registration_endpoint")
        require(isinstance(endpoint, str) and origin(endpoint) == base_origin,
                "This provider must advertise a same-origin public registration endpoint for this check")
        metadata = {"client_name": "aVault compatibility check", "redirect_uris": [callback],
                    "token_endpoint_auth_method": "none", "grant_types": ["authorization_code"],
                    "response_types": ["code"], "scope": "avault.request"}
        code, client = call(endpoint, "POST", metadata, bearer=None)
        require(code == 201 and isinstance(client, dict) and isinstance(client.get("client_id"), str)
                and client["client_id"].strip() and client.get("redirect_uris") == [callback]
                and client.get("token_endpoint_auth_method") == "none" and not {"client_secret", "access_token", "refresh_token"}.intersection(client),
                "Expected a public client ID with the exact requested callback and no owner grant")
        print(json.dumps({"vault": issuer, "public_registration": "passed", "client_id": client["client_id"],
                          "callback": callback, "owner_pairing": "unverified"}))
        return
    require(profile in doc["profiles"], "Missing requested profile")
    if {"document-upload-form", "membership-form", "id-number-form"}.intersection(doc["profiles"]):
        require("private_form_url" in doc, "Website form profiles require a public owner form link")
    for field in ("owner_setup_url", "private_form_url", "provider_info_url", "directory_url"):
        if field not in doc:
            continue
        setup = doc[field]
        require(origin(setup) == base_origin and "?" not in setup and "#" not in setup, "Invalid public owner link")
    if payment:
        require("payment-method-setup" in doc["profiles"] and operation in doc["operations"], "Missing payment method setup")
    if args.link_type:
        require(payment or args.link_type in doc.get("save_detail_types", []), "Missing requested link type")
        link = args.vault.rstrip("/") + "/save/" + args.link_type
        with transport.open(Request(link, headers={"Accept":"text/html"}), timeout=15) as response:
            require(response.status == 200 and response.headers.get_content_type() == "text/html", "Expected an owner entry page")
        print(json.dumps({"vault":args.vault,"profiles":["agent-http",profile],"url":link,"handoff":"available","owner_save":"unverified"}))
        return
    if args.save_type and not payment:
        require(args.save_type in doc.get("save_detail_types",[]), "Missing requested save type")
    base = doc["api_base"].rstrip("/")
    require(origin(base) == base_origin and not urlsplit(base).query, "Invalid API base")
    require(operation in doc["operations"], "Missing declared operation")
    code, oauth = call(args.vault.rstrip("/") + "/.well-known/oauth-authorization-server", bearer=None)
    require(code == 200 and oauth["issuer"] == args.vault.rstrip("/"), "Incorrect authorization issuer")
    require("S256" in oauth["code_challenge_methods_supported"], "S256 pairing required")
    for field in ("authorization_endpoint", "token_endpoint"):
        require(origin(oauth[field]) == base_origin, "Authorization endpoint changed origin")
    probe = base + "/requests/" + str(uuid.uuid4())
    with ExitStack() as cleanup:
        other = None if args.pair else os.environ.get("AVAULT_OTHER_TOKEN")
        if args.pair:
            # The release kit ships the Python host SDK alongside this independent HTTP test.
            sdk = Path(__file__).resolve().parents[1] / "python"
            if sdk.is_dir():
                sys.path.insert(0, str(sdk))
            try:
                from avault_agent import Vault, VaultError
            except ImportError:
                raise ValueError("Extract the complete protocol kit to use --pair") from None
            vault = Vault(args.vault, cafile=args.ca)
            def disconnect(grant):
                target = base + "/connections/" + quote(grant.connection_id, safe="") + "/disconnect"
                require(call(target, "POST", bearer=grant.access_token) == (200, {"state":"disconnected"}),
                        "Test grant disconnect failed. Review connections in your owner app")
                require(refused(call(probe, bearer=grant.access_token), 401, "invalid_token"),
                        "A disconnected test grant still had access")
            def pair(label):
                print("Open the URL on this computer and review the connection in your vault.", file=sys.stderr)
                try:
                    grant = vault.pair_local(
                        name=None if args.client_id else label, client_id=args.client_id, redirect_uri=args.callback,
                        present=lambda url: print(url, file=sys.stderr, flush=True), timeout=args.timeout)
                except VaultError as error:
                    raise ValueError("Provider declined pairing: " + str(error)) from None
                cleanup.callback(disconnect, grant)
                return grant
            first = pair("aVault compatibility check")
            token = first.access_token
            if args.isolation:
                second = pair("aVault isolation check")
                require(first.connection_id != second.connection_id and first.access_token != second.access_token,
                        "The provider returned the same connection for two separate grants")
                other = second.access_token
        result, probe = check_request(args, doc, profile, operation, payment, base, call, other)
    if args.pair:
        result.update(owner_pairing="passed", pkce="S256", test_connections=2 if args.isolation else 1,
                      disconnect="passed", revoked_token="rejected")
    result.update(report_format="avault-interop/1", checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  pairing_client="aVault Python SDK" if args.pair else "externally supplied grant")
    if args.implementation is not None:
        result["implementation"] = args.implementation
    print(json.dumps(result))


def check_request(args, doc, profile, operation, payment, base, call, other):
    base_origin = origin(args.vault)
    body = {"operation": "orders.set_delivery_address", "recipient": args.recipient, "order_id": args.order, "requested_fields": ["postal_address"]}
    if args.save_type:
        body = {"operation": operation, "detail_type": args.save_type}
    expected_result = {"detail_status":"saved"} if args.save_type else {"order_id":args.order,"delivery_address_status":"accepted"}
    if args.order_status:
        body = {"operation": operation, "recipient": args.recipient, "order_id": args.order}
        expected_result = {"order_id": args.order, "order_status": args.order_status}
    changed = dict(body, order_id=str(uuid.uuid4()))
    if args.save_type:
        alternatives = [kind for kind in doc.get("save_detail_types", []) if kind != args.save_type and kind in
                        {"postal_address","phone","email","membership","password","secure_note","api_key","document","id_number"}]
        changed = dict(body, detail_type=alternatives[0]) if alternatives else None
    if payment:
        body = {"operation": operation}
        choices = doc.get("save_detail_types", [])
        changed = {"operation": "vault.save_detail", "detail_type": choices[0]} if choices and "vault.save_detail" in doc["operations"] else None
    if args.setup:
        body = {"operation": operation}
        expected_result = {"owner_status": "ready"}
        types = doc.get("save_detail_types", [])
        changed = {"operation": "vault.save_detail", "detail_type": types[0]} if types and "vault.save_detail" in doc["operations"] else None
    key = {"Idempotency-Key": str(uuid.uuid4())}
    code, pending = call(base + "/requests", "POST", body, key)
    require(code == 201 and set(pending) == {"request_id","state","review_url","expires_at"} and pending["state"] == "awaiting_owner", "Invalid new request")
    require(origin(pending["review_url"]) == base_origin, "Cross-origin review URL")
    expiry = datetime.fromisoformat(pending["expires_at"].replace("Z", "+00:00"))
    require(expiry.utcoffset() == timezone.utc.utcoffset(None), "Expiry must be in UTC")
    require(isinstance(pending["request_id"], str) and pending["request_id"] not in ("", ".", ".."), "Invalid request ID")
    resource = base + "/requests/" + quote(pending["request_id"], safe="")
    try:
        code, repeat = call(base + "/requests", "POST", body, key)
        require(code == 200 and repeat["request_id"] == pending["request_id"], "Replay created a different request")
        if changed:
            code, _ = call(base + "/requests", "POST", changed, key)
            require(code == 409, "Changed replay must conflict")
        require(call(resource, bearer=None)[0] == 401, "Bearer authentication required")
        if other:
            require(refused(call(resource, bearer=other), 404, "not_found"), "Request not isolated between test connections")
            require(refused(call(resource + "/cancel", "POST", bearer=other), 404, "not_found"), "Cancellation not isolated between test connections")
        require(call(resource, extra={"AVault-Version":"unsupported"})[0] == 400, "Unknown version accepted")
        wrong_code, wrong = call(base + "/requests", "POST", dict(body, requested_fields=["postal_address", "extra"]), {"Idempotency-Key":str(uuid.uuid4())})
        require(wrong_code == 400 and isinstance(wrong, dict) and "error" in wrong and set(wrong) <= ERROR_FIELDS, "Unexpected field request accepted")
        if args.outcome != "canceled":
            if args.outcome != "expired":
                print("Review on the owner device:", pending["review_url"], file=sys.stderr, flush=True)
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                code, result = call(resource)
                require(code == 200 and result["request_id"] == pending["request_id"], "Status lookup failed")
                if result["state"] == args.outcome and args.outcome != "confirmed":
                    require(set(result) == {"request_id","state"}, "Private or undeclared outcome fields")
                    break
                if result["state"] == "confirmed" and args.outcome == "confirmed":
                    require(set(result) == {"request_id","state","receipt_id","result"}, "Unexpected receipt fields")
                    require(result["result"] == expected_result, "Unexpected confirmed result")
                    break
                require(result["state"] in {"awaiting_owner","authorized","dispatch_committed","outcome_unknown"}, "Request did not complete")
                time.sleep(1)
            else:
                raise ValueError("Owner delivery did not complete before timeout")
    finally:
        code, final = call(resource + "/cancel", "POST")
        require(code == 200 and final["request_id"] == pending["request_id"], "Cancel must identify the original request")
    require(final["state"] == args.outcome, "Unexpected final state")
    if final["state"] != "confirmed":
        require(set(final) == {"request_id","state"}, "Unexpected terminal fields")
    repeat_code, repeat_final = call(resource + "/cancel", "POST")
    require(repeat_code == 200 and final == repeat_final, "Terminal cancel must be stable")
    return {"vault":args.vault,"version":"0.1","profiles":["agent-http",profile],
                      "replay":"passed","changed_replay":"passed" if changed else "unverified","cancel":"passed","isolation":"passed" if other else "unverified",
                      **({"setup_reply": "passed" if args.outcome == "confirmed" else "unverified"} if args.setup else {}),
                      **({"order_status_share":"passed" if args.outcome=="confirmed" else "unverified"} if args.order_status else {}),
                      "owner_delivery":"passed" if not args.setup and not args.save_type and not args.order_status and args.outcome=="confirmed" else "unverified",
                      "private_save":"passed" if args.save_type and args.outcome=="confirmed" else "unverified","observed_outcome":args.outcome,
                      "version_negotiation":"passed","input_validation":"passed","authorization_discovery":"passed","device_custody":"unverified","recipient_acceptance":"unverified"}, resource


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit("Interop check failed: " + str(error))
