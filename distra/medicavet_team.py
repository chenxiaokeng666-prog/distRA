"""4-person Medicavet department workflow for low-heat, sequential 24/7 operation.

Roles:
1. ajan-kg           (Kalite Güvence Personeli)         -> kalite-guvence / kg-masasi
2. ajan-kkl          (KKL Ar-Ge Personeli)              -> kalite-guvence / kkl-masasi
3. ajan-uretim-arge  (Üretim Ar-Ge Personeli)           -> uretim-arge    / uretim-masasi
4. ajan-ihracat      (İhracat-İthalat Geliştirme Uzm.)  -> ihracat-departmani / ihracat-masasi

Runs strictly one agent at a time with an optional thermal cooldown between
turns so local GPU/CPU hardware stays cool during continuous operation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from .kernel import DistraKernel
from .ollama_agent import run_ollama_agent
from .ontology import NodeType


@dataclass(frozen=True, slots=True)
class DepartmentRole:
    actor: str
    title: str
    oda_name: str
    masa_name: str
    evrak_name: str
    task_template: str


MEDICAVET_ROLES: tuple[DepartmentRole, ...] = (
    DepartmentRole(
        actor="ajan-kg",
        title="KG Personeli (Kalite Güvence)",
        oda_name="kalite-guvence",
        masa_name="kg-masasi",
        evrak_name="gmp-parti-onay.txt",
        task_template=(
            "Zaten '{oda_path}/{masa_name}' masasındasın. "
            "Hemen `distra_write_evrak` aracını çağırarak parent_path='{oda_path}/{masa_name}' üzerine "
            "evrak_name='{evrak_name}' adlı evrakta Medicavet (İTOSB Tuzla veteriner ilaç üreticisi) için "
            "GMP, ISO 9001 ve ISO 22000 kapsamında 4 maddelik parti kalite onay raporu yaz."
        ),
    ),
    DepartmentRole(
        actor="ajan-kkl",
        title="KKL Ar-Ge Personeli",
        oda_name="kalite-guvence",
        masa_name="kkl-masasi",
        evrak_name="kkl-stabilite-raporu.txt",
        task_template=(
            "Önceki KG Raporu:\n{prev_content}\n\n"
            "Zaten '{oda_path}/{masa_name}' masasındasın. "
            "Hemen `distra_write_evrak` aracını çağırarak parent_path='{oda_path}/{masa_name}' üzerine "
            "evrak_name='{evrak_name}' adlı evrakta kanatlı ve büyükbaş enjeksiyonluk çözelti için "
            "HPLC, pH ve mikrobiyolojik stabilite test sonuçlarını içeren 4 maddelik KKL Ar-Ge raporu yaz."
        ),
    ),
    DepartmentRole(
        actor="ajan-uretim-arge",
        title="Üretim Ar-Ge Personeli",
        oda_name="uretim-arge",
        masa_name="uretim-masasi",
        evrak_name="uretim-recete-notu.txt",
        task_template=(
            "Önceki KKL Raporu:\n{prev_content}\n\n"
            "Zaten '{oda_path}/{masa_name}' masasındasın. "
            "Hemen `distra_write_evrak` aracını çağırarak parent_path='{oda_path}/{masa_name}' üzerine "
            "evrak_name='{evrak_name}' adlı evrakta steril dolum, dezenfektan ve yem katkı formülasyon "
            "parametrelerini içeren 4 maddelik Üretim Ar-Ge notu yaz."
        ),
    ),
    DepartmentRole(
        actor="ajan-ihracat",
        title="İhracat-İthalat Geliştirme Uzmanı",
        oda_name="ihracat-departmani",
        masa_name="ihracat-masasi",
        evrak_name="ihracat-ithalat-plani.txt",
        task_template=(
            "Önceki Üretim Ar-Ge Notu:\n{prev_content}\n\n"
            "Zaten '{oda_path}/{masa_name}' masasındasın. "
            "Hemen `distra_write_evrak` aracını çağırarak parent_path='{oda_path}/{masa_name}' üzerine "
            "evrak_name='{evrak_name}' adlı evrakta 40+ ülkeye (Balkanlar, Ortadoğu, Türk Cumhuriyetleri, Afrika) "
            "ihracat ruhsatı ve etken madde ithalat planını içeren 4 maddelik İhracat-İthalat planı yaz."
        ),
    ),
)


def ensure_medicavet_building(kernel: DistraKernel, *, owner: str = "fedg") -> dict[str, str]:
    """Ensure the Medicavet building, floor, and department rooms exist."""
    countries = kernel.list_children(None, NodeType.ULKE)
    if not countries:
        world = kernel.bootstrap_world(egemen=owner)
        beylik = world["beylik"]
    else:
        ulke = countries[0]
        arazis = kernel.list_children(ulke.id, NodeType.ARAZI)
        arazi = arazis[0] if arazis else kernel.ensure_node(NodeType.ARAZI, "disk0", owner=owner, parent_id=ulke.id)
        beyliks = kernel.list_children(arazi.id, NodeType.BEYLIK)
        beylik = beyliks[0] if beyliks else kernel.ensure_node(NodeType.BEYLIK, "ana-beylik", owner=owner, parent_id=arazi.id)

    bina = kernel.ensure_node(NodeType.BINA, "medicavet", owner=owner, parent_id=beylik.id)
    kat = kernel.ensure_node(NodeType.KAT, "kat-1", owner=owner, parent_id=bina.id)
    paths: dict[str, str] = {}
    for room_name in ("kalite-guvence", "uretim-arge", "ihracat-departmani"):
        oda = kernel.ensure_node(NodeType.ODA, room_name, owner=owner, parent_id=kat.id)
        paths[room_name] = kernel.format_path(oda.id).replace("ulke:", "").replace("arazi:", "").replace("beylik:", "").replace("bina:", "").replace("kat:", "").replace("oda:", "")
    return paths


def run_medicavet_department(
    kernel: DistraKernel,
    *,
    model: str = "qwen2.5:7b",
    ollama_url: str = "http://127.0.0.1:11434",
    cooldown_seconds: float = 2.0,
) -> list[dict[str, Any]]:
    """Run all 4 Medicavet specialists sequentially with thermal cooldown."""
    room_paths = ensure_medicavet_building(kernel)
    results: list[dict[str, Any]] = []
    prev_content = "(yok)"

    for idx, role in enumerate(MEDICAVET_ROLES):
        oda_path = room_paths[role.oda_name]
        oda_node = kernel.resolve_path(oda_path)
        kernel.join_room(
            oda_node.id,
            actor=role.actor,
            actor_kind="agent",
            masa_name=role.masa_name,
            create_masa=True,
        )
        task = role.task_template.format(
            oda_path=oda_path,
            masa_name=role.masa_name,
            evrak_name=role.evrak_name,
            prev_content=prev_content,
        )
        res = run_ollama_agent(
            kernel,
            task=task,
            model=model,
            actor=role.actor,
            current_path=oda_path,
            ollama_url=ollama_url,
            max_steps=8,
        )
        evrak_path = f"{oda_path}/{role.masa_name}/{role.evrak_name}"
        content = ""
        try:
            evrak_node = kernel.resolve_path(evrak_path)
            content = kernel.read_evrak(evrak_node.id)
        except Exception:
            pass
        prev_content = content or "(boş)"
        results.append(
            {
                "actor": role.actor,
                "title": role.title,
                "oda_path": oda_path,
                "masa": role.masa_name,
                "evrak_path": evrak_path,
                "content": content,
                "trace": res["trace"],
            }
        )
        if cooldown_seconds > 0 and idx < len(MEDICAVET_ROLES) - 1:
            time.sleep(cooldown_seconds)

    return results
