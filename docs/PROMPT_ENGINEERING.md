# Prompt Engineering & Local LLM Optimization Guide (`distRA`)

This document records empirical prompt engineering tactics and hardware-tuning patterns discovered while running autonomous AI specialists (`qwen2.5:1.5b`, `qwen2.5:3b`, `qwen2.5:7b`) inside `distRA` on a 4 GB VRAM GPU (`NVIDIA GTX 1650`).

---

## 1. Model Sizing vs. 4 GB VRAM (`GTX 1650`)

| Model | Size | Fit on 4 GB VRAM | Behavior Observed |
| :--- | :---: | :---: | :--- |
| `qwen2.5:1.5b` | 986 MB | `100% GPU` | Very fast (~0.08s warm), but frequently echoes prompt text or skips multi-step tool calls. |
| `qwen2.5:3b` | 1.9 GB | `100% GPU` | Sweet spot for 24/7 low-heat operation: fits completely in VRAM, generates coherent Turkish technical reports. |
| `qwen2.5:7b` | 4.7 GB | Partial CPU spill | Best reasoning, but spills out of 4 GB VRAM onto CPU (slow & high CPU heat under continuous load). |

---

## 2. Core Prompt Engineering Tactics

### Tactic 1 — Separate Spatial Mechanics from Content Generation
- **Problem:** Asking a small 1.5B–3B model to *both* compose a 4-bullet technical report *and* wrap it inside complex JSON `tool_calls` causes the model to either echo the prompt instruction into `content` or reply in plain text without calling tools.
- **Fix:** The `distRA` kernel pre-seats the specialist at their desk (`join_room`) and saves the output (`write_evrak` + `post_room_message`), while `generate_specialist_report()` lets the model focus 100% of its capacity on domain reasoning.

### Tactic 2 — Structured Brief Handoff (Avoid Context-Echo)
- **Problem:** Passing the full 300-token Markdown report of Agent A directly into Agent B's prompt causes 3B models to copy Agent A's headings verbatim (`Temiz Oda`, `0.22 mikron`, etc.).
- **Fix:** Pass a **1-line factual handoff** (`prev_brief`) plus explicit negative constraint (`"Önceki raporun cümlelerini KOPYALAMA"`) and give each specialist 4 unique domain-specific numbered headings.

### Tactic 3 — Repetition & Length Control (`repeat_penalty` + `num_predict`)
- `num_ctx: 2048` keeps KV-cache lean in VRAM.
- `num_predict: 420` prevents mid-sentence truncation while bounding latency.
- `repeat_penalty: 1.18` and `temperature: 0.35` eliminate repetitive phrasing loops in Turkish.

---

## 3. 24/7 Thermal Guard Pattern

Continuous local AI workflows must protect laptop/desktop GPUs from sustained heat:
- Sequential execution (never 4 models concurrently).
- `keep_alive: "2m"` unloads VRAM when idle.
- `wait_for_thermal_cooldown(max_gpu_c=72.0, max_cpu_c=78.0, max_wait_s=60.0)` polls `nvidia-smi` and `/sys/class/thermal/thermal_zone*/temp` before every agent run.

---

## 4. Optimization Log (2-Hour Autonomous Tuning)

- **Cycle 1 (T=0):** Switched from full-report `prev_content` to 1-line `prev_brief`, added `repeat_penalty=1.18`, `num_predict=420`, and distinct 4-heading templates per Medicavet specialist (`KG`, `KKL Ar-Ge`, `Üretim Ar-Ge`, `İhracat-İthalat`).
- **Cycle 2 (T+10m):** Removed negative phrasing (`"KOPYALAMA"`) which triggered 3B meta-commentary; replaced with positive direct-start (`"Doğrudan '1.' maddeden başla"`), capped each item to 2 crisp sentences, and raised `num_predict` to `520` to avoid mid-word truncation.
- **Cycle 3 (T+17m):** Added explicit numeric/unit anchors (`+15 Pa`, `%98.7`, `pH 6.8`, `<0.25 EU/mL`, `1.4 bar`, `180 RPM`, `Azerbaycan/Irak/Sırbistan`) to eliminate vague prose in `qwen2.5:3b` outputs.
- **Cycle 4 (T+20m):** Replaced open-ended list prompts for `ajan-kkl` and `ajan-ihracat` with **fill-in-the-blank 4-line scaffolds** (`1. ...: ...`) and third-person corporate framing so 3B models never stop at item 1 or address the company in second person.
- **Cycle 5 (T+30m):** Enforced strict Latin-alphabet / Turkish-only rule in `generate_specialist_report` to prevent Qwen multilingual token leakage (e.g. stray CJK characters) and anchored `ajan-ihracat` with concrete target countries, days, and kg values.
- **Cycle 6 (T+40m):** Clarified `ajan-kkl` stability metric (`kalan etken madde %`) and eliminated bracketed `[...]` placeholders in `ajan-ihracat` by providing concrete CTD module and delivery-date anchors.
- **Cycle 7 (T+50m):** Embedded explicit **GMP pharmaceutical acceptance ranges** (`+10..+20 Pa`, `< 5 ppm`, `>= %95`, `< %2 O2`, `18-25°C`) into the 4-line scaffolds so `qwen2.5:3b` produces scientifically valid, domain-accurate manufacturing metrics.
- **Cycle 8 (T+60m):** Replaced range-only hints in `ajan-kkl` and `ajan-uretim-arge` with single-point format examples (`ör. %99.4`, `ör. pH 6.8, Berrak`, `ör. 1.8 bar, 3.5 L/dk`) after observing 3B models occasionally outputting relative deltas (`+2%`).
- **Cycle 9 (T+70m):** Applied the same single-point format examples (`ör. +16 Pa`, `ör. 2.1 ppm`) to `ajan-kg` so lines 1 and 3 are never left blank.
- **Cycle 10 (T+80m):** Specified `Pozitif Basınç Farkı` for `ajan-kg` and replaced `(ekstra açıklama yazma)` in `ajan-kkl` with a positive stop cue (`4. satırdan sonra dur`) to eliminate trailing meta-notes.
- **Cycle 11 (T+90m):** Removed trailing `: ...` ellipsis in `ajan-kkl` and `ajan-uretim-arge` (which caused 3B models to echo blank headings) and consolidated examples into a single header line.
- **Cycle 12 (T+100m):** Aligned 1-to-1 compound example units in `ajan-kkl` (`pH 6.8 / Berrak`, `Steril / <0.15 EU/mL`) and `ajan-uretim-arge` (`1.8 bar / 120 L/dk`) so `qwen2.5:3b` does not shift endotoxin units into the clarity field.
- **Cycle 13 (T+150m):** Removed remaining `: ...` ellipsis in `ajan-kg` and `ajan-ihracat` and numbered inline hints (`1: ... | 2: ...`) so `ajan-ihracat` never echoes `...` or dumps all 4 examples into line 1.
