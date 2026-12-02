"""A local stand-in for api.specstream.ai, so the tests run offline and spend nothing.

It answers the routes the kit calls with the shapes the real API returns, including null and empty fields.
"""

from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COLUMNS = ["Issued", "Name", "City", "State", "Value", "Source"]
ROWS = [
    ["2026-11-30", "Harbor Bakery LLC", "Chicago", "IL", 125000, "https://data.example.gov/row/1"],
    ["2026-11-29", None, "", "TX", None, "https://data.example.gov/row/2"],
    {"_id": "r3", "_date": "2026-11-28", "Issued": "2026-11-28", "Name": "Rivera Clinic", "City": None, "State": "FL", "Value": "", "Source": "https://data.example.gov/row/3"},
]


class FakeAPI(BaseHTTPRequestHandler):
    calls: list[tuple[str, str, dict, dict]] = []

    def log_message(self, *args):
        pass

    def _send(self, status: int, body, headers: dict | None = None):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _record(self, body: dict):
        url = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(url.query))
        FakeAPI.calls.append((self.command, url.path, query, {"auth": self.headers.get("Authorization"), "body": body}))
        return url.path, query

    def do_GET(self):
        path, q = self._record({})
        keyed = (self.headers.get("Authorization") or "").startswith("Bearer ")
        if path == "/v1/data/lists":
            if q.get("page") == "/data/missing":
                return self._send(404, {"error": {"code": "not_found", "message": "This page has no list for sale.", "details": {}}})
            return self._send(200, {"title": "Test list", "rows": 1234, "period": None, "columns": COLUMNS, "price_usd": 32.34, "price_cents": 3234, "updated": "2026-12-01"})
        if path == "/v1/data/lists/sample":
            if q.get("page") == "/data/busy":
                return self._send(429, {"error": {"code": "rate_limited", "message": "slow down"}}, {"Retry-After": "120"})
            return self._send(200, {"columns": COLUMNS, "rows": ROWS})
        if path == "/v1/data/lists/search":
            return self._send(200, {"lists": [
                {"page": "/data/test/state/texas", "title": "Texas", "rows": 2798, "price_usd": 107.98},
                {"page": "/data/test/state/texas/new", "title": None, "rows": 0, "price_usd": 15.0},
            ]})
        if path == "/v1/data/lists/rows" and q.get("page") == "/data/undated":
            return self._send(404, {"error": {"code": "not_found", "message": "This page has no dated list to read rows from.", "details": {}}})
        if path.startswith("/v1/data/lists/orders/") and path.endswith("/download"):
            if q.get("token") != "tok" or q.get("format") != "json":
                return self._send(404, {"error": {"code": "not_found", "message": "This order isn't available."}})
            return self._send(200, [{"Brand": "Popeyes", "Address": "100 Main St", "City": "Austin", "State": "TX", "Phone": None, "Source": "https://brand.example/1"},
                                    {"Brand": "", "Address": "2 Elm St", "City": None, "State": "TX", "Phone": "", "Source": "https://brand.example/2"}])
        if path == "/v1/data/lists/rows":
            if not keyed:
                return self._send(401, {"error": {"code": "unauthorized", "message": "Missing API key."}})
            if q.get("max_cents") == "0":
                return self._send(200, {"rows_waiting": 40, "new_rows_waiting": 12, "price_cents_all": 200})
            if q.get("cursor") == "c2":
                if int(q.get("max_cents", 0)) < 5:
                    return self._send(402, {"error": {"code": "max_cents", "message": "The next page costs more than max_cents."}})
                return self._send(200, {"columns": COLUMNS, "rows": ROWS[1:2], "price_cents": 5, "next_cursor": None})
            return self._send(200, {"columns": COLUMNS, "rows": ROWS[:1], "price_cents": 5, "next_cursor": "c2"})
        if path == "/v1/web-search":
            if not keyed:
                return self._send(401, {"error": {"code": "unauthorized", "message": "Missing API key."}})
            return self._send(200, {"data": {"request_id": "req_1", "query": q.get("q", ""), "kind": "fact", "answer": None,
                                             "sources": [{"url": "https://example.com/a", "title": "A", "snippet": "", "site": None, "published": None}],
                                             "took_ms": 812, "price_usd": 0.001, "request": q.get("q", ""), "created_at": "2026-12-02T06:00:00Z"}})
        return self._send(404, {"error": {"code": "not_found", "message": path}})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        path, _ = self._record(body)
        if path == "/v1/data/lists/orders":
            if not (self.headers.get("Authorization") or "").startswith("Bearer "):
                return self._send(401, {"error": {"code": "unauthorized", "message": "Missing API key."}})
            if body.get("confirm_max_cents", 0) < 3234:
                return self._send(402, {"error": {"code": "payment_required", "message": "This list costs $32.34.", "details": {"price_cents": 3234}}})
            return self._send(201, {"order_id": "rlo_test", "title": "Test list", "rows": 2, "price_usd": 32.34, "expires_at": "2026-12-09T00:00:00+00:00",
                                    "files": [{"format": f, "url": f"/v1/data/lists/orders/rlo_test/download?token=tok&format={f}"} for f in ("csv", "json", "xlsx")]})
        if path == "/v1/extract":
            return self._send(200, {"data": {"request_id": "req_2", "took_ms": 640, "price_usd": 0.0008, "results": [
                {"url": u, "status": "ok" if i == 0 else "blocked", "title": None if i else "Page", "text": "# Page\n\nBody." if i == 0 else "", "published": None}
                for i, u in enumerate(body.get("urls", []))]}})
        return self._send(404, {"error": {"code": "not_found", "message": path}})


def start() -> tuple[ThreadingHTTPServer, str]:
    FakeAPI.calls = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeAPI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"
