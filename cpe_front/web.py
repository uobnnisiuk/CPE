"""Loopback console. Identity and acting scope come exclusively from the server session."""
import fcntl
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import parse_qsl

from cpe.plant import Halt, decode, digest, encode, read, require, save_new

GRANTS = {"alice": ["client", "owner"], "bob": ["client"], "management": ["owner"]}
STATIC = Path(__file__).parent/"static"
TYPES = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
         "style.css": "text/css; charset=utf-8", "icon.svg": "image/svg+xml"}
LIFETIME = 8*3600
MAX_BODY = 3_000_000  # a 2 MB attachment encoded in base64 plus the draft


def initialize(root):
    """Provision a new private trial installation. Keep only token digests on disk."""
    root = Path(root)
    require(".cpe" not in root.resolve().parts, "専用の新規ディレクトリを指定してください。")
    root.mkdir(mode=0o700, parents=True)
    tokens = {actor: secrets.token_urlsafe(32) for actor in GRANTS}
    path = root/"access.json"
    save_new(path, encode(dict(version=1, grants=GRANTS,
                               keys={a: digest(t.encode()) for a, t in tokens.items()})))
    path.chmod(0o600)
    return tokens


def credentials(root):
    path = root/"access.json"
    for item in (root, path):
        require(not item.is_symlink() and item.stat().st_uid == os.getuid()
                and item.stat().st_mode & 0o077 == 0, "専用領域の所有者または権限を確認してください。")
    installation = decode(read(path))
    keys = installation["keys"]
    require(installation["version"] == 1 and installation["grants"] == GRANTS
            and keys.keys() == GRANTS.keys()
            and all(re.fullmatch("[a-f0-9]{64}", key) for key in keys.values())
            and len(set(keys.values())) == len(keys), "認証設定が不正です。")
    return keys


class Rejected(Exception):
    """Only these HTTP diagnostics and client-facing service errors reach the caller."""


def check(condition, status=400, message="リクエストを確認してください。"):
    if not condition:
        raise Rejected(status, message)


class Sessions:
    def __init__(self, keys):
        self.keys = keys
        self.active = {}
        self.lock = threading.Lock()

    def access(self, sid, route, csrf, data):
        with self.lock:
            now = time.monotonic()
            for stale in [k for k, (end, _) in self.active.items() if end <= now]:
                del self.active[stale]
            if route == "/api/login":
                check(data.keys() == {"token", "role"} and type(data["token"]) is str)
                hashed = digest(data["token"].encode())
                actor = next((a for a, key in self.keys.items() if secrets.compare_digest(key, hashed)), None)
                check(actor, 401, "アクセスキーを確認してください。")
                check(len(self.active) < 256, 429, "同時接続の上限です。")
                expiry = now+LIFETIME
            else:
                check(sid in self.active, 401, "ログインしてください。")
                expiry, session = self.active[sid]
                if route != "/api/session":
                    check(csrf == session["csrf"], 403, "操作権限が変わりました。画面を再読込してください。")
                if route == "/api/logout":
                    check(not data)
                    del self.active[sid]
                    return {}, ""
                if route != "/api/switch":
                    return session, None
                check(data.keys() == {"role"})
                actor = session["actor"]
            check(data["role"] in GRANTS[actor], 403, "この立場での操作権限がありません。")
            self.active.pop(sid, None)
            token = secrets.token_urlsafe(32)
            session = dict(actor=actor, roles=GRANTS[actor], role=data["role"], csrf=secrets.token_urlsafe(32))
            self.active[token] = expiry, session
            return session, token


class Console(ThreadingHTTPServer):
    daemon_threads = False  # drain admitted requests before closing the worker
    service = None
    root_fd = None

    def server_close(self):
        super().server_close()
        if self.root_fd is not None:
            try:
                if self.service is not None:
                    self.service.close()
            finally:
                os.close(self.root_fd)
                self.root_fd = None


