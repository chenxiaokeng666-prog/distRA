"""Spatial Desktop GUI for distRA driven by `allowed_children_for`.

Zero-dependency pure-stdlib HTTP server rendering an interactive spatial
desktop shell where right-clicking anywhere only offers valid node types for
that exact space.
"""

from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .kernel import DistraKernel, KernelError
from .ontology import NodeType, OntologyError

GUI_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>distRA Spatial Desktop</title>
  <style>
    :root {
      --bg: #0b0f17;
      --panel: #131a26;
      --card: #182233;
      --border: #25334a;
      --text: #e6edf7;
      --muted: #8ea1bd;
      --accent: #5eead4;
      --blue: #60a5fa;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: Inter, system-ui, sans-serif; background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; }
    header { display: flex; align-items: center; justify-content: space-between; padding: 12px 20px; background: var(--panel); border-bottom: 1px solid var(--border); gap: 12px; }
    .brand { font-weight: 700; color: var(--accent); letter-spacing: -0.02em; }
    .breadcrumbs { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; font-size: 13px; }
    .crumb { background: var(--card); border: 1px solid var(--border); color: var(--text); padding: 4px 10px; border-radius: 6px; cursor: pointer; }
    .crumb:hover { border-color: var(--accent); }
    main { flex: 1; display: grid; grid-template-columns: 1fr 300px; min-height: 0; }
    .canvas { padding: 20px; overflow-y: auto; position: relative; }
    .toolbar { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; align-items: center; }
    .new-btn { background: rgba(94,234,212,0.12); color: var(--accent); border: 1px solid rgba(94,234,212,0.4); padding: 6px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 600; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 12px; }
    .node-card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; cursor: pointer; transition: border-color .15s; }
    .node-card:hover { border-color: var(--blue); }
    .node-type { font-size: 11px; text-transform: uppercase; color: var(--accent); font-family: monospace; margin-bottom: 4px; }
    .node-name { font-weight: 600; font-size: 14px; word-break: break-word; }
    .node-owner { font-size: 11px; color: var(--muted); margin-top: 6px; }
    aside { background: var(--panel); border-left: 1px solid var(--border); padding: 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; }
    h3 { margin: 0 0 8px; font-size: 13px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.04em; }
    .list-item { font-size: 13px; padding: 6px 8px; background: var(--card); border-radius: 6px; margin-bottom: 6px; border: 1px solid var(--border); }
    textarea { width: 100%; min-height: 220px; background: #090d14; color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 12px; font-family: monospace; font-size: 13px; }
    #ctx-menu { position: fixed; display: none; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 6px; min-width: 190px; z-index: 999; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }
    .ctx-title { font-size: 11px; color: var(--muted); padding: 4px 10px; }
    .ctx-item { display: block; width: 100%; text-align: left; background: none; border: none; color: var(--text); padding: 7px 10px; border-radius: 6px; cursor: pointer; font-size: 13px; }
    .ctx-item:hover { background: var(--card); color: var(--accent); }
    .hint { font-size: 12px; color: var(--muted); }
  </style>
</head>
<body>
  <header>
    <div class="brand">distRA Spatial Desktop</div>
    <div class="breadcrumbs" id="breadcrumbs"></div>
    <div class="hint">Aktör: <strong id="actor-label"></strong></div>
  </header>
  <main>
    <div class="canvas" id="canvas">
      <div class="toolbar" id="toolbar"></div>
      <div id="content"></div>
    </div>
    <aside>
      <div>
        <h3>Sağ Tık → Yeni Kontratı</h3>
        <div id="allowed-box" class="hint"></div>
      </div>
      <div>
        <h3>Oda Oturumları (Who)</h3>
        <div id="sessions-box" class="hint">Bir odaya girin.</div>
      </div>
      <div>
        <h3>Oda Panosu (Board)</h3>
        <div id="board-box" class="hint">Bir odaya girin.</div>
      </div>
    </aside>
  </main>
  <div id="ctx-menu"></div>

  <script>
    let state = { current_id: null, actor: "egemen" };
    const ctxMenu = document.getElementById("ctx-menu");
    document.getElementById("actor-label").textContent = state.actor;

    async function api(url, opts) {
      const res = await fetch(url, opts);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "API error");
      return data;
    }

    async function load(nodeId = null) {
      state.current_id = nodeId;
      const q = nodeId ? `?node_id=${encodeURIComponent(nodeId)}` : "";
      const data = await api(`/api/gui/state${q}`);
      render(data);
    }

    function render(data) {
      // Breadcrumbs
      const bc = document.getElementById("breadcrumbs");
      bc.innerHTML = "";
      const rootBtn = document.createElement("button");
      rootBtn.className = "crumb";
      rootBtn.textContent = "/ (Ülkeler)";
      rootBtn.onclick = () => load(null);
      bc.appendChild(rootBtn);
      data.ancestors.forEach(a => {
        const b = document.createElement("button");
        b.className = "crumb";
        b.textContent = `${a.node_type}:${a.name}`;
        b.onclick = () => load(a.id);
        bc.appendChild(b);
      });

      // Toolbar (+ New)
      const tb = document.getElementById("toolbar");
      tb.innerHTML = "";
      data.allowed.forEach(t => {
        const btn = document.createElement("button");
        btn.className = "new-btn";
        btn.textContent = `+ Yeni ${t}`;
        btn.onclick = () => createItem(t);
        tb.appendChild(btn);
      });

      document.getElementById("allowed-box").textContent =
        data.allowed.length ? data.allowed.join(", ") : "(Burada yeni öğe açılamaz)";

      // Content area
      const contentEl = document.getElementById("content");
      contentEl.innerHTML = "";
      if (data.current && data.current.node_type === "evrak") {
        const ta = document.createElement("textarea");
        ta.value = data.evrak_content || "";
        const saveBtn = document.createElement("button");
        saveBtn.className = "new-btn";
        saveBtn.style.marginTop = "10px";
        saveBtn.textContent = "Evrakı Kaydet";
        saveBtn.onclick = async () => {
          await api("/api/gui/evrak", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              parent_id: data.current.parent_id,
              name: data.current.name,
              content: ta.value,
              actor: state.actor
            })
          });
          load(data.current.id);
        };
        contentEl.appendChild(ta);
        contentEl.appendChild(saveBtn);
      } else {
        const grid = document.createElement("div");
        grid.className = "grid";
        data.children.forEach(c => {
          const card = document.createElement("div");
          card.className = "node-card";
          card.innerHTML = `<div class="node-type">${c.node_type}</div><div class="node-name">${c.name}</div><div class="node-owner">sahip: ${c.owner}</div>`;
          card.onclick = () => load(c.id);
          grid.appendChild(card);
        });
        contentEl.appendChild(grid);
      }

      // Sessions & Board
      const sb = document.getElementById("sessions-box");
      const bb = document.getElementById("board-box");
      if (data.sessions) {
        sb.innerHTML = data.sessions.length
          ? data.sessions.map(s => `<div class="list-item">${s.actor} [${s.actor_kind}]</div>`).join("")
          : "Aktif oturum yok.";
      } else { sb.textContent = "Bir odaya girin."; }

      if (data.board) {
        bb.innerHTML = data.board.length
          ? data.board.map(m => `<div class="list-item"><strong>${m.actor}</strong> [${m.kind}]: ${m.content}</div>`).join("")
          : "Pano boş.";
      } else { bb.textContent = "Bir odaya girin."; }

      state.allowed = data.allowed;
    }

    async function createItem(nodeType) {
      const name = prompt(`Yeni ${nodeType} adı:`);
      if (!name) return;
      if (nodeType === "evrak") {
        await api("/api/gui/evrak", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ parent_id: state.current_id, name, content: "", actor: state.actor })
        });
      } else {
        await api("/api/gui/create", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ parent_id: state.current_id, node_type: nodeType, name, actor: state.actor })
        });
      }
      load(state.current_id);
    }

    // Native Right-Click Context Menu driven strictly by allowed_children_for
    document.getElementById("canvas").addEventListener("contextmenu", (e) => {
      e.preventDefault();
      ctxMenu.innerHTML = `<div class="ctx-title">Sağ Tık → Yeni</div>`;
      if (!state.allowed || !state.allowed.length) {
        ctxMenu.innerHTML += `<div class="ctx-title">(Burada öğe açılamaz)</div>`;
      } else {
        state.allowed.forEach(t => {
          const item = document.createElement("button");
          item.className = "ctx-item";
          item.textContent = `Yeni ${t}`;
          item.onclick = () => { ctxMenu.style.display = "none"; createItem(t); };
          ctxMenu.appendChild(item);
        });
      }
      ctxMenu.style.left = `${e.clientX}px`;
      ctxMenu.style.top = `${e.clientY}px`;
      ctxMenu.style.display = "block";
    });
    window.addEventListener("click", () => { ctxMenu.style.display = "none"; });

    load(null);
  </script>
