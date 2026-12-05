# Changelog

All notable changes to **distRA** are documented in this file.

## [0.3.0] - 2026-12-05

### Added
- **Spatial Desktop GUI (`distra/gui.py`)**: Custom SVG icons for all 12 spatial types, object-level right-click editing (`Rename`, `Delete`, `Open`), live clickable agent step trace, and **Personnel & AI Integration** tab (`Personel & AI`).
- **Persistent AI Staff Registry (`staff_agents` in `distra/kernel.py`)**: Save AI personnel with assigned room, desk, model, task prompt, and spatial role grants directly from the UI.
- **Ollama LLM Agent Loop (`distra/ollama_agent.py`, `agent` CLI)**: Native local LLM tool-calling (`distra_join_room`, `distra_write_evrak`, `distra_read_evrak`, `distra_post_board`, `distra_read_board`, `distra_who`) with thermal-friendly `num_ctx`/`num_predict`/`keep_alive` defaults.
- **Sequential Department Runner (`distra/medicavet_team.py`, `medicavet-run` CLI)**: 4-specialist department workflow (`KG`, `KKL Ar-Ge`, `Üretim Ar-Ge`, `İhracat-İthalat`) with cooldowns for 24/7 low-heat operation.
- **Inter-Land Network Federation (`distra/network.py`)**: Pure-stdlib HTTP+JSON `serve`, `peer-ls`, and `send` commands.
- **Bootable Debian Bookworm VM (`distro/`)**: Boots straight into `distRA` with persistent `arazi.img`, live GUI (`18484`), and federation (`17474`).

## [0.2.0] - 2026-12-05

### Added
- **MCP Server (`distra/mcp_server.py`, `bin/distra-mcp`)**: Pure-stdlib JSON-RPC 2.0 `stdio` Model Context Protocol server for AI agents.
- **Sovereignty Grants & Strict ACL (`--strict`)**: `Role` (`egemen`, `sahip`, `esya_sahibi`, `ziyaretci`), `grant_access`, `revoke_access`, `transfer_crown` (beylik crown transfer), and `audit_log`.
- **Room Message Board**: `post_room_message` / `list_room_messages` (`say` / `board` CLI commands) for human + AI agent coordination inside rooms.
- **Empty Rooms**: `--empty` / `--bos` flag for creating unfurnished/staging rooms.
- **Context-Menu Contract**: `allowed_children_for` (`yeni` / `allowed`) API for desktop right-click integration.
- **Packaging & CI**: `pyproject.toml`, `LICENSE` (MIT), bilingual docs (`README.md`, `README.tr.md`, `docs/ARCHITECTURE.md`, `docs/ARCHITECTURE.tr.md`), and GitHub Actions CI.

## [0.1.0] - 2026-12-04

### Added
- Initial 12-layer spatial ontology (`ulke` -> `arazi` -> `beylik` -> `saray`/`bina` -> `kat` -> `oda` -> `masa`/`dolap` -> `klasor` -> `dosya` -> `evrak`).
- Flat disk storage (`evrak_store/` + SQLite WAL).
- Interactive spatial shell (`distra shell`) and JSON CLI.
