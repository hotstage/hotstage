"""mitmproxy addon for the protocol capture spike (unit P1-01).

Writes every HTTP exchange and every WebSocket message to raw JSON-lines
files, one file per listen port (one port per runner slot), under the
directory in the HS_RAW environment variable. The raw files hold live
credentials: HS_RAW must be outside the repository and mode 0700. Only
tools/sanitise reads them.

Run with mitmdump -s capture_addon.py (see tools/proxy.sh). Uses only
mitmproxy's documented addon API: the response, error, websocket_message
and websocket_end events, flow.client_conn.sockname and
flow.websocket.messages.
"""

import base64
import hashlib
import json
import os
import threading
import time
from pathlib import Path

# Bodies larger than this, or binary bodies that aren't text, are kept as a
# size and SHA-256 only (action tarballs, image layers).
MAX_KEPT = 4 * 1024 * 1024


def _body(content, ctype):
    if content is None:
        return None
    if len(content) > MAX_KEPT:
        return {"omitted": "too-large", "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        if "gzip" in ctype or "octet-stream" in ctype or "tar" in ctype or "zip" in ctype:
            return {"omitted": "binary", "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        return {"base64": base64.b64encode(content).decode()}
    return {"text": text}


def _headers(h):
    return [[k, v] for k, v in h.items(multi=True)]


class Capture:
    def __init__(self):
        self.dir = Path(os.environ["HS_RAW"])
        if self.dir.stat().st_mode & 0o077:
            raise RuntimeError("HS_RAW must be mode 0700")
        self.lock = threading.Lock()
        self.files = {}
        self.seq = 0
        self.ws_seen = {}

    def _write(self, port, rec):
        with self.lock:
            self.seq += 1
            rec["seq"] = self.seq
            f = self.files.get(port)
            if f is None:
                path = self.dir / f"flows-{port}.jsonl"
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                f = self.files[port] = os.fdopen(fd, "a", encoding="utf-8")
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            f.flush()

    @staticmethod
    def _port(flow):
        sock = flow.client_conn.sockname
        return sock[1] if sock else 0

    def _http(self, flow, kind):
        req = flow.request
        rec = {
            "kind": kind,
            "id": flow.id,
            "t_request": req.timestamp_start,
            "t_end": time.time(),
            "client": list(flow.client_conn.peername or []),
            "request": {
                "method": req.method,
                "url": req.pretty_url,
                "http_version": req.http_version,
                "headers": _headers(req.headers),
                "body": _body(req.raw_content, req.headers.get("content-type", "")),
            },
        }
        if flow.response is not None:
            resp = flow.response
            rec["response"] = {
                "status": resp.status_code,
                "reason": resp.reason,
                "http_version": resp.http_version,
                "headers": _headers(resp.headers),
                "body": _body(resp.raw_content, resp.headers.get("content-type", "")),
                "t_start": resp.timestamp_start,
                "t_end": resp.timestamp_end,
            }
        if flow.error is not None:
            rec["error"] = flow.error.msg
        if flow.websocket is not None:
            rec["websocket"] = True
        self._write(self._port(flow), rec)

    # HTTP exchanges, including the upgrade request of a WebSocket.
    def response(self, flow):
        self._http(flow, "http")

    def error(self, flow):
        self._http(flow, "http-error")

    # WebSocket messages are written as they arrive, so a connection that is
    # still open when the proxy stops is not lost.
    def websocket_message(self, flow):
        msg = flow.websocket.messages[-1]
        content = msg.content
        if msg.is_text:
            payload = {"text": content.decode("utf-8", errors="replace")}
        else:
            payload = {"base64": base64.b64encode(content).decode()}
        self._write(
            self._port(flow),
            {
                "kind": "ws-message",
                "id": flow.id,
                "url": flow.request.pretty_url,
                "from_client": msg.from_client,
                "t": msg.timestamp,
                "payload": payload,
            },
        )

    def websocket_end(self, flow):
        self._write(
            self._port(flow),
            {
                "kind": "ws-end",
                "id": flow.id,
                "url": flow.request.pretty_url,
                "t": time.time(),
                "close_code": flow.websocket.close_code,
                "close_reason": flow.websocket.close_reason,
                "messages": len(flow.websocket.messages),
            },
        )

    def done(self):
        with self.lock:
            for f in self.files.values():
                f.close()


addons = [Capture()]