</body>
</html>
"""


def _make_gui_handler(kernel: DistraKernel) -> type[BaseHTTPRequestHandler]:
    class DistraGUIHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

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
            if self.path == "/" or self.path == "/index.html":
                body = GUI_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path.startswith("/api/gui/state"):
                try:
                    parsed = urllib.parse.urlparse(self.path)
                    qs = urllib.parse.parse_qs(parsed.query)
                    node_id = qs.get("node_id", [None])[0]
                    current = kernel.get_node(node_id) if node_id else None
                    ancestors = [a.to_dict() for a in kernel.get_ancestors(node_id)] if node_id else []
                    children = [c.to_dict() for c in kernel.list_children(node_id)]
                    allowed = [t.value for t in kernel.allowed_children_for(node_id)]

                    evrak_content = None
                    sessions = None
                    board = None
                    if current is not None:
                        if current.node_type == NodeType.EVRAK:
                            evrak_content = kernel.read_evrak(current.id)
                        elif current.node_type == NodeType.ODA:
                            sessions = [s.to_dict() for s in kernel.list_room_sessions(current.id)]
                            board = [m.to_dict() for m in kernel.list_room_messages(current.id)]

                    self._send_json(
                        200,
                        {
                            "current": current.to_dict() if current else None,
                            "ancestors": ancestors,
                            "children": children,
                            "allowed": allowed,
                            "evrak_content": evrak_content,
                            "sessions": sessions,
                            "board": board,
                        },
                    )
                except (KernelError, OntologyError) as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            try:
                data = self._read_json()
                if self.path == "/api/gui/create":
                    node = kernel.create_node(
                        NodeType(data["node_type"]),
                        data["name"],
                        owner=data.get("actor", "egemen"),
                        parent_id=data.get("parent_id"),
                    )
                    self._send_json(200, node.to_dict())
                    return
                if self.path == "/api/gui/evrak":
                    evrak = kernel.write_evrak(
                        data["parent_id"],
                        data["name"],
                        data.get("content", ""),
                        owner=data.get("actor", "egemen"),
                    )
                    self._send_json(200, evrak.to_dict())
                    return
                self._send_json(404, {"error": "Not found"})
            except (KernelError, OntologyError, KeyError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})

    return DistraGUIHandler


class DistraGUIServer:
    """Local web-based spatial desktop server for distRA."""

    def __init__(self, kernel: DistraKernel, host: str = "127.0.0.1", port: int = 8484) -> None:
        self.kernel = kernel
        self.httpd = ThreadingHTTPServer((host, port), _make_gui_handler(kernel))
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
