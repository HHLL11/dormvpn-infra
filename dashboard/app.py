"""Private, read-only DormVPN dashboard. Standard library only."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import mimetypes
import secrets
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
AUTH = ROOT / "private" / "dashboard-auth.json"
SNAPSHOT = ROOT / "private" / "dashboard-live.json"
SESSION_SECONDS = 8 * 3600


def verify_password(password: str, config: dict) -> bool:
    try:
        salt = bytes.fromhex(config["salt"])
        expected = bytes.fromhex(config["hash"])
        rounds = int(config["rounds"])
        if not 200_000 <= rounds <= 2_000_000:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
        return hmac.compare_digest(actual, expected)
    except (KeyError, ValueError, TypeError):
        return False


class DashboardServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, address, handler, auth_path=AUTH, snapshot_path=SNAPSHOT, secure_cookie=False):
        super().__init__(address, handler)
        self.auth_path = Path(auth_path)
        self.snapshot_path = Path(snapshot_path)
        self.secure_cookie = secure_cookie
        self.sessions: dict[str, float] = {}
        self.failures: dict[str, list[float]] = {}


class Handler(BaseHTTPRequestHandler):
    server: DashboardServer

    def log_message(self, format, *args):
        # Do not log paths, cookies, request bodies or personal use details.
        pass

    def headers_common(self, content_type="application/json; charset=utf-8", length=0):
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")

    def reply(self, status: int, body: object, cookie=None):
        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(status)
        self.headers_common(length=len(raw))
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(raw)

    def session_token(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
            token = jar["dormvpn_session"].value
        except (KeyError, ValueError):
            return None
        expiry = self.server.sessions.get(token, 0)
        if expiry <= time.time():
            self.server.sessions.pop(token, None)
            return None
        return token

    def cookie(self, token="", max_age=0):
        cookie = f"dormvpn_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={max_age}"
        if self.server.secure_cookie:
            cookie += "; Secure"
        return cookie

    def valid_origin(self):
        origin = self.headers.get("Origin")
        if not origin:
            return False
        parsed = urlsplit(origin)
        return parsed.scheme in ("http", "https") and parsed.netloc == self.headers.get("Host")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/snapshot":
            if not self.session_token():
                return self.reply(401, {"error": "unauthorized"})
            try:
                data = json.loads(self.server.snapshot_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return self.reply(503, {"error": "snapshot-unavailable"})
            return self.reply(200, data)
        if path == "/api/session":
            return self.reply(200, {"authenticated": bool(self.session_token())})
        files = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js",
                 "/aws_view.js": "aws_view.js",
                 "/style.css": "style.css", "/manifest.webmanifest": "manifest.webmanifest",
                 "/sw.js": "sw.js", "/icon.svg": "icon.svg"}
        name = files.get(path)
        if not name:
            return self.reply(404, {"error": "not-found"})
        raw = (STATIC / name).read_bytes()
        media = mimetypes.guess_type(name)[0] or "application/octet-stream"
        if name.endswith(".js"):
            media = "text/javascript"
        self.send_response(200)
        self.headers_common(media + "; charset=utf-8", len(raw))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/api/login", "/api/logout"):
            return self.reply(404, {"error": "not-found"})
        if not self.valid_origin():
            return self.reply(403, {"error": "origin-denied"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if size < 0 or size > 4096:
            return self.reply(413, {"error": "invalid-size"})
        raw = self.rfile.read(size)
        if path == "/api/logout":
            token = self.session_token()
            if token:
                self.server.sessions.pop(token, None)
            return self.reply(200, {"ok": True}, self.cookie())
        ip = self.client_address[0]
        recent = [t for t in self.server.failures.get(ip, []) if time.time() - t < 900]
        if len(recent) >= 5:
            return self.reply(429, {"error": "rate-limited"})
        try:
            submitted = json.loads(raw)
            password = submitted["password"]
            config = json.loads(self.server.auth_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError, TypeError):
            return self.reply(401, {"error": "invalid-credentials"})
        if not isinstance(password, str) or not verify_password(password, config):
            recent.append(time.time())
            self.server.failures[ip] = recent
            return self.reply(401, {"error": "invalid-credentials"})
        self.server.failures.pop(ip, None)
        token = secrets.token_urlsafe(32)
        self.server.sessions[token] = time.time() + SESSION_SECONDS
        return self.reply(200, {"ok": True}, self.cookie(token, SESSION_SECONDS))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--secure-cookie", action="store_true", help="use behind approved HTTPS proxy")
    args = parser.parse_args()
    if not AUTH.is_file():
        parser.error("dedicated dashboard password is not initialized")
    server = DashboardServer(("127.0.0.1", args.port), Handler, secure_cookie=args.secure_cookie)
    print(f"DormVPN dashboard listening on http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
