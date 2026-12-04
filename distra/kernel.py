"""distRA kernel: flat-backed spatial registry, strict containment, and multi-agent sessions."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from .ontology import NodeType, OntologyError, allowed_children, validate_containment


class KernelError(RuntimeError):
    """Raised when a kernel-level invariant or lookup fails."""


@dataclass(frozen=True, slots=True)
class Node:
    """A spatial or document entity in the distRA hierarchy."""

    id: str
    parent_id: str | None
    node_type: NodeType
    name: str
    owner: str
    metadata: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "parent_id": self.parent_id,
            "node_type": self.node_type.value,
            "name": self.name,
            "owner": self.owner,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass(frozen=True, slots=True)
class Session:
    """An active human or AI agent session bound to a room (Oda) and optional desk (Masa)."""

    id: str
    oda_id: str
    actor: str
    actor_kind: str
    masa_id: str | None
    status: str
    joined_at: str
    last_seen: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "oda_id": self.oda_id,
            "actor": self.actor,
            "actor_kind": self.actor_kind,
            "masa_id": self.masa_id,
            "status": self.status,
            "joined_at": self.joined_at,
            "last_seen": self.last_seen,
        }


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _row_to_node(row: sqlite3.Row) -> Node:
    return Node(
        id=row["id"],
        parent_id=row["parent_id"],
        node_type=NodeType(row["node_type"]),
        name=row["name"],
        owner=row["owner"],
        metadata=json.loads(row["metadata"]),
        created_at=row["created_at"],
    )


def _row_to_session(row: sqlite3.Row) -> Session:
    return Session(
        id=row["id"],
        oda_id=row["oda_id"],
        actor=row["actor"],
        actor_kind=row["actor_kind"],
        masa_id=row["masa_id"],
        status=row["status"],
        joined_at=row["joined_at"],
        last_seen=row["last_seen"],
    )


class DistraKernel:
    """Core distRA engine managing the flat storage, spatial nodes, and sessions."""

    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir).expanduser().resolve()
        self.evrak_dir = self.root_dir / "evrak_store"
        self.db_path = self.root_dir / "registry.db"
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.evrak_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            if conn.in_transaction:
                conn.execute("COMMIT")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def _connect_readonly(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS nodes (
                    id TEXT PRIMARY KEY,
                    parent_id TEXT REFERENCES nodes(id) ON DELETE CASCADE,
                    node_type TEXT NOT NULL,
                    name TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    UNIQUE(parent_id, node_type, name)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_nodes_root_unique
                ON nodes(node_type, name)
                WHERE parent_id IS NULL;

                CREATE INDEX IF NOT EXISTS idx_nodes_parent
                ON nodes(parent_id);

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    oda_id TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
                    actor TEXT NOT NULL,
                    actor_kind TEXT NOT NULL DEFAULT 'human',
                    masa_id TEXT REFERENCES nodes(id) ON DELETE SET NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    joined_at TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    UNIQUE(oda_id, actor)
                );
                """
            )
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Bootstrap & Identity
    # ------------------------------------------------------------------
    def bootstrap_world(
        self,
        *,
        ulke: str = "turkiye",
        arazi: str = "disk0",
        beylik: str = "ana-beylik",
        egemen: str = "hakan",
        saray: str = "saray",
        kat: str = "kat-1",
        oda: str = "ana-oda",
    ) -> dict[str, Node]:
        """Create a complete starter hierarchy if it does not yet exist."""
        ulke_node = self.ensure_node(NodeType.ULKE, ulke, owner=egemen, parent_id=None)
        arazi_node = self.ensure_node(
            NodeType.ARAZI, arazi, owner=egemen, parent_id=ulke_node.id
        )
        beylik_node = self.ensure_node(
            NodeType.BEYLIK, beylik, owner=egemen, parent_id=arazi_node.id
        )
        saray_node = self.ensure_node(
            NodeType.SARAY, saray, owner=egemen, parent_id=beylik_node.id
        )
        kat_node = self.ensure_node(
            NodeType.KAT, kat, owner=egemen, parent_id=saray_node.id
        )
        oda_node = self.ensure_node(
            NodeType.ODA, oda, owner=egemen, parent_id=kat_node.id
        )
        dolap_node = self.ensure_node(
            NodeType.DOLAP, "ana-dolap", owner=egemen, parent_id=oda_node.id
        )
        main_masa = self.get_child_by_name(oda_node.id, "main", NodeType.MASA)
        assert main_masa is not None
        return {
            "ulke": ulke_node,
            "arazi": arazi_node,
            "beylik": beylik_node,
            "saray": saray_node,
            "kat": kat_node,
            "oda": oda_node,
            "masa": main_masa,
            "dolap": dolap_node,
        }

    # ------------------------------------------------------------------
    # Node CRUD & Containment Enforcement
    # ------------------------------------------------------------------
    def create_node(
        self,
        node_type: NodeType,
        name: str,
        *,
        owner: str,
        parent_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        create_main_desk: bool = True,
    ) -> Node:
        """Create a new spatial or document node while enforcing all invariants."""
        clean_name = name.strip()
        if not clean_name or "/" in clean_name:
            raise KernelError("İsim boş olamaz ve '/' karakteri içeremez.")

        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        now = _now_iso()
        node_id = uuid.uuid4().hex[:12]

        with self._tx() as conn:
            parent_type: NodeType | None = None
            if parent_id is not None:
                parent_row = conn.execute(
                    "SELECT id, node_type FROM nodes WHERE id = ?", (parent_id,)
                ).fetchone()
                if parent_row is None:
                    raise KernelError(f"Üst düğüm bulunamadı: {parent_id}")
                parent_type = NodeType(parent_row["node_type"])

            validate_containment(node_type, parent_type)

            # Enforce single palace per hegemony (Beylik).
            if node_type == NodeType.SARAY and parent_id is not None:
                existing_saray = conn.execute(
                    "SELECT id, name FROM nodes WHERE parent_id = ? AND node_type = ?",
                    (parent_id, NodeType.SARAY.value),
                ).fetchone()
                if existing_saray is not None:
                    raise OntologyError(
                        f"Bir hegemonyada birden fazla saray olmaz "
                        f"(mevcut saray: '{existing_saray['name']}')."
                    )

            try:
                conn.execute(
                    """
                    INSERT INTO nodes (id, parent_id, node_type, name, owner, metadata, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        node_id,
                        parent_id,
                        node_type.value,
                        clean_name,
                        owner,
                        meta_json,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise KernelError(
                    f"Bu konumda '{clean_name}' ({node_type.value}) zaten mevcut."
                ) from exc

            # Every room (Oda) automatically gets a 'main' desk (Masa).
            if node_type == NodeType.ODA and create_main_desk:
                conn.execute(
                    """
                    INSERT INTO nodes (id, parent_id, node_type, name, owner, metadata, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uuid.uuid4().hex[:12],
                        node_id,
                        NodeType.MASA.value,
                        "main",
                        owner,
                        json.dumps({"role": "main"}, ensure_ascii=False),
                        now,
                    ),
                )

            row = conn.execute("SELECT * FROM nodes WHERE id = ?", (node_id,)).fetchone()
            assert row is not None
            return _row_to_node(row)

    def ensure_node(
        self,
        node_type: NodeType,
        name: str,
        *,
        owner: str,
        parent_id: str | None = None,
    ) -> Node:
        """Return an existing node at (parent_id, node_type, name) or create it."""
        existing = self.get_child_by_name(parent_id, name, node_type)
        if existing is not None:
            return existing
        return self.create_node(node_type, name, owner=owner, parent_id=parent_id)

    def get_node(self, node_id: str) -> Node:
        conn = self._connect_readonly()
        try:
            row = conn.execute("SELECT * FROM nodes WHERE id = ?", (node_id,)).fetchone()
            if row is None:
                raise KernelError(f"Düğüm bulunamadı: {node_id}")
            return _row_to_node(row)
        finally:
            conn.close()

    def get_child_by_name(
        self,
        parent_id: str | None,
        name: str,
        node_type: NodeType | None = None,
    ) -> Node | None:
        conn = self._connect_readonly()
        try:
            if parent_id is None:
                if node_type is not None:
                    row = conn.execute(
                        "SELECT * FROM nodes WHERE parent_id IS NULL AND name = ? AND node_type = ?",
                        (name, node_type.value),
                    ).fetchone()
                else:
                    row = conn.execute(
                        "SELECT * FROM nodes WHERE parent_id IS NULL AND name = ?",
                        (name,),
                    ).fetchone()
            else:
                if node_type is not None:
                    row = conn.execute(
                        "SELECT * FROM nodes WHERE parent_id = ? AND name = ? AND node_type = ?",
                        (parent_id, name, node_type.value),
                    ).fetchone()
                else:
                    row = conn.execute(
                        "SELECT * FROM nodes WHERE parent_id = ? AND name = ?",
                        (parent_id, name),
                    ).fetchone()
            return _row_to_node(row) if row is not None else None
        finally:
            conn.close()

    def allowed_children_for(self, parent_id: str | None) -> list[NodeType]:
        """Return the exact node types that can currently be created inside `parent_id`.

        Used by both the shell and future OS/desktop context menus ('Sağ Tık -> Yeni').
        """
        if parent_id is None:
            return list(allowed_children(None))

        parent = self.get_node(parent_id)
        candidates = list(allowed_children(parent.node_type))
        if parent.node_type == NodeType.BEYLIK and NodeType.SARAY in candidates:
            has_saray = any(
                c.node_type == NodeType.SARAY for c in self.list_children(parent.id)
            )
            if has_saray:
                candidates.remove(NodeType.SARAY)
        return candidates

    def list_children(
        self, parent_id: str | None, node_type: NodeType | None = None
    ) -> list[Node]:
        conn = self._connect_readonly()
        try:
            if parent_id is None:
                query = "SELECT * FROM nodes WHERE parent_id IS NULL"
                params: tuple[Any, ...] = ()
            else:
                query = "SELECT * FROM nodes WHERE parent_id = ?"
                params = (parent_id,)

            if node_type is not None:
                query += " AND node_type = ?"
                params = (*params, node_type.value)

            query += " ORDER BY node_type, name"
            rows = conn.execute(query, params).fetchall()
            return [_row_to_node(r) for r in rows]
        finally:
            conn.close()

    def get_ancestors(self, node_id: str) -> list[Node]:
        """Return path from root (Ulke) down to `node_id`."""
        chain: list[Node] = []
        current_id: str | None = node_id
        conn = self._connect_readonly()
        try:
            while current_id is not None:
                row = conn.execute(
                    "SELECT * FROM nodes WHERE id = ?", (current_id,)
                ).fetchone()
                if row is None:
                    raise KernelError(f"Düğüm bulunamadı: {current_id}")
                node = _row_to_node(row)
                chain.append(node)
                current_id = node.parent_id
        finally:
            conn.close()
        chain.reverse()
        return chain

    def format_path(self, node_id: str) -> str:
        ancestors = self.get_ancestors(node_id)
        return "/" + "/".join(f"{n.node_type.value}:{n.name}" for n in ancestors)

    def resolve_path(self, path_expr: str, current_id: str | None = None) -> Node:
        """Resolve an absolute (/ulke/arazi/...) or relative path expression.

        Segments may be `name` or `type:name` (e.g. `ulke:turkiye` or `turkiye`).
        """
        raw = path_expr.strip()
        if not raw or raw == "/":
            roots = self.list_children(None)
            if not roots:
                raise KernelError("Henüz hiçbir ülke tanımlanmamış.")
            return roots[0]

        if raw.startswith("/"):
            cursor_id: str | None = None
            parts = [p for p in raw.split("/") if p]
        else:
            cursor_id = current_id
            parts = [p for p in raw.split("/") if p]

        node: Node | None = None
        for part in parts:
            if part == ".":
                if cursor_id is None:
                    raise KernelError("Kök dizinde '.' çözülemez.")
                node = self.get_node(cursor_id)
                continue
            if part == "..":
                if cursor_id is None:
                    raise KernelError("Zaten en üst düzeydesiniz.")
                cur = self.get_node(cursor_id)
                cursor_id = cur.parent_id
                node = self.get_node(cursor_id) if cursor_id is not None else None
                continue

            if ":" in part:
                type_str, name = part.split(":", 1)
                try:
                    ntype = NodeType(type_str)
                except ValueError as exc:
                    raise KernelError(f"Bilinmeyen düğüm tipi: {type_str}") from exc
                match = self.get_child_by_name(cursor_id, name, ntype)
            else:
                matches = [
                    c for c in self.list_children(cursor_id) if c.name == part
                ]
                if len(matches) > 1:
                    types = ", ".join(m.node_type.value for m in matches)
                    raise KernelError(
                        f"'{part}' adı birden fazla tipte var ({types}); "
                        f"'{matches[0].node_type.value}:{part}' şeklinde belirtin."
                    )
                match = matches[0] if matches else None

            if match is None:
                raise KernelError(f"Konum bulunamadı: '{part}'")
            cursor_id = match.id
            node = match

        if node is None:
            raise KernelError(f"Yol çözülemedi: '{path_expr}'")
        return node

    def move_node(self, node_id: str, new_parent_id: str) -> Node:
        """Move a node to a new parent while enforcing all spatial invariants."""
        with self._tx() as conn:
            node_row = conn.execute(
                "SELECT * FROM nodes WHERE id = ?", (node_id,)
            ).fetchone()
            if node_row is None:
                raise KernelError(f"Taşınacak düğüm bulunamadı: {node_id}")
            node_type = NodeType(node_row["node_type"])

            parent_row = conn.execute(
                "SELECT * FROM nodes WHERE id = ?", (new_parent_id,)
            ).fetchone()
            if parent_row is None:
                raise KernelError(f"Hedef konum bulunamadı: {new_parent_id}")
            parent_type = NodeType(parent_row["node_type"])

            validate_containment(node_type, parent_type)

            if node_type == NodeType.SARAY:
                existing_saray = conn.execute(
                    "SELECT id, name FROM nodes WHERE parent_id = ? AND node_type = ? AND id != ?",
                    (new_parent_id, NodeType.SARAY.value, node_id),
                ).fetchone()
                if existing_saray is not None:
                    raise OntologyError(
                        f"Hedef hegemonyada zaten saray var ('{existing_saray['name']}')."
                    )

            try:
                conn.execute(
                    "UPDATE nodes SET parent_id = ? WHERE id = ?",
                    (new_parent_id, node_id),
                )
            except sqlite3.IntegrityError as exc:
                raise KernelError(
                    f"Hedef konumda '{node_row['name']}' ({node_type.value}) zaten var."
                ) from exc

            updated = conn.execute(
                "SELECT * FROM nodes WHERE id = ?", (node_id,)
            ).fetchone()
            assert updated is not None
            return _row_to_node(updated)

    def relocate_land(self, arazi_id: str, target_ulke_name: str, *, owner: str) -> Node:
        """Relocate an Arazi (hard disk) to another Ulke (network sovereignty)."""
        ulke_node = self.ensure_node(
            NodeType.ULKE, target_ulke_name, owner=owner, parent_id=None
        )
        return self.move_node(arazi_id, ulke_node.id)

    def delete_node(self, node_id: str) -> int:
        """Delete a node and its descendants, removing any flat evrak blobs."""
        evrak_ids: list[str] = []
        with self._tx() as conn:
            target = conn.execute(
                "SELECT id FROM nodes WHERE id = ?", (node_id,)
            ).fetchone()
            if target is None:
                raise KernelError(f"Silinecek düğüm bulunamadı: {node_id}")

            # Collect all descendant evrak IDs before cascade delete.
            rows = conn.execute(
                """
                WITH RECURSIVE sub(id, node_type) AS (
                    SELECT id, node_type FROM nodes WHERE id = ?
                    UNION ALL
                    SELECT n.id, n.node_type FROM nodes n
                    JOIN sub s ON n.parent_id = s.id
                )
                SELECT id, node_type FROM sub
                """,
                (node_id,),
            ).fetchall()
            evrak_ids = [
                r["id"] for r in rows if r["node_type"] == NodeType.EVRAK.value
            ]
            total = len(rows)
            conn.execute("DELETE FROM nodes WHERE id = ?", (node_id,))

        for eid in evrak_ids:
            blob = self.evrak_dir / f"{eid}.dat"
            if blob.exists():
                blob.unlink()
        return total

    # ------------------------------------------------------------------
    # Evrak (Flat Blob Store)
    # ------------------------------------------------------------------
    def write_evrak(
        self,
        parent_id: str,
        name: str,
        content: str,
        *,
        owner: str,
    ) -> Node:
        """Create or update an Evrak inside a Dosya or directly on a Masa."""
        parent = self.get_node(parent_id)
        validate_containment(NodeType.EVRAK, parent.node_type)

        existing = self.get_child_by_name(parent_id, name, NodeType.EVRAK)
        if existing is None:
            evrak_node = self.create_node(
                NodeType.EVRAK,
                name,
                owner=owner,
                parent_id=parent_id,
                metadata={"bytes": len(content.encode("utf-8"))},
            )
        else:
            evrak_node = existing
            with self._tx() as conn:
                conn.execute(
                    "UPDATE nodes SET metadata = ? WHERE id = ?",
                    (
                        json.dumps({"bytes": len(content.encode("utf-8"))}),
                        evrak_node.id,
                    ),
                )
            evrak_node = self.get_node(evrak_node.id)

        blob_path = self.evrak_dir / f"{evrak_node.id}.dat"
        blob_path.write_text(content, encoding="utf-8")
        return evrak_node

    def read_evrak(self, evrak_id: str) -> str:
        node = self.get_node(evrak_id)
        if node.node_type != NodeType.EVRAK:
            raise KernelError(f"'{node.name}' bir evrak değil ({node.node_type.value}).")
        blob_path = self.evrak_dir / f"{node.id}.dat"
        if not blob_path.exists():
            return ""
        return blob_path.read_text(encoding="utf-8")

    # ------------------------------------------------------------------
    # Sessions & Multi-Agent Room Presence (Oda = Oturum)
    # ------------------------------------------------------------------
    def join_room(
        self,
        oda_id: str,
        *,
        actor: str,
        actor_kind: str = "human",
        masa_name: str = "main",
        create_masa: bool = False,
    ) -> Session:
        """Enter a room (Oda = Oturum) and sit at a desk (Masa), optionally creating one."""
        if actor_kind not in ("human", "agent"):
            raise KernelError("actor_kind 'human' veya 'agent' olmalıdır.")

        oda = self.get_node(oda_id)
        if oda.node_type != NodeType.ODA:
            raise KernelError(
                f"Oturum yalnızca bir 'oda' içinde açılabilir ('{oda.node_type.value}' değil)."
            )

        masa = self.get_child_by_name(oda_id, masa_name, NodeType.MASA)
        if masa is None:
            if create_masa:
                masa = self.create_node(
                    NodeType.MASA,
                    masa_name,
                    owner=actor,
                    parent_id=oda_id,
                    metadata={"kind": actor_kind},
                )
            else:
                raise KernelError(f"Odada '{masa_name}' masası bulunamadı.")

        now = _now_iso()
        session_id = uuid.uuid4().hex[:12]
        with self._tx() as conn:
            existing = conn.execute(
                "SELECT id FROM sessions WHERE oda_id = ? AND actor = ?",
                (oda_id, actor),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    """
                    UPDATE sessions
                    SET actor_kind = ?, masa_id = ?, status = 'active', last_seen = ?
                    WHERE id = ?
                    """,
                    (actor_kind, masa.id, now, existing["id"]),
                )
                sid = existing["id"]
            else:
                conn.execute(
                    """
                    INSERT INTO sessions (id, oda_id, actor, actor_kind, masa_id, status, joined_at, last_seen)
                    VALUES (?, ?, ?, ?, ?, 'active', ?, ?)
                    """,
                    (session_id, oda_id, actor, actor_kind, masa.id, now, now),
                )
                sid = session_id

            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
            assert row is not None
            return _row_to_session(row)

    def leave_room(self, oda_id: str, actor: str) -> None:
        with self._tx() as conn:
            conn.execute(
                "UPDATE sessions SET status = 'left', last_seen = ? WHERE oda_id = ? AND actor = ?",
                (_now_iso(), oda_id, actor),
            )

    def list_room_sessions(self, oda_id: str, *, active_only: bool = True) -> list[Session]:
        conn = self._connect_readonly()
        try:
            if active_only:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE oda_id = ? AND status = 'active' ORDER BY joined_at",
                    (oda_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE oda_id = ? ORDER BY joined_at",
                    (oda_id,),
                ).fetchall()
            return [_row_to_session(r) for r in rows]
        finally:
            conn.close()
