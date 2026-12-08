"""
CodeAlpha M1 - Task 1: Simple URL Shortener

Primary mode: Flask (per task requirement)  -> python app.py
Fallback:     stdlib HTTP server (zero deps)  -> runs automatically if Flask is not installed.

Run:
  pip install -r requirements.txt
  python app.py

Env:
  HOST (default 127.0.0.1)
  PORT (default 5000)
  BASE_URL (optional, e.g. http://localhost:5000)
  DATA_DIR (optional)
"""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import string
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "5000"))
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent / "data"))
DB_PATH = DATA_DIR / "urls.json"
LOG_PATH = DATA_DIR / "app.log"
CODE_ALPHABET = string.ascii_letters + string.digits
CODE_LEN = 7
MAX_URL_LEN = 2048
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{4,32}$")

DATA_DIR.mkdir(parents=True, exist_ok=True)


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("urlshortener")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if logger.handlers:
        return logger
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s", "%Y-%m-%dT%H:%M:%S%z")
    fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
    fh.setLevel(logging.INFO)
    fh.setFormatter(fmt)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    import queue
    from logging.handlers import QueueHandler, QueueListener
    q: "queue.Queue[logging.LogRecord]" = queue.Queue(maxsize=1000)
    logger.addHandler(QueueHandler(q))
    listener = QueueListener(q, fh, ch, respect_handler_level=True)
    listener.daemon = True
    listener.start()
    logger._listener = listener  # type: ignore[attr-defined]
    return logger


log = setup_logging()


