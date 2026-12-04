# distRA — Architecture, Spatial Ontology & Permission Specification

> *"No folders inside folders. An operating system should mirror physical reality: place, sovereignty, session, and work surface should never collapse into a single recursive abstraction."*

[English](ARCHITECTURE.md) | [Türkçe](ARCHITECTURE.tr.md)

---

## 1. Core Philosophy

Conventional operating systems (UNIX/POSIX, Windows, macOS) compress everything into **infinite nested directories**. That single abstraction:
- Conflates **physical storage** with **network sovereignty and ownership**,
- Disconnects **login sessions** from **physical workspaces**,
- Forces humans and AI agents to coordinate inside unstructured directory trees.

**distRA** replaces arbitrary recursion with **12 typed, non-recursive spatial layers**.

---

## 2. Spatial Ontology (12 Layers)

| Level | Type (`NodeType`) | Real-World Counterpart | Allowed Parent(s) | Rules |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `ulke` | Country / Network Sovereignty | *(Root)* | Network identity & allegiance (`turkiye`, `amerika`, etc.) |
| 2 | `arazi` | Land / Physical or Virtual Disk | `ulke` | Relocatable across countries (`relocate`) |
| 3 | `beylik` | Hegemony / OS Root Domain | `arazi` | Top-level administrative authority (**Root**) |
| 4a | `saray` | Sovereign's Palace (Root User) | `beylik` | **At most 1 Palace per Hegemony** |
| 4b | `bina` | Building (Normal User) | `beylik` | Multiple allowed (`0..N`); non-sovereign user space |
| 5 | `kat` | Floor (Workarea / Session Group) | `saray`, `bina` | Houses one or more rooms |
| 6 | `oda` | Room (Session / Workspace) | `kat` | Every session is a Room; may be empty, desk-only, cabinet-only, or furnished |
| 7a | `masa` | Desk (Desktop Surface) | `oda` | `main` desk + additional desks dropped by humans/agents |
| 7b | `dolap` | Cabinet (Archive) | `oda` | Structured storage for binders and files |
| 8 | `klasor` | Binder | `dolap`, `masa` | Holds multiple `dosya`s; cannot nest |
| 9 | `dosya` | File | `masa`, `klasor`, `dolap` | Can sit open on a desk or inside a binder/cabinet |
| 10 | `evrak` | Document (Payload Blob) | `dosya`, `masa` | Stored flat on disk in `evrak_store/<id>.dat` |

### Strict Non-Self-Nesting Invariant
**No entity can ever contain an entity of the same type:**
`ulke ⊄ ulke`, `arazi ⊄ arazi`, `beylik ⊄ beylik`, `saray ⊄ saray`, `bina ⊄ bina`, `kat ⊄ kat`, `oda ⊄ oda`, `masa ⊄ masa`, `dolap ⊄ dolap`, `klasor ⊄ klasor`, `dosya ⊄ dosya`, `evrak ⊄ evrak`.

---

## 3. Sovereignty, Users, and Visitor Permissions

Instead of POSIX `rwx` bits, distRA models **spatial sovereignty and delegation**:

### 3.1. Country (`ulke`) & Land (`arazi`)
- A **Country** can host visitors or transfer sovereignty at the network layer.
- A visitor arriving on a **Land** (`arazi`) may be:
  1. Granted visitor access,
  2. Allocated a new **Hegemony** (`beylik`) on that land,
  3. Handed the crown (`transfer_crown`) of an existing hegemony,
  4. Permitted to stay inside an existing hegemony without a Palace, and instead build their own **Building (`bina`)**.

### 3.2. Hegemony (`root`), Palace (`root` User), and Building (Normal `User`)
- **Beylik (Hegemony) = `root`**: The administrative sovereign of the OS domain.
- **Saray (Palace) = `root`'s private User space**: Unique per hegemony.
- **Bina (Building) = Standard `User`**: Equivalent to a non-root user account. Multiple buildings can coexist; visitors may be invited into either a Palace or a Building.

### 3.3. Floor (`kat`) and Room (`oda` = Session)
- **Kat (Floor) = Workarea**: A visitor can be granted access or ownership over an entire floor.
- **Oda (Room) = Working Environment / Session**: Analogous to virtual desktops (`Win+Tab`), except documents live inside the room's own desks and cabinets.
  - **Room variants:**
    - *Furnished room* (main desk + extra desks + cabinet)
    - *Desk-only room* (collaboration / meeting room)
    - *Cabinet-only room* (archive / vault room)
    - *Empty room* (`--empty` / `--bos`, staging or waiting room)

### 3.4. Furniture Ownership vs. Room Ownership
Inside a shared room, a visitor can be granted **`esya_sahibi`** on a specific **Desk (`masa`)** or **Cabinet (`dolap`)** *without* owning the Room:
- They cannot alter or delete the Room or other people's furniture (including the `main` desk),
- Yet they have full ownership over the documents (`evrak`) and files (`dosya`) on their own Desk or inside their own Cabinet.

### 3.5. Role Summary

| Role | Typical Scope | Capabilities |
| :--- | :--- | :--- |
| `egemen` | `beylik` / `arazi` | Crown transfer, building allocation, full domain control |
| `sahip` | `bina` / `kat` / `oda` | Create/manage child spaces, invite visitors, grant furniture |
| `esya_sahibi` | `masa` / `dolap` | Manage binders, files, and documents on/in assigned furniture |
| `ziyaretci` | `ulke`..`oda` | Read-only / session observation access |

---

## 4. OS Context-Menu Contract (`allowed_children_for`)

When integrated into a Linux desktop shell, right-clicking **"New"** queries `DistraKernel.allowed_children_for(node_id)`:
- Inside `saray` / `bina` → `kat`
- Inside `kat` → `oda`
- Inside `oda` → `masa`, `dolap`
- On `masa` → `klasor`, `dosya`, `evrak`
- Inside `dolap` → `klasor`, `dosya`
- Inside `klasor` → `dosya`
- Inside `dosya` → `evrak`
- Inside `evrak` → *(empty)*

---

## 5. Multi-Human & AI Agent Collaboration

- Humans (`human`) and AI agents (`agent`) join the same `oda` (`join_room`), optionally dropping their own `masa` (`--create-masa`).
- A shared **Room Board** (`post_room_message` / `list_room_messages`) coordinates notes and tasks (`note`, `task`, `done`).
- Every write, grant, and crown transfer is recorded in an immutable **Audit Log** (`audit_log`).
- AI agents connect natively via **CLI (`--json`)** or the built-in **stdio MCP Server** (`distra/mcp_server.py`).
