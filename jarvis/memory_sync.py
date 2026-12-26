"""Lightweight Home Memory Sync server & JSON bundle exporter for iPhone J.A.R.V.I.S. PWA."""

from __future__ import annotations

import json
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from .config import JarvisConfig
from .memory import append_memory, load_chat_history, load_memories


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def export_memory_bundle(cfg: JarvisConfig) -> Dict[str, Any]:
    """Export profile, SQLite memories, and recent chat history as JSON for iPhone."""
    memories = load_memories(limit=60)
    history = load_chat_history(limit=24)
    return {
        "user_name": cfg.user_name,
        "user_profile": cfg.user_profile,
        "preferred_language": cfg.preferred_language,
        "memories": [
            {"category": m.get("category", "fact"), "content": m.get("content", ""), "ts": m.get("ts", "")}
            for m in memories
            if m.get("content")
        ],
        "history": [
            {"role": h.get("role", "user"), "content": str(h.get("content", ""))[:1200]}
            for h in history
            if h.get("content")
        ],
    }


class HomeMemorySyncServer:
    """CORS-enabled HTTP server exposing GET/POST /memory with Bearer token auth."""

    def __init__(self, get_config, port: int = 8765, token: str = "") -> None:
        self._get_config = get_config
        self.port = port
        self.token = token or secrets.token_urlsafe(12)
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def is_running(self) -> bool:
        return self._server is not None

    def start(self) -> str:
        if self._server is not None:
            return f"http://{get_lan_ip()}:{self.port}"

        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002
                return

            def _cors(self) -> None:
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

            def do_OPTIONS(self):  # noqa: N802
                self.send_response(204)
                self._cors()
                self.end_headers()

            def _authed(self) -> bool:
                auth = self.headers.get("Authorization", "")
                return auth == f"Bearer {parent.token}"

            def do_GET(self):  # noqa: N802
                if self.path.split("?")[0] != "/memory":
                    self.send_response(404)
                    self._cors()
                    self.end_headers()
                    return
                if not self._authed():
                    self.send_response(401)
                    self._cors()
                    self.end_headers()
                    self.wfile.write(b'{"error":"Unauthorized"}')
                    return
                bundle = export_memory_bundle(parent._get_config())
                raw = json.dumps(bundle, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self._cors()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):  # noqa: N802
                if self.path.split("?")[0] != "/memory":
                    self.send_response(404)
                    self._cors()
                    self.end_headers()
                    return
                if not self._authed():
                    self.send_response(401)
                    self._cors()
                    self.end_headers()
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0") or 0)
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                    cfg = parent._get_config()
                    added = 0
                    for item in body.get("memories") or []:
                        c = str(item.get("content", "")).strip()
                        cat = str(item.get("category", "mobile")).strip() or "mobile"
                        if c:
                            append_memory(cfg, c, category=cat)
                            added += 1
                    self.send_response(200)
                    self._cors()
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"ok": True, "added": added}).encode("utf-8"))
                except Exception as exc:
                    self.send_response(400)
                    self._cors()
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": str(exc)}).encode("utf-8"))

        self._server = ThreadingHTTPServer(("0.0.0.0", self.port), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, name="JarvisMemorySync", daemon=True)
        self._thread.start()
        return f"http://{get_lan_ip()}:{self.port}"

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
            self._thread = None