class URLStore:
    """Small JSON-file DB (persistent mapping). Thread-safe."""

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._data: dict[str, dict] = {"codes": {}, "urls": {}}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._data["codes"] = raw.get("codes", {}) or {}
                self._data["urls"] = raw.get("urls", {}) or {}
        except Exception as e:
            log.error("store_load_failed error=%s", e)
            backup = self.path.with_suffix(".corrupt.json")
            try:
                self.path.replace(backup)
                log.warning("store_corrupt_backup path=%s", backup)
            except Exception:
                pass

    def _persist(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def get_by_code(self, code: str) -> dict | None:
        with self._lock:
            rec = self._data["codes"].get(code)
            return dict(rec) if rec else None

    def get_by_url(self, url: str) -> dict | None:
        with self._lock:
            code = self._data["urls"].get(url)
            rec = self._data["codes"].get(code) if code else None
            return dict(rec) if rec else None

    def create(self, url: str, code: str) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        rec = {"code": code, "url": url, "created_at": now, "hits": 0}
        with self._lock:
            if code in self._data["codes"]:
                raise KeyError("code_exists")
            self._data["codes"][code] = rec
            self._data["urls"][url] = code
            self._persist()
            return dict(rec)

    def increment_hit(self, code: str) -> None:
        with self._lock:
            rec = self._data["codes"].get(code)
            if rec:
                rec["hits"] = int(rec.get("hits", 0)) + 1
                self._persist()

    def stats(self) -> dict:
        with self._lock:
            return {"total_links": len(self._data["codes"])}


store = URLStore(DB_PATH)


def is_valid_url(url: str) -> bool:
    if not isinstance(url, str):
        return False
    url = url.strip()
    if not url or len(url) > MAX_URL_LEN or any(c.isspace() for c in url):
        return False
    try:
        p = urlsplit(url)
    except Exception:
        return False
    if p.scheme not in ("http", "https") or not p.netloc:
        return False
    host = p.hostname or ""
    if not host or ("." not in host and host not in ("localhost",)):
        return False
    return True


def generate_code(length: int = CODE_LEN) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def make_short_url(code: str, host_header: str | None = None) -> str:
    if BASE_URL:
        return f"{BASE_URL}/{code}"
    host = host_header or f"{HOST}:{PORT}"
    return f"http://{host}/{code}"


def shorten(url: str, host_header: str | None = None) -> tuple[dict, int]:
    url = (url or "").strip()
    if not url:
        return {"error": "missing_url", "message": "Field 'url' is required."}, 400
    if not is_valid_url(url):
        return {"error": "invalid_url", "message": "Provide a valid absolute http/https URL (max 2048 chars)."}, 400

    existing = store.get_by_url(url)
    if existing:
        log.info("shorten_existing code=%s", existing["code"])
        return {
            "short_code": existing["code"],
            "short_url": make_short_url(existing["code"], host_header),
            "original_url": existing["url"],
            "created_at": existing.get("created_at"),
        }, 200

    code = None
    for _ in range(10):
        candidate = generate_code()
        if not store.get_by_code(candidate):
            code = candidate
            break
    if code is None:
        return {"error": "code_generation_failed", "message": "Could not generate unique code."}, 500
    try:
        rec = store.create(url, code)
    except Exception as e:
        log.error("shorten_store_failed error=%s", e)
        return {"error": "storage_error", "message": "Failed to store URL mapping."}, 500
    log.info("shorten_created code=%s", code)
    return {
        "short_code": rec["code"],
        "short_url": make_short_url(code, host_header),
        "original_url": rec["url"],
        "created_at": rec["created_at"],
    }, 201


def resolve_code(code: str) -> dict | None:
    if not code or not CODE_RE.match(code):
        return None
    return store.get_by_code(code)


# -------------------- Flask app (primary) --------------------
def create_flask_app():
    from flask import Flask, jsonify, redirect, render_template, request

    app = Flask(__name__)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", **store.stats()})

    @app.post("/api/shorten")
    def api_shorten():
        data = request.get_json(silent=True)
        if data is None or not isinstance(data, dict):
            return jsonify({"error": "invalid_json", "message": "Request body must be a JSON object."}), 400
        payload, status = shorten(data.get("url", ""), request.host)
        return jsonify(payload), status

    @app.get("/api/urls/<code>")
    def api_info(code: str):
        rec = resolve_code(code)
        if not rec:
            return jsonify({"error": "not_found", "message": "Short URL not found."}), 404
        return jsonify({
            "short_code": rec["code"],
            "short_url": make_short_url(rec["code"], request.host),
            "original_url": rec["url"],
            "created_at": rec.get("created_at"),
            "hits": rec.get("hits", 0),
        })

    @app.get("/<code>")
    def redirect_code(code: str):
        rec = resolve_code(code)
        if not rec:
            return jsonify({"error": "not_found", "message": "Short URL not found."}), 404
        try:
            store.increment_hit(code)
        except Exception as e:
            log.warning("hit_increment_failed code=%s error=%s", code, e)
        log.info("redirect code=%s", code)
        return redirect(rec["url"], code=302)

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify({"error": "not_found", "message": "Not found."}), 404

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return jsonify({"error": "method_not_allowed", "message": "Method not allowed."}), 405

    @app.errorhandler(500)
    def server_error(_e):
        return jsonify({"error": "internal_error", "message": "Internal server error."}), 500

    return app


# -------------------- Stdlib fallback (zero deps) --------------------
def run_stdlib():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        server_version = "CodeAlphaURLShortener/1.0"

        def log_message(self, fmt: str, *args) -> None:
            log.info("http %s", fmt % args)

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, status: int, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length < 0 or length > 1024 * 64:
                return None
            raw = self.rfile.read(length) if length else b""
            if not raw:
                return {}
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception:
                return None
            return data if isinstance(data, dict) else None

        def do_GET(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path in ("/", "/index.html"):
                idx = Path(__file__).resolve().parent / "templates" / "index.html"
                if idx.exists():
                    return self._send_html(200, idx.read_text(encoding="utf-8"))
                return self._send_json(200, {"message": "URL Shortener API"})
            if path == "/api/health":
                return self._send_json(200, {"status": "ok", **store.stats()})
            if path.startswith("/api/urls/"):
                code = path[len("/api/urls/"):]
                rec = resolve_code(code)
                if not rec:
                    return self._send_json(404, {"error": "not_found", "message": "Short URL not found."})
                return self._send_json(200, {
                    "short_code": rec["code"], "short_url": make_short_url(rec["code"], self.headers.get("Host")),
                    "original_url": rec["url"], "created_at": rec.get("created_at"), "hits": rec.get("hits", 0),
                })
            code = path.lstrip("/")
            rec = resolve_code(code)
            if not rec:
                return self._send_json(404, {"error": "not_found", "message": "Short URL not found."})
            try:
                store.increment_hit(code)
            except Exception as e:
                log.warning("hit_increment_failed code=%s error=%s", code, e)
            log.info("redirect code=%s", code)
            self.send_response(302)
            self.send_header("Location", rec["url"])
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path != "/api/shorten":
                return self._send_json(404, {"error": "not_found", "message": "Endpoint not found."})
            data = self._read_json()
            if data is None:
                return self._send_json(400, {"error": "invalid_json", "message": "Request body must be a JSON object."})
            payload, status = shorten(data.get("url", ""), self.headers.get("Host"))
            return self._send_json(status, payload)

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    log.info("server_start mode=stdlib host=%s port=%s db=%s", HOST, PORT, DB_PATH)
    print(f"URL Shortener (stdlib fallback) running on http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        log.info("server_stop")


def run() -> None:
    try:
        import flask  # noqa: F401
        app = create_flask_app()
        log.info("server_start mode=flask host=%s port=%s db=%s", HOST, PORT, DB_PATH)
        print(f"URL Shortener (Flask) running on http://{HOST}:{PORT}")
        # threaded=True for simple concurrent handling; debug off for production-ready default
        app.run(host=HOST, port=PORT, debug=False, threaded=True)
    except ImportError:
        log.warning("flask_not_installed falling_back_to_stdlib")
        run_stdlib()


if __name__ == "__main__":
    run()
