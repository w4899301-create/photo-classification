"""
Local frontend + API proxy (no Docker).
Serves the SPA on :8080 and proxies /api/* to backend services.

Usage (with auth :8001, submissions :8002 running):
  python scripts/serve_frontend.py
"""
from __future__ import annotations

import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

# Bypass system proxy for localhost API calls (common on Windows).
_NO_PROXY_OPENER = build_opener(ProxyHandler({}))


def _open(req: Request, timeout: float = 120):
    return _NO_PROXY_OPENER.open(req, timeout=timeout)

ROOT = os.path.join(os.path.dirname(__file__), "..", "frontend", "public")
UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "..", "dev_uploads")
AUTH_BACKEND = os.environ.get("AUTH_BACKEND", "http://127.0.0.1:8001")
SUB_BACKEND = os.environ.get("SUB_BACKEND", "http://127.0.0.1:8002")
PORT = int(os.environ.get("FRONTEND_PORT", "8080"))


def _rewrite_path(path: str) -> str | None:
    if path.startswith("/api/auth"):
        return AUTH_BACKEND + path.replace("/api/auth", "/api/v1/auth", 1)
    if path.startswith("/api/submissions"):
        return SUB_BACKEND + path.replace("/api/submissions", "/api/v1", 1)
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[frontend] {self.address_string()} - {fmt % args}")

    def _send_cors(self):
        origin = self.headers.get("Origin", "*")
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Vary", "Origin")

    def do_OPTIONS(self):
        backend = _rewrite_path(self.path.split("?")[0])
        if backend:
            self.send_response(204)
            self._send_cors()
            self.end_headers()
            return
        self.send_error(404)

    def _proxy(self):
        path_only = self.path.split("?")[0]
        query = ""
        if "?" in self.path:
            query = "?" + self.path.split("?", 1)[1]
        target = _rewrite_path(path_only)
        if not target:
            return False
        target += query
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        body = self.rfile.read(length) if length else None
        headers = {}
        for key in ("Content-Type", "Authorization"):
            if key in self.headers:
                headers[key] = self.headers[key]
        req = Request(target, data=body, headers=headers, method=self.command)
        try:
            with _open(req, timeout=120) as resp:
                data = resp.read()
                self.send_response(resp.status)
                self._send_cors()
                for k, v in resp.headers.items():
                    if k.lower() not in ("transfer-encoding", "connection"):
                        self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)
        except HTTPError as e:
            err_body = e.read()
            self.send_response(e.code)
            self._send_cors()
            self.send_header("Content-Type", e.headers.get("Content-Type", "application/json"))
            self.end_headers()
            self.wfile.write(err_body)
        except URLError as e:
            self.send_response(502)
            self._send_cors()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            msg = (
                f'{{"detail":"Backend unreachable for {path_only}. '
                f'Run: python scripts/start_dev.py ({e.reason})"}}'
            ).encode()
            self.wfile.write(msg)
        except Exception as e:
            self.send_response(502)
            self._send_cors()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            msg = f'{{"detail":"Proxy error: {e}"}}'.encode()
            self.wfile.write(msg)
        return True

    def do_GET(self):
        if self._proxy():
            return
        path = self.path.split("?")[0]
        if path.startswith("/uploads/"):
            rel = path[len("/uploads/") :]
            file_path = os.path.normpath(os.path.join(UPLOADS_DIR, rel.replace("/", os.sep)))
            if file_path.startswith(os.path.normpath(UPLOADS_DIR)) and os.path.isfile(file_path):
                with open(file_path, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)
            return
        if path == "/":
            path = "/index.html"
        file_path = os.path.normpath(os.path.join(ROOT, path.lstrip("/")))
        if not file_path.startswith(os.path.normpath(ROOT)) or not os.path.isfile(file_path):
            self.send_error(404)
            return
        ext = os.path.splitext(file_path)[1].lower()
        ctype = {
            ".html": "text/html",
            ".js": "application/javascript",
            ".css": "text/css",
        }.get(ext, "application/octet-stream")
        with open(file_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if not self._proxy():
            self.send_error(404)


def _check_backends() -> bool:
    ok = True
    for name, base in [("auth", AUTH_BACKEND), ("submissions", SUB_BACKEND)]:
        try:
            with _open(Request(f"{base.rstrip('/')}/health"), timeout=3) as r:
                if r.status != 200:
                    ok = False
                    print(f"  WARN: {name} {base}/health -> HTTP {r.status}")
        except Exception as e:
            ok = False
            print(f"  WARN: {name} not reachable at {base} ({e})")
    return ok


def main():
    os.chdir(ROOT)
    print("Checking backends...")
    if not _check_backends():
        print("\nStart all services with:  python scripts/start_dev.py")
        print("(Do not use plain http.server on port 8080.)\n")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Serving UI + API proxy at http://localhost:{PORT}")
    print(f"  /api/auth/*       -> {AUTH_BACKEND}")
    print(f"  /api/submissions/* -> {SUB_BACKEND}")
    print("Ensure auth (:8001) and submissions (:8002) are running.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()
