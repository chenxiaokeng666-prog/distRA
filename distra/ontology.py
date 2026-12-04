"""distRA spatial ontology and strict containment rules.

Defines the non-recursive spatial hierarchy where no entity can ever contain
another entity of the same type, and every parent-child relationship is
explicitly typed.
"""

from __future__ import annotations

from enum import StrEnum


class NodeType(StrEnum):
    """All valid spatial and document node types in distRA."""

    ULKE = "ulke"
    ARAZI = "arazi"
    BEYLIK = "beylik"
    SARAY = "saray"
    BINA = "bina"
    KAT = "kat"
    ODA = "oda"
    MASA = "masa"
    DOLAP = "dolap"
    KLASOR = "klasor"
    DOSYA = "dosya"
    EVRAK = "evrak"


# Explicit allowed parent types for each node type.
# Self-nesting is impossible by construction because no type lists itself.
ALLOWED_PARENTS: dict[NodeType, tuple[NodeType, ...]] = {
    NodeType.ULKE: (),
    NodeType.ARAZI: (NodeType.ULKE,),
    NodeType.BEYLIK: (NodeType.ARAZI,),
    NodeType.SARAY: (NodeType.BEYLIK,),
    NodeType.BINA: (NodeType.BEYLIK,),
    NodeType.KAT: (NodeType.SARAY, NodeType.BINA),
    NodeType.ODA: (NodeType.KAT,),
    NodeType.MASA: (NodeType.ODA,),
    NodeType.DOLAP: (NodeType.ODA,),
    NodeType.KLASOR: (NodeType.DOLAP, NodeType.MASA),
    NodeType.DOSYA: (NodeType.MASA, NodeType.KLASOR, NodeType.DOLAP),
    NodeType.EVRAK: (NodeType.DOSYA, NodeType.MASA),
}

SELF_NESTING_MESSAGES: dict[NodeType, str] = {
    NodeType.ULKE: "Ülke içinde ülke olmaz.",
    NodeType.ARAZI: "Arazi içinde arazi olmaz.",
    NodeType.BEYLIK: "Beylik içinde beylik olmaz.",
    NodeType.SARAY: "Saray içinde saray olmaz.",
    NodeType.BINA: "Bina içine bina olmaz.",
    NodeType.KAT: "Kat içinde kat olmaz.",
    NodeType.ODA: "Oda içinde oda olmaz.",
    NodeType.MASA: "Masa içinde masa olmaz.",
    NodeType.DOLAP: "Dolap içinde dolap olmaz.",
    NodeType.KLASOR: "Klasör içinde klasör olmaz.",
    NodeType.DOSYA: "Dosya içinde dosya olmaz.",
    NodeType.EVRAK: "Evrak içinde evrak olmaz.",
}


def allowed_children(parent_type: NodeType | None) -> tuple[NodeType, ...]:
    """Return all node types permitted directly inside `parent_type`."""
    if parent_type is None:
        return (NodeType.ULKE,)
    return tuple(
        child_type
        for child_type, parents in ALLOWED_PARENTS.items()
        if parent_type in parents
    )


class Role(StrEnum):
    """Spatial sovereignty and permission roles in distRA."""

    EGEMEN = "egemen"          # Full sovereignty (beylik/arazi root)
    SAHIP = "sahip"            # Owner of a bina, kat, or oda
    ESYA_SAHIBI = "esya_sahibi"  # Owner of a masa or dolap inside a room
    ZIYARETCI = "ziyaretci"    # Read/participate visitor access


class OntologyError(ValueError):
    """Raised when an operation violates distRA spatial containment rules."""


def validate_containment(child_type: NodeType, parent_type: NodeType | None) -> None:
    """Validate that `child_type` may reside directly inside `parent_type`."""
    if parent_type is None:
        if child_type != NodeType.ULKE:
            raise OntologyError(
                f"'{child_type.value}' köksüz olamaz; yalnızca 'ulke' en üst düzeydedir."
            )
        return

    if child_type == parent_type:
        msg = SELF_NESTING_MESSAGES.get(
            child_type, f"'{child_type.value}' kendi içinde barınamaz."
        )
        raise OntologyError(msg)

    allowed = ALLOWED_PARENTS[child_type]
    if parent_type not in allowed:
        allowed_names = ", ".join(t.value for t in allowed) or "yok"
        raise OntologyError(
            f"'{child_type.value}' doğrudan '{parent_type.value}' içine konulamaz. "
            f"İzin verilen üst katmanlar: {allowed_names}."
        )
