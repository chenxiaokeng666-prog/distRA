"""Inter-land network and country federation protocol for distRA.

Pure-stdlib HTTP+JSON server and client enabling separate distRA lands (Arazi)
to announce their Country (Ulke) allegiance, discover peers, inspect remote
rooms, and transfer Evrak documents across the network.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .kernel import DistraKernel, KernelError
from .ontology import NodeType, OntologyError


class NetworkError(RuntimeError):
    """Raised when a remote distRA peer request fails."""


def _make_handler(kernel: DistraKernel) -> type[BaseHTTPRequestHandler]:
    class DistraNetHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # Keep daemon output clean

        def _send_json(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            try:
                if self.path == "/api/v1/identity":
                    countries = [c.to_dict() for c in kernel.list_children(None, NodeType.ULKE)]
                    lands = []
                    for c in countries:
                        lands.extend(
                            a.to_dict() for a in kernel.list_children(c["id"], NodeType.ARAZI)
                        )
                    self._send_json(200, {"countries": countries, "lands": lands})
                    return

                if self.path.startswith("/api/v1/ls?path="):
                    target = urllib.parse.unquote(self.path.split("path=", 1)[1])
                    pid = None if target == "/" else kernel.resolve_path(target).id
                    items = [n.to_dict() for n in kernel.list_children(pid)]
                    self._send_json(200, {"path": target, "items": items})
                    return

                if self.path.startswith("/api/v1/evrak?path="):
                    target = urllib.parse.unquote(self.path.split("path=", 1)[1])
                    evrak = kernel.resolve_path(target)
                    content = kernel.read_evrak(evrak.id)
                    self._send_json(200, {"evrak": evrak.to_dict(), "content": content})
                    return

                self._send_json(404, {"error": "Endpoint not found"})
            except (KernelError, OntologyError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})

        def do_POST(self) -> None:  # noqa: N802
            try:
                data = self._read_json()
                if self.path == "/api/v1/evrak/receive":
                    parent = kernel.resolve_path(data["parent_path"])
                    evrak = kernel.write_evrak(
                        parent.id,
                        data["evrak_name"],
                        data["content"],
                        owner=data.get("actor", "remote-peer"),
                    )
                    self._send_json(200, {"received": evrak.to_dict()})
                    return

                self._send_json(404, {"error": "Endpoint not found"})
            except (KernelError, OntologyError, KeyError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})

    return DistraNetHandler


class DistraNetServer:
    """Threaded HTTP+JSON federation server for a distRA land."""

    def __init__(self, kernel: DistraKernel, host: str = "127.0.0.1", port: int = 7474) -> None:
        self.kernel = kernel
        self.httpd = ThreadingHTTPServer((host, port), _make_handler(kernel))
        self.host, self.port = self.httpd.server_address[:2]
        self._thread: threading.Thread | None = None

    def start_background(self) -> None:
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    def serve_forever(self) -> None:
        self.httpd.serve_forever()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class DistraNetClient:
    """Client for talking to remote distRA lands over HTTP+JSON."""

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path: str) -> dict[str, Any]:
        req = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise NetworkError(f"Uzak araziye ulaşılamadı ({self.base_url}): {exc}") from exc

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise NetworkError(f"Uzak araziye gönderilemedi ({self.base_url}): {exc}") from exc

    def identity(self) -> dict[str, Any]:
        return self._get("/api/v1/identity")

    def ls(self, path: str = "/") -> list[dict[str, Any]]:
        encoded = urllib.parse.quote(path, safe="/")
        return self._get(f"/api/v1/ls?path={encoded}")["items"]

    def send_evrak(
        self,
        kernel: DistraKernel,
        local_evrak_path: str,
        remote_parent_path: str,
        *,
        actor: str,
    ) -> dict[str, Any]:
        """Send a local Evrak document to a remote land's Masa or Dosya."""
        evrak = kernel.resolve_path(local_evrak_path)
        content = kernel.read_evrak(evrak.id)
        return self._post(
            "/api/v1/evrak/receive",
            {
                "parent_path": remote_parent_path,
                "evrak_name": evrak.name,
                "content": content,
                "actor": actor,
            },
        )
