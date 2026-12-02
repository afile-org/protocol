#!/usr/bin/env python3
"""Black-box checks for the aFile 0.2 agent-storage, share-link and receive-link profiles.

Run it against a server you control: it registers a temporary agent, stores, changes, shares and
receives random bytes, then deletes the agent. A server can't tell random bytes from ciphertext,
so no key or real file is needed. It prints a report (spec/0.2/interop-report.schema.json).
"""
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler, Request
import argparse
import base64
import json
import os
import re
import ssl
import sys
import uuid


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


ERROR_FIELDS = {"error", "status", "code", "detail", "next"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sealed(size):
    """Random bytes in place of a sealed value: the server stores them as they are."""
    return os.urandom(size)


def later(hours):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def https_origin(text):
    parts = urlsplit(text)
    require(parts.scheme == "https" and parts.hostname and not parts.username and not parts.password
            and parts.path in ("", "/") and not parts.query and not parts.fragment,
            "Give the server's https:// origin with no path, such as https://server.example")
    return f"https://{parts.netloc}"


class Server:
    def __init__(self, origin, ca=None, timeout=20):
        context = ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()
        self.opener = build_opener(NoRedirect, HTTPSHandler(context=context))
        self.origin = origin
        self.timeout = timeout

    def call(self, url, method="GET", body=None, token=None, headers=None, raw=False):
        head = {"accept": "application/json", "afile-version": "0.2", **(headers or {})}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            head["content-type"] = "application/json"
        if token:
            head["authorization"] = "Bearer " + token
        request = Request(url, data=data, method=method, headers=head)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                payload = response.read()
                status, answer = response.status, response.headers
        except HTTPError as error:
            payload = error.read()
            status, answer = error.code, error.headers
        if raw and status < 300:
            return status, payload, answer
        try:
            value = json.loads(payload) if payload else None
        except ValueError:
            raise ValueError(f"{method} {url} answered {status} with something other than JSON") from None
        return status, value, answer


def refused(result, status, code):
    """A refusal with this status and error code, in the protocol's problem shape."""
    found, body, _ = result
    return (found == status and isinstance(body, dict) and body.get("error") == code
            and set(body) <= ERROR_FIELDS and body.get("code", code) == code)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("server", help="The server's HTTPS origin")
    parser.add_argument("--ca", help="An extra CA certificate to trust, for a local server")
    parser.add_argument("--implementation", metavar="NAME_VERSION", help="A public name and version to put in the report")
    args = parser.parse_args()
    if args.implementation is not None:
        require(re.fullmatch(r"\S(?:.{0,118}\S)?", args.implementation), "--implementation is 1 to 120 characters")
    origin = https_origin(args.server)
    server = Server(origin, args.ca)
    report = {"report_format": "afile-storage-interop/1", "server": origin, "version": "0.2"}
    if args.implementation:
        report["implementation"] = args.implementation

    # Discovery.
    status, info, _ = server.call(origin + "/.well-known/afile")
    require(status == 200 and isinstance(info, dict), "Discovery did not answer with JSON")
    require("0.2" in info.get("versions", []), "Discovery does not list version 0.2")
    profiles = info.get("profiles", [])
    require("agent-storage" in profiles, "Discovery does not list the agent-storage profile")
    storage = info.get("agent_storage") or {}
    agents_url = storage.get("agents_url")
    require(isinstance(agents_url, str) and agents_url.startswith("https://"), "agent_storage.agents_url is missing")
    max_item = storage.get("max_item_bytes")
    require(isinstance(max_item, int) and max_item >= 1024, "agent_storage.max_item_bytes is missing or under 1 KiB")
    api = info.get("api_base", "").rstrip("/")
    require(api.startswith("https://"), "api_base is missing")
    report["profiles"] = [p for p in ("agent-storage", "share-link", "receive-link") if p in profiles]

    # Register, with a receive key.
    receive_key = b64(sealed(32))
    status, created, _ = server.call(agents_url, "POST", {"receive_key": receive_key})
    require(status == 201 and str(created.get("token", "")).startswith("avt_"), "POST /v1/agents did not return a token")
    token = created["token"]
    agent_id = created["agent"]["agent_id"]
    deleted = False
    try:
        status, me, _ = server.call(api + "/me", token=token)
        require(status == 200 and me.get("agent_id") == agent_id and me.get("receive_key") == receive_key,
                "GET /v1/me does not show the new agent and its receive key")
        report["register"] = "passed"

        # An item, written once per Idempotency-Key.
        content = sealed(1000)
        body = {"wrap": "agent", "wrapped_key": b64(sealed(60)), "meta": b64(sealed(80)), "content": b64(content)}
        key = str(uuid.uuid4())
        status, item, _ = server.call(api + "/items", "POST", body, token, {"idempotency-key": key})
        require(status == 201 and item.get("version") == 1 and item.get("etag"), "POST /v1/items did not create version 1")
        status, again, _ = server.call(api + "/items", "POST", body, token, {"idempotency-key": key})
        require(status == 200 and again.get("id") == item["id"], "A retried write with the same key did not return the same item")
        changed = {**body, "meta": b64(sealed(80))}
        require(refused(server.call(api + "/items", "POST", changed, token, {"idempotency-key": key}), 409, "idempotency_conflict"),
                "The same key with a different body was not refused with idempotency_conflict")
        report["idempotency"] = "passed"

        status, read, headers = server.call(f"{api}/items/{item['id']}", token=token)
        require(status == 200 and read.get("etag") == item["etag"] and headers.get("etag") == item["etag"],
                "GET /v1/items/{id} does not carry the item's ETag")
        status, stored, _ = server.call(f"{api}/items/{item['id']}/content", token=token, raw=True)
        require(status == 200 and stored == content, "The stored bytes differ from what was sent")
        status, page, _ = server.call(api + "/items?limit=10", token=token)
        require(status == 200 and any(row["id"] == item["id"] for row in page.get("data", [])) and "next_cursor" in page,
                "GET /v1/items does not list the item")
        report["items"] = "passed"

        # Changes need the current ETag.
        newer = {"wrap": "agent", "wrapped_key": b64(sealed(60)), "meta": b64(sealed(80)), "content": b64(sealed(500))}
        require(refused(server.call(f"{api}/items/{item['id']}", "PUT", newer, token), 428, "precondition_required"),
                "A change without If-Match was not refused with precondition_required")
        require(refused(server.call(f"{api}/items/{item['id']}", "PUT", newer, token, {"if-match": '"stale"'}), 412, "precondition_failed"),
                "A change with a stale If-Match was not refused with precondition_failed")
        status, updated, _ = server.call(f"{api}/items/{item['id']}", "PUT", newer, token, {"if-match": item["etag"]})
        require(status == 200 and updated.get("version") == 2, "A change with the current ETag did not make version 2")
        status, versions, _ = server.call(f"{api}/items/{item['id']}/versions", token=token)
        require(status == 200 and [v["version"] for v in versions.get("data", [])][:2] == [2, 1],
                "GET /v1/items/{id}/versions does not list version 2, then 1")
        status, first, _ = server.call(f"{api}/items/{item['id']}/content?version=1", token=token, raw=True)
        require(status == 200 and first == content, "The kept version 1 differs from what was sent")
        report["concurrency"] = "passed"

        # A share link: its own copy, counted uses.
        if "share-link" in profiles:
            copy = sealed(300)
            status, link, _ = server.call(f"{api}/items/{item['id']}/links", "POST",
                                          {"meta": b64(sealed(80)), "content": b64(copy), "expires_at": later(1), "max_uses": 1}, token)
            require(status == 201 and link.get("kind") == "share" and link.get("state") == "open", "POST /v1/items/{id}/links did not open a share link")
            status, public, _ = server.call(f"{api}/public/links/{link['id']}")
            require(status == 200 and public.get("kind") == "share" and public.get("uses_left") == 1, "The public share link view is wrong")
            status, download, _ = server.call(f"{api}/public/links/{link['id']}/content", raw=True)
            require(status == 200 and download == copy, "The share link serves other bytes than its copy")
            require(refused(server.call(f"{api}/public/links/{link['id']}"), 410, "link_closed"),
                    "A used-up share link was not refused with link_closed")
            report["share_link"] = "passed"
        else:
            report["share_link"] = "skipped"

        # A receive link: a sender's file becomes a received item.
        if "receive-link" in profiles:
            status, link, _ = server.call(api + "/receive-links", "POST", {"expires_at": later(1), "max_files": 1}, token)
            require(status == 201 and link.get("kind") == "receive", "POST /v1/receive-links did not open a receive link")
            status, public, _ = server.call(f"{api}/public/links/{link['id']}")
            require(status == 200 and public.get("receive_key") == receive_key and public.get("files_left") == 1,
                    "The public receive link view does not carry the agent's receive key")
            file = {"wrap": "receive", "wrapped_key": b64(sealed(92)), "meta": b64(sealed(80)), "content": b64(sealed(200))}
            status, sent, _ = server.call(f"{api}/public/links/{link['id']}/files", "POST", file)
            require(status == 201 and sent.get("received") is True and sent.get("files_left") == 0, "Sending a file to the receive link failed")
            status, page, _ = server.call(api + "/items", token=token)
            require(any(row.get("received") and row.get("wrap") == "receive" for row in page.get("data", [])),
                    "The received file is not an item with wrap receive")
            report["receive_link"] = "passed"
        else:
            report["receive_link"] = "skipped"

        # Deleting an item, and the problem shape.
        status, current, _ = server.call(f"{api}/items/{item['id']}", token=token)
        status, gone, _ = server.call(f"{api}/items/{item['id']}", "DELETE", token=token, headers={"if-match": current["etag"]})
        require(status == 200 and gone.get("deleted") is True, "DELETE /v1/items/{id} did not delete the item")
        require(refused(server.call(f"{api}/items/{item['id']}", token=token), 404, "not_found"),
                "A deleted item was not refused with not_found")
        require(refused(server.call(api + "/me", token="avt_" + b64(sealed(32))), 401, "invalid_token"),
                "An unknown token was not refused with invalid_token")
        report["errors"] = "passed"

        # A rotated token takes over on first use.
        status, rotated, _ = server.call(api + "/me/token", "POST", token=token)
        require(status == 200 and str(rotated.get("token", "")).startswith("avt_"), "POST /v1/me/token did not return a new token")
        require(server.call(api + "/me", token=token)[0] == 200, "The old token stopped working before the new one was used")
        require(server.call(api + "/me", token=rotated["token"])[0] == 200, "The new token does not work")
        require(refused(server.call(api + "/me", token=token), 401, "invalid_token"), "The old token still works after the new one was used")
        token = rotated["token"]
        report["token_rotation"] = "passed"

        status, erased, _ = server.call(api + "/me", "DELETE", token=token)
        require(status == 200 and erased.get("deleted") is True, "DELETE /v1/me did not delete the agent")
        deleted = True
        require(refused(server.call(api + "/me", token=token), 401, "invalid_token"), "A deleted agent's token still works")
        report["agent_deletion"] = "passed"
    finally:
        if not deleted:
            server.call(api + "/me", "DELETE", token=token)
    # Only the server can say what it keeps; random bytes can't show it never saw a key.
    report["ciphertext_only"] = "unverified"
    report["checked_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(f"Check failed: {error}", file=sys.stderr)
        sys.exit(1)