def make_server(root, port=0, *, service=None, lanes=True):
    """Lock the installation before constructing the service (which may start a worker)."""
    root = Path(root)
    keys = credentials(root)
    fd = os.open(root/"console.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        server = Console(("127.0.0.1", port), Handler)
    except BaseException:
        os.close(fd)
        raise
    server.root_fd = fd
    try:
        server.authority = f"127.0.0.1:{server.server_port}"
        server.cookie = f"cpe31_{server.server_port}"
        server.sessions = Sessions(keys)
        if service is None:
            from .service import Service
            service = Service(root, lanes=lanes)
        server.service = service
        return server
    except BaseException:
        server.server_close()
        raise


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    server_version = "CPE"
    sys_version = ""

    def log_message(self, *args):
        pass  # never record a request line, cookie or input in the server log

    def reply(self, status, payload, content_type=None, cookie=None, filename=None):
        if content_type is None:
            content_type = "application/json; charset=utf-8"
            payload = encode(payload)
        self.send_response(status)
        self.send_header("X-CPE-Protocol", "1")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if cookie is not None:
            end = "" if cookie else "; Max-Age=0"
            self.send_header("Set-Cookie", f"{self.server.cookie}={cookie}; Path=/api; HttpOnly; SameSite=Strict{end}")
        if filename is not None:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": "利用できないリクエストです。"})

    def header(self, key):
        values = self.headers.get_all(key, [])
        check(len(values) <= 1)
        return values[0] if values else None

    def dispatch(self):
        check(self.header("Host") == self.server.authority, 403, "接続先を確認してください。")
        origin = self.header("Origin")
        post = self.command == "POST"
        check((not post and origin is None) or origin == "http://"+self.server.authority,
              403, "同じ画面から操作してください。")
        check(self.header("Transfer-Encoding") is None)
        route, _, query = self.path.partition("?")
        static = "index.html" if route == "/" else route[1:]
        if not post and route.startswith("/") and static in TYPES:
            return self.reply(200, read(STATIC/static), TYPES[static])
        routes = ("/api/login", "/api/switch", "/api/logout", "/api/action") if post else (
            "/api/session", "/api/state", "/api/download")
        check(route in routes, 404, "指定した機能はありません。")
        try:
            params = parse_qsl(query, max_num_fields=2, keep_blank_values=True, strict_parsing=True, errors="strict")
        except ValueError:
            raise Rejected(400, "照会条件が不正です。") from None
        args = dict(params)
        check(len(args) == len(params))
        ids = args.get("id")
        if ids is not None:
            check(re.fullmatch("[a-zA-Z0-9_-]{1,128}", ids))
        data = {}
        if post:
            check(not args and self.header("Content-Type") and self.headers.get_content_type() == "application/json",
                  415, "JSON形式で送信してください。")
            length = self.header("Content-Length") or ""
            check(re.fullmatch("[0-9]{1,8}", length) and 0 < int(length) <= MAX_BODY, 413, "送信サイズが不正です。")
            raw = self.rfile.read(int(length))
            check(len(raw) == int(length))
            try:
                data = decode(raw)
                # Validate without indentation, which may amplify a deeply nested payload.
                json.dumps(data, allow_nan=False, ensure_ascii=False).encode()
            except (Halt, ValueError, RecursionError):
                raise Rejected(400, "JSONを読み取れませんでした。") from None
            check(type(data) is dict and data.keys().isdisjoint({"actor", "roles", "csrf"}))
            check(route != "/api/action" or "role" not in data)
        cookies = SimpleCookie()
        try:
            cookies.load(self.header("Cookie") or "")
        except CookieError:
            raise Rejected(400, "セッションを確認してください。") from None
        key = cookies.get(self.server.cookie)
        session, new = self.server.sessions.access(key.value if key else None, route, self.header("X-CSRF"), data)
        if route in ("/api/session", "/api/login", "/api/logout", "/api/switch"):
            check(not args)
            return self.reply(200, session, cookie=new)
        actor, role = session["actor"], session["role"]
        service = self.server.service
        if route == "/api/state":
            check(args.keys() <= {"id"})
            result = service.state(actor, role, ids)
        elif route == "/api/action":
            result = service.action(actor, role, data)
        else:
            check(role == "client", 403, "クライアント権限が必要です。")
            check(args.keys() == {"id", "version"} and re.fullmatch("[1-9][0-9]{0,8}", args["version"]))
            name, blob = service.download(actor, role, ids, int(args["version"]))
            check(re.fullmatch(r"[A-Za-z0-9_-]{1,128}\.(zip|json)", name))
            return self.reply(200, blob, "application/octet-stream", filename=name)
        self.reply(200, result)

    def do_GET(self):
        try:
            self.dispatch()
        except Rejected as exc:
            self.reply(exc.args[0], {"error": exc.args[1]})
        except Halt as exc:
            self.reply(409, {"error": str(exc)})
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception:
            self.reply(500, {"error": "処理に失敗しました。状態を確認してください。"})

    do_POST = do_GET
