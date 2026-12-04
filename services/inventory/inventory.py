"""Small read-only inventory fixture for routed service availability tests."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INVENTORY = [
    {"sku": "NET-001", "name": "Patch cable", "quantity": 48},
    {"sku": "NET-002", "name": "SFP module", "quantity": 12},
    {"sku": "NET-003", "name": "Access point", "quantity": 6},
]


class InventoryHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, payload = 200, {"status": "ok"}
        elif self.path == "/api/v1/inventory":
            status, payload = 200, {"items": INVENTORY}
        else:
            status, payload = 404, {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8080), InventoryHandler) as server:
        server.serve_forever()
