# Changelog

All notable changes to **distRA** are documented in this file.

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
