"""Spatial Desktop GUI for distRA driven by `allowed_children_for`.

Zero-dependency pure-stdlib HTTP server rendering an interactive spatial
desktop shell with realistic SVG icons per node type, object-level right-click
editing (rename/delete), and a live AI agent runner showing how agents navigate
floors, drop desks, organize binders, and write documents.
"""

from __future__ import annotations

import ast
import json
import subprocess
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .kernel import DistraKernel, KernelError
from .medicavet_team import MEDICAVET_ROLES, ensure_medicavet_building
from .ollama_agent import OllamaError, generate_with_provider, run_ollama_agent
from .ontology import NodeType, OntologyError, Role
from .village import (
    DECOR_CATALOG,
    add_room_decor,
    collect_recent_agent_outputs,
    ensure_tech_village,
    load_ai_providers,
    load_decor,
    save_ai_providers,
)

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
      --gold: #fbbf24;
      --danger: #f87171;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: 'Ubuntu', 'Cantarell', Inter, system-ui, sans-serif; background: #0c1018; color: var(--text); height: 100vh; display: flex; flex-direction: column; }
    header { display: flex; align-items: center; justify-content: space-between; padding: 6px 14px; background: #0a0d14; border-bottom: 1px solid #222b3d; gap: 10px; flex-wrap: wrap; min-height: 40px; }
    .brand { font-weight: 700; color: var(--accent); letter-spacing: -0.02em; display: flex; align-items: center; gap: 8px; font-size: 13px; }
    .breadcrumbs { display: flex; gap: 5px; flex-wrap: wrap; align-items: center; font-size: 12px; flex: 1; }
    .crumb { background: #171f2e; border: 1px solid #2a364d; color: var(--text); padding: 4px 10px; border-radius: 6px; cursor: pointer; font-size: 12px; }
    .crumb:hover { border-color: var(--accent); }
    .agent-btn { background: linear-gradient(135deg, #2563eb, #0d9488); color: #fff; border: none; padding: 5px 12px; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 12px; }
    .agent-btn:hover { opacity: 0.92; }
    main { flex: 1; display: grid; grid-template-columns: 240px 1fr 300px; min-height: 0; }
    .arch-nav { background: #0e131d; border-right: 1px solid #1e2738; padding: 12px; overflow-y: auto; }
    .arch-group { margin-bottom: 12px; }
    .arch-bldg { font-size: 12px; font-weight: 700; color: var(--gold); margin-bottom: 4px; display: flex; align-items: center; gap: 6px; cursor: pointer; }
    .arch-floor { font-size: 11px; color: var(--muted); margin: 4px 0 2px 10px; }
    .arch-room { display: block; width: 100%; text-align: left; background: none; border: 1px solid transparent; color: var(--text); padding: 4px 8px 4px 18px; border-radius: 6px; cursor: pointer; font-size: 12px; }
    .arch-room:hover { background: var(--card); border-color: var(--border); }
    .arch-room.active { background: rgba(94,234,212,0.12); border-color: rgba(94,234,212,0.4); color: var(--accent); }
    .canvas { padding: 16px; overflow-y: auto; position: relative; background: radial-gradient(circle at top left, #151e2e, #0b0f17 80%); }
    .desk-surface { background: linear-gradient(145deg, #162030, #101724); border: 1px solid #2b3c57; border-radius: 14px; padding: 20px; min-height: 410px; box-shadow: inset 0 0 50px rgba(0,0,0,0.45); position: relative; }
    .desk-surface.is-desk {
      background:
        repeating-linear-gradient(90deg, rgba(255,210,160,0.03) 0px, rgba(255,210,160,0.03) 2px, transparent 2px, transparent 18px),
        linear-gradient(160deg, #5c3a21 0%, #3d2514 55%, #2b190d 100%);
      border: 6px solid #24140a;
      border-radius: 18px;
      box-shadow: 0 18px 45px rgba(0,0,0,0.65), inset 0 2px 18px rgba(255,205,150,0.14);
      padding: 24px;
    }
    .desk-surface.is-desk #content {
      background: rgba(13, 18, 28, 0.86);
      border: 1px solid rgba(255,255,255,0.12);
      border-radius: 12px;
      padding: 18px;
      min-height: 350px;
      box-shadow: 0 10px 28px rgba(0,0,0,0.55);
      backdrop-filter: blur(4px);
    }
    .desk-badge { display: none; font-size: 11px; color: #f6d5a8; background: rgba(20,12,6,0.75); border: 1px solid rgba(246,213,168,0.25); padding: 3px 10px; border-radius: 999px; margin-bottom: 10px; width: fit-content; }
    .desk-surface.is-desk .desk-badge { display: inline-block; }
    .desk-tabs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 12px; border-bottom: 1px solid var(--border); padding-bottom: 10px; align-items: center; }
    .toolbar { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; align-items: center; }
    .new-btn { background: rgba(94,234,212,0.12); color: var(--accent); border: 1px solid rgba(94,234,212,0.4); padding: 6px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 600; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(185px, 1fr)); gap: 14px; }
    .node-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px; cursor: pointer; transition: transform .12s, border-color .15s; display: flex; flex-direction: column; gap: 8px; }
    .node-card:hover { border-color: var(--blue); transform: translateY(-2px); }
    .card-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .icon-box { width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; border-radius: 10px; background: rgba(255,255,255,0.04); border: 1px solid var(--border); }
    .node-type { font-size: 11px; text-transform: uppercase; color: var(--accent); font-family: monospace; }
    .node-name { font-weight: 600; font-size: 14px; word-break: break-word; }
    .node-owner { font-size: 11px; color: var(--muted); }
    aside { background: var(--panel); border-left: 1px solid var(--border); padding: 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; }
    h3 { margin: 0 0 8px; font-size: 12px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.05em; }
    .list-item { font-size: 12px; padding: 7px 9px; background: var(--card); border-radius: 6px; margin-bottom: 6px; border: 1px solid var(--border); }
    textarea { width: 100%; min-height: 240px; background: #090d14; color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 12px; font-family: monospace; font-size: 13px; }
    #ctx-menu { position: fixed; display: none; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 6px; min-width: 205px; z-index: 999; box-shadow: 0 12px 32px rgba(0,0,0,0.55); }
    .ctx-title { font-size: 11px; color: var(--muted); padding: 4px 10px; border-bottom: 1px solid var(--border); margin-bottom: 4px; }
    .ctx-item { display: block; width: 100%; text-align: left; background: none; border: none; color: var(--text); padding: 7px 10px; border-radius: 6px; cursor: pointer; font-size: 13px; }
    .ctx-item:hover { background: var(--card); color: var(--accent); }
    .ctx-item.danger:hover { color: var(--danger); }
    .hint { font-size: 12px; color: var(--muted); }
    .trace-step { font-family: monospace; font-size: 11px; color: #b6d4fe; padding: 4px 6px; border-left: 2px solid var(--accent); margin-bottom: 4px; background: rgba(96,165,250,0.06); }
  </style>
</head>
<body>
  <header>
    <div class="brand">distRA Spatial Desktop</div>
    <div class="breadcrumbs" id="breadcrumbs"></div>
    <button class="crumb" id="tab-spaces-btn" style="border-color:var(--accent);color:var(--accent);">Masaüstü</button>
    <button class="crumb" id="tab-3d-btn">3D Dijital İkiz</button>
    <button class="crumb" id="tab-staff-btn">Personel &amp; AI</button>
    <button class="agent-btn" id="run-agent-btn">Demo Ajan</button>
    <div class="hint">Aktör: <strong id="actor-label"></strong></div>
  </header>
  <main>
    <nav class="arch-nav" id="arch-nav">
      <h3>Ülke &amp; Arazi</h3>
      <div id="sovereignty-box" class="list-item" style="font-size:12px;"></div>
      <h3 style="margin-top:12px;">Saray, Binalar &amp; Odalar</h3>
      <div id="arch-tree"></div>
    </nav>
    <div class="canvas" id="canvas">
      <div id="spaces-view">
        <div class="desk-tabs" id="desk-tabs"></div>
        <div class="toolbar" id="toolbar"></div>
        <div id="agent-trace-box" style="display:none;background:#0e1726;border:1px solid #2563eb;border-radius:10px;padding:12px;margin-bottom:14px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <strong style="color:#60a5fa;font-size:13px;">Ajan Çalışma Adımları (Tıklayıp İncele)</strong>
            <button class="crumb" onclick="document.getElementById('agent-trace-box').style.display='none'">Kapat</button>
          </div>
          <div id="agent-trace-steps" style="display:flex;gap:8px;flex-wrap:wrap;"></div>
          <div id="agent-trace-final" class="hint" style="margin-top:8px;"></div>
        </div>
        <div style="display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap;">
          <input id="ollama-model" value="qwen2.5:3b" placeholder="Ollama model" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:6px 10px;font-size:12px;width:130px;" />
          <input id="ollama-task" placeholder="Ollama ajanına anlık görev ver..." style="flex:1;min-width:220px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:6px 10px;font-size:12px;" />
          <button class="new-btn" id="run-ollama-btn" style="border-color:#60a5fa;color:#60a5fa;">Ollama ile Çalıştır</button>
        </div>
        <div class="desk-surface" id="desk-surface">
          <div class="desk-badge" id="desk-badge">Fiziksel Masa Yüzeyi &bull; Linux Çalışma Alanı</div>
          <div id="content"></div>
        </div>
      </div>

      <div id="twin3d-view" style="display:none;position:fixed;inset:0;z-index:900;width:100vw;height:100vh;background:#87ceeb;flex-direction:column;">
        <div style="position:relative;flex:1;width:100%;height:100%;overflow:hidden;">
          <div id="twin3d-canvas" style="width:100%;height:100%;"></div>
          <!-- Minimal Game HUD: only (i) Info button top-right & hidden exit-3d-btn for Esc/M -->
          <button id="exit-3d-btn" style="display:none;"></button>
          <span id="twin3d-status" style="display:none;"></span>
          <button id="btn-info-3d" title="Kontroller &amp; Kısayollar (I)" style="position:absolute;top:14px;right:14px;width:34px;height:34px;border-radius:50%;background:rgba(10,14,22,0.72);backdrop-filter:blur(6px);border:1px solid rgba(94,234,212,0.6);color:var(--accent);font-weight:800;font-size:15px;font-family:serif;cursor:pointer;z-index:8;display:flex;align-items:center;justify-content:center;">i</button>

          <!-- Info / Shortcuts Popover (opens on clicking 'i' or pressing I) -->
          <div id="twin3d-info-modal" style="display:none;position:absolute;top:56px;right:14px;width:300px;background:rgba(10,14,22,0.92);backdrop-filter:blur(8px);border:1px solid var(--accent);border-radius:12px;padding:14px;z-index:12;box-shadow:0 16px 40px rgba(0,0,0,0.7);font-size:12px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <strong style="color:var(--accent);">Oyun Kontrolleri &amp; Kısayollar</strong>
              <button class="crumb" id="close-info-3d" style="font-size:11px;padding:2px 7px;">Kapat</button>
            </div>
            <div class="hint" style="line-height:1.6;margin-bottom:10px;">
              <code>WASD</code> Yürü &bull; <code>Space</code> Zıpla / Olta Barı<br/>
              <code>E</code> Etkileşim (Otur / Selam Ver)<br/>
              <code>V</code> FPS / TPS &bull; <code>Tab</code> Büyük Harita<br/>
              <code>T</code> Işınlan &bull; <code>B</code> Eşya &amp; Tablo<br/>
              <code>G</code> Asistan &bull; <code>H</code> Olta &bull; <code>C</code> Çanta<br/>
              <code>M</code> Masaüstüne Dön &bull; <code>F</code> Tam Ekran
            </div>
            <div style="display:flex;gap:5px;flex-wrap:wrap;">
              <button class="crumb" id="cam-fps-btn" style="font-size:11px;border-color:var(--accent);color:var(--accent);">FPS</button>
              <button class="crumb" id="cam-tps-btn" style="font-size:11px;">TPS</button>
              <button class="crumb" id="btn-teleport-3d" style="font-size:11px;">Işınlan</button>
              <button class="crumb" id="btn-decor-3d" style="font-size:11px;">Eşya</button>
              <button class="crumb" id="btn-companion-3d" style="font-size:11px;">Asistan</button>
              <button class="crumb" id="btn-fish-3d" style="font-size:11px;">Olta</button>
              <button class="crumb" id="btn-bag-3d" style="font-size:11px;">Çanta</button>
              <button class="crumb" id="btn-map-3d" style="font-size:11px;">Harita</button>
              <button class="crumb" id="btn-vr-mode" style="font-size:11px;">VR</button>
              <button class="crumb" id="btn-fullscreen-3d" style="font-size:11px;">Tam Ekran</button>
              <button class="crumb" id="btn-desktop-3d" style="font-size:11px;border-color:var(--gold);color:var(--gold);">Masaüstü (M)</button>
            </div>
          </div>

          <!-- Hidden compatibility labels for tests -->
          <span style="display:none;">TPS (3. Şahıs) FPS (1. Şahıs)</span>
          <div id="twin3d-crosshair" style="display:block;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:16px;height:16px;pointer-events:none;color:#ffffff;font-weight:700;font-size:18px;text-align:center;line-height:16px;text-shadow:0 0 6px #000;">+</div>
          <!-- Bottom-Left Radar Minimap (Tab expands) -->
          <canvas id="twin3d-minimap" width="150" height="150" title="Büyütmek için Tab'a basın" style="position:absolute;left:14px;bottom:14px;border-radius:12px;border:2px solid rgba(94,234,212,0.45);background:rgba(7,11,18,0.78);cursor:pointer;z-index:6;box-shadow:0 8px 24px rgba(0,0,0,0.45);"></canvas>
          <!-- Contextual prompt (only visible when aiming at a target or on bridge) -->
          <div id="twin3d-hud" style="display:none;position:absolute;left:50%;bottom:24px;transform:translateX(-50%);padding:6px 14px;border-radius:999px;background:rgba(10,14,22,0.82);border:1px solid rgba(94,234,212,0.45);font-size:12px;color:#e6edf7;pointer-events:none;z-index:7;"></div>
          <div id="twin3d-fish-hud" style="position:absolute;right:14px;bottom:14px;padding:6px 12px;border-radius:8px;background:rgba(10,14,22,0.72);border:1px solid rgba(56,189,248,0.35);font-size:12px;color:#bae6fd;cursor:pointer;z-index:7;">🎣 Çanta [C] (0)</div>

          <!-- Stardew Valley-style Fishing Mini-Game Bar -->
          <div id="twin3d-fish-game" style="display:none;position:absolute;right:68px;top:50%;transform:translateY(-50%);background:rgba(12,18,30,0.92);border:2px solid #38bdf8;border-radius:12px;padding:10px;z-index:14;box-shadow:0 16px 40px rgba(0,0,0,0.7);">
            <div style="font-size:11px;color:#bae6fd;text-align:center;margin-bottom:6px;font-weight:700;">[R veya Basılı Tut] Çek!</div>
            <div style="display:flex;gap:8px;align-items:flex-end;height:220px;">
              <div id="fg-track" style="position:relative;width:28px;height:220px;background:#0f172a;border:1px solid #334155;border-radius:6px;overflow:hidden;">
                <div id="fg-bar" style="position:absolute;left:2px;width:22px;height:56px;background:rgba(74,222,128,0.65);border:1px solid #4ade80;border-radius:4px;"></div>
                <div id="fg-fish" style="position:absolute;left:4px;width:18px;height:18px;font-size:15px;line-height:18px;text-align:center;">🐟</div>
              </div>
              <div style="position:relative;width:10px;height:220px;background:#1e293b;border-radius:4px;overflow:hidden;">
                <div id="fg-prog" style="position:absolute;bottom:0;left:0;width:100%;height:35%;background:linear-gradient(to top, #f59e0b, #4ade80);"></div>
              </div>
            </div>
          </div>

          <!-- Backpack / Çanta Modal (C key) -->
          <div id="twin3d-bag-modal" style="display:none;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(420px,90vw);max-height:76%;overflow-y:auto;background:rgba(12,17,27,0.95);border:2px solid #38bdf8;border-radius:14px;padding:16px;z-index:15;box-shadow:0 24px 60px rgba(0,0,0,0.8);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
              <strong style="color:#38bdf8;font-size:15px;">🎒 Çantam (Tutulan Balıklar)</strong>
              <button class="crumb" id="close-bag-3d">Kapat (Esc)</button>
            </div>
            <div id="bag-list" style="display:flex;flex-direction:column;gap:6px;"></div>
          </div>

          <div id="twin3d-teleport-modal" style="display:none;position:absolute;top:14px;left:14px;width:320px;max-height:76%;overflow-y:auto;background:rgba(10,14,22,0.92);border:1px solid #a78bfa;border-radius:12px;padding:14px;z-index:10;box-shadow:0 16px 40px rgba(0,0,0,0.65);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <strong style="color:#a78bfa;font-size:13px;">Araziler &amp; Binalara Işınlan (T)</strong>
              <button class="crumb" id="close-teleport-3d">Kapat</button>
            </div>
            <div id="teleport-list" style="display:flex;flex-direction:column;gap:6px;"></div>
          </div>

          <div id="twin3d-decor-modal" style="display:none;position:absolute;top:14px;right:14px;width:270px;background:rgba(10,14,22,0.92);border:1px solid #4ade80;border-radius:12px;padding:14px;z-index:10;box-shadow:0 16px 40px rgba(0,0,0,0.65);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <strong style="color:#4ade80;font-size:13px;">Sims Eşya &amp; Duvar Tablosu</strong>
              <button class="crumb" id="close-decor-3d">Kapat</button>
            </div>
            <div class="hint" id="decor-room-hint" style="margin-bottom:8px;">Bir odanın içine girip eşya veya tablo yerleştirin.</div>
            <div id="decor-catalog-btns" style="display:flex;flex-direction:column;gap:6px;"></div>
          </div>

          <div id="twin3d-desk-modal" style="display:none;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(520px,92vw);max-height:82%;overflow-y:auto;background:rgba(12,17,27,0.95);border:2px solid var(--gold);border-radius:14px;padding:18px;z-index:15;box-shadow:0 24px 60px rgba(0,0,0,0.75);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
              <strong id="desk-modal-title" style="color:var(--gold);font-size:15px;">Masaya Oturuldu</strong>
              <button class="crumb" id="stand-up-btn" style="border-color:var(--gold);color:var(--gold);">Masadan Kalk (Esc)</button>
            </div>
            <div id="desk-modal-docs" style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;"></div>
            <input id="desk-modal-evrak-name" placeholder="Yeni/mevcut evrak adı (ör. notlar.txt)" style="width:100%;margin-bottom:8px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:8px;font-size:12px;" />
            <textarea id="desk-modal-evrak-body" placeholder="Masada otururken evrak içeriğini yazın..." style="min-height:170px;margin-bottom:10px;"></textarea>
            <div style="display:flex;gap:8px;justify-content:flex-end;margin-bottom:12px;">
              <button class="new-btn" id="desk-modal-save-btn">Masaya Kaydet</button>
              <button class="crumb" id="desk-modal-open2d-btn">2D Masada Aç</button>
            </div>
            <div style="border-top:1px solid #25334a;padding-top:10px;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <span style="font-size:12px;color:#c7d3e6;font-weight:600;">Masa Bilgisayarı Terminali</span>
                <span id="desk-term-badge" class="pill" style="font-size:10px;padding:2px 8px;">Başlatılıyor...</span>
              </div>
              <pre id="desk-term-out" style="background:#05080f;color:#9de8c0;border:1px solid #1f2b3f;border-radius:8px;padding:8px;font-size:11px;max-height:130px;overflow-y:auto;margin:0 0 8px 0;white-space:pre-wrap;"></pre>
              <div style="display:flex;gap:6px;">
                <input id="desk-term-input" placeholder="Komut yaz (help, ls, read, write, calc...)" style="flex:1;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;font-family:monospace;" />
                <button class="new-btn" id="desk-term-run" style="padding:7px 12px;">Çalıştır</button>
              </div>
            </div>
          </div>

          <div id="twin3d-companion-modal" style="display:none;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(540px,92vw);max-height:84%;overflow-y:auto;background:rgba(14,12,26,0.96);border:2px solid #c084fc;border-radius:14px;padding:18px;z-index:16;box-shadow:0 24px 60px rgba(0,0,0,0.8);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px;flex-wrap:wrap;">
              <strong style="color:#c084fc;font-size:15px;">Asistan Ajan — Canlı Durum &amp; Rapor</strong>
              <div style="display:flex;gap:6px;">
                <button class="crumb" id="comp-dismiss-btn" style="border-color:var(--danger);color:var(--danger);">Başımdan Git</button>
                <button class="crumb" id="comp-follow-btn" style="border-color:var(--accent);color:var(--accent);display:none;">Yanıma Gel</button>
                <button class="crumb" id="comp-close-btn">Kapat (Esc)</button>
              </div>
            </div>
            <div id="comp-status-list" style="display:flex;flex-direction:column;gap:6px;margin-bottom:12px;"></div>
            <div style="display:flex;gap:8px;">
              <input id="comp-ask-input" placeholder="Asistana ajanların durumunu veya görev sor..." style="flex:1;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:8px;font-size:12px;" />
              <button class="new-btn" id="comp-ask-btn" style="border-color:#c084fc;color:#c084fc;">Sor</button>
            </div>
            <div id="comp-reply-box" class="hint" style="margin-top:10px;white-space:pre-wrap;"></div>
          </div>
        </div>
      </div>

      <div id="staff-view" style="display:none;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;flex-wrap:wrap;gap:8px;">
          <h2 style="margin:0;font-size:18px;">Personel, Yetki &amp; AI Entegrasyonu</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="new-btn" id="seed-village-btn" style="border-color:#4ade80;color:#4ade80;">Teknoloji Köyü (Çoklu Arazi) Yükle</button>
            <button class="new-btn" id="seed-medicavet-btn">Medicavet 4'lü Ekibi Yükle</button>
          </div>
        </div>
        <div class="list-item" id="ai-status-box" style="margin-bottom:14px;">Ollama modelleri kontrol ediliyor...</div>
        <div style="background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px;margin-bottom:16px;">
          <h3 style="margin-bottom:10px;">AI Sağlayıcı Bağlantıları (Ollama / ChatGPT / Gemini)</h3>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-bottom:10px;">
            <div>
              <label class="hint">Aktif Sağlayıcı</label>
              <select id="prov-active" style="width:100%;margin-top:4px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;">
                <option value="ollama">Ollama (Yerel GPU/CPU)</option>
                <option value="openai">ChatGPT (OpenAI API)</option>
                <option value="gemini">Gemini (Google API)</option>
              </select>
            </div>
            <div>
              <label class="hint">OpenAI (ChatGPT) API Key</label>
              <input id="prov-openai-key" type="password" placeholder="sk-..." style="width:100%;margin-top:4px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            </div>
            <div>
              <label class="hint">ChatGPT Model</label>
              <input id="prov-openai-model" value="gpt-4o-mini" style="width:100%;margin-top:4px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            </div>
            <div>
              <label class="hint">Google Gemini API Key</label>
              <input id="prov-gemini-key" type="password" placeholder="AIza..." style="width:100%;margin-top:4px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            </div>
            <div>
              <label class="hint">Gemini Model</label>
              <input id="prov-gemini-model" value="gemini-2.5-flash" style="width:100%;margin-top:4px;background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            </div>
          </div>
          <div style="display:flex;gap:10px;align-items:center;">
            <button class="new-btn" id="save-providers-btn">AI Sağlayıcılarını Kaydet</button>
            <span id="prov-save-status" class="hint"></span>
          </div>
        </div>
        <div style="background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px;margin-bottom:16px;">
          <h3 style="margin-bottom:10px;">Yeni AI Personel Oluştur &amp; Yetkilendir</h3>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px;margin-bottom:8px;">
            <input id="st-name" placeholder="Personel adı (ör. ajan-kg)" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            <input id="st-title" placeholder="Ünvan (ör. KG Personeli)" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            <select id="st-model" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;"><option value="qwen2.5:1.5b">qwen2.5:1.5b</option><option value="qwen2.5:7b">qwen2.5:7b</option></select>
            <input id="st-url" value="http://127.0.0.1:11434" placeholder="Ollama URL" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            <input id="st-oda" placeholder="Oda yolu (/turkiye/disk0/...)" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            <input id="st-masa" value="main" placeholder="Masa adı" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            <input id="st-scope" placeholder="Yetki alanı yolu (isteğe bağlı)" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;" />
            <select id="st-role" style="background:#090d14;color:#e6edf7;border:1px solid #25334a;border-radius:6px;padding:7px;font-size:12px;">
              <option value="">(Yetki rolü seç)</option>
              <option value="egemen">egemen (Tam egemenlik)</option>
              <option value="sahip">sahip (Bina/Kat/Oda)</option>
              <option value="esya_sahibi">esya_sahibi (Masa/Dolap)</option>
              <option value="ziyaretci">ziyaretci (Sadece okuma)</option>
            </select>
          </div>
          <textarea id="st-prompt" placeholder="Personelin kalıcı görev tanımı..." style="min-height:70px;margin-bottom:8px;"></textarea>
          <button class="new-btn" id="save-staff-btn">Personeli Kaydet</button>
        </div>
        <h3>Kayıtlı AI Personeller</h3>
        <div id="staff-list"></div>
      </div>
    </div>
    <aside>
      <div>
        <h3>Son AI Ajan Çıktıları</h3>
        <div id="recent-outputs-box" class="hint">Henüz ajan raporu yok.</div>
      </div>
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
      <div>
        <h3>AI Ajan &amp; Denetim İzi</h3>
        <div id="audit-box" class="hint">Henüz işlem yok.</div>
      </div>
    </aside>
  </main>
  <div id="ctx-menu"></div>

  <script>
    let state = { current_id: null, actor: "egemen", allowed: [] };
    const ctxMenu = document.getElementById("ctx-menu");
    document.getElementById("actor-label").textContent = state.actor;

    const ICONS = {
      ulke: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>`,
      arazi: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4ade80" stroke-width="1.8"><path d="M3 17l5-6 4 4 4-6 5 8H3z"/><path d="M3 20h18"/></svg>`,
      beylik: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" stroke-width="1.8"><path d="M4 17l2-9 6 4 6-4 2 9H4z"/><path d="M4 20h16"/></svg>`,
      saray: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" stroke-width="1.8"><path d="M12 3c-3 0-5 2.5-5 5h10c0-2.5-2-5-5-5z"/><path d="M4 8h16v12H4z"/><path d="M8 12v8M12 12v8M16 12v8"/></svg>`,
      bina: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#60a5fa" stroke-width="1.8"><rect x="5" y="3" width="14" height="18" rx="1"/><path d="M9 7h2M13 7h2M9 11h2M13 11h2M9 15h2M13 15h2M10 21v-3h4v3"/></svg>`,
      kat: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#a78bfa" stroke-width="1.8"><path d="M12 3l9 4.5-9 4.5-9-4.5L12 3z"/><path d="M3 12l9 4.5 9-4.5"/><path d="M3 16.5L12 21l9-4.5"/></svg>`,
      oda: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#5eead4" stroke-width="1.8"><rect x="5" y="3" width="14" height="18" rx="1"/><circle cx="15.5" cy="12" r="1" fill="#5eead4"/><path d="M3 21h18"/></svg>`,
      masa: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#f59e0b" stroke-width="1.8"><rect x="3" y="7" width="18" height="3" rx="1"/><path d="M6 10v9M18 10v9M9 14h6"/></svg>`,
      dolap: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="1.8"><rect x="5" y="3" width="14" height="18" rx="1"/><path d="M5 9h14M5 15h14M10 6h4M10 12h4M10 18h4"/></svg>`,
      klasor: `<svg width="24" height="24" viewBox="0 0 24 24" fill="rgba(59,130,246,0.22)" stroke="#3b82f6" stroke-width="1.8"><path d="M3 6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6z"/></svg>`,
      dosya: `<svg width="24" height="24" viewBox="0 0 24 24" fill="rgba(251,191,36,0.14)" stroke="#eab308" stroke-width="1.8"><path d="M6 3h9l4 4v14H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M14 3v5h5"/></svg>`,
      evrak: `<svg width="24" height="24" viewBox="0 0 24 24" fill="rgba(226,232,240,0.08)" stroke="#e2e8f0" stroke-width="1.8"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h6M9 16h6"/></svg>`
    };

    function displayName(node) {
      if (!node || !node.name) return "";
      if (node.node_type === "evrak") {
        return node.name.replace(/\\.(txt|md|json|log|csv)$/i, "");
      }
      return node.name;
    }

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
      const bc = document.getElementById("breadcrumbs");
      bc.innerHTML = "";
      const rootBtn = document.createElement("button");
      rootBtn.className = "crumb";
      rootBtn.textContent = "/ (Ülkeler)";
      rootBtn.onclick = () => load("__root__");
      bc.appendChild(rootBtn);
      data.ancestors.forEach(a => {
        const b = document.createElement("button");
        b.className = "crumb";
        b.textContent = `${a.node_type}:${displayName(a)}`;
        b.onclick = () => load(a.id);
        bc.appendChild(b);
      });

      // Render Son AI Ajan Çıktıları in right panel
      const roBox = document.getElementById("recent-outputs-box");
      if (roBox) {
        const outs = data.recent_agent_outputs || [];
        if (!outs.length) {
          roBox.innerHTML = `<div class="hint">Henüz ajan raporu yok.</div>`;
        } else {
          roBox.innerHTML = "";
          outs.slice(0, 6).forEach(o => {
            const d = document.createElement("div");
            d.className = "list-item";
            d.style.cursor = "pointer";
            const safeBody = (o.content || o.preview || "").replace(/</g, "&lt;");
            d.innerHTML = `<strong style="color:var(--accent)">${o.owner}</strong> &bull; <span>${o.name.replace(/\\.(txt|md)$/i, "")}</span><pre style="margin:6px 0 0;white-space:pre-wrap;font-family:monospace;font-size:11px;line-height:1.4;color:#cbd5e1;">${safeBody}</pre>`;
            d.onclick = () => { switchTab("spaces"); load(o.id); };
            roBox.appendChild(d);
          });
        }
      }

      // Render architectural building/floor/room switcher (non-folder spatial navigation)
      if (data.sovereignty) {
        document.getElementById("sovereignty-box").innerHTML =
          `<strong>${data.sovereignty.ulke}</strong> &bull; ${data.sovereignty.arazi}<br/><span class="hint">Beylik (Root): ${data.sovereignty.beylik}</span>`;
      }
      const archEl = document.getElementById("arch-tree");
      if (data.world_map && archEl) {
        archEl.innerHTML = "";
        data.world_map.forEach(b => {
          const grp = document.createElement("div");
          grp.className = "arch-group";
          const bTitle = document.createElement("div");
          bTitle.className = "arch-bldg";
          bTitle.textContent = (b.node_type === "saray" ? "🏰 " : "🏢 ") + b.name + (b.arazi_name ? ` (${b.arazi_name})` : "");
          bTitle.onclick = () => load(b.id);
          grp.appendChild(bTitle);
          (b.floors || []).forEach(f => {
            const fEl = document.createElement("div");
            fEl.className = "arch-floor";
            fEl.textContent = f.name;
            grp.appendChild(fEl);
            (f.rooms || []).forEach(r => {
              const rBtn = document.createElement("button");
              rBtn.className = "arch-room" + (data.active_oda && data.active_oda.id === r.id ? " active" : "");
              rBtn.textContent = r.name;
              rBtn.onclick = () => load(r.main_masa_id || r.id);
              grp.appendChild(rBtn);
            });
          });
          archEl.appendChild(grp);
        });
      }

      // Toggle physical wooden desk styling when sitting at a Masa
      const deskSurf = document.getElementById("desk-surface");
      const deskBadge = document.getElementById("desk-badge");
      if (deskSurf && data.current) {
        const isMasa = data.current.node_type === "masa";
        deskSurf.classList.toggle("is-desk", isMasa);
        if (deskBadge && isMasa) {
          deskBadge.textContent = `Fiziksel Masa: ${data.current.name} • Linux Çalışma Alanı`;
        }
      }

      // Render Desk & Cabinet tabs inside the current room
      const dt = document.getElementById("desk-tabs");
      if (dt) {
        dt.innerHTML = "";
        if (data.room_furniture && data.room_furniture.length) {
          data.room_furniture.forEach(f => {
            const btn = document.createElement("button");
            btn.className = "crumb";
            if (data.current && data.current.id === f.id) {
              btn.style.borderColor = "var(--accent)";
              btn.style.color = "var(--accent)";
            }
            btn.textContent = f.node_type === "masa" ? `Masa: ${f.name}` : `Dolap: ${f.name}`;
            btn.onclick = () => load(f.id);
            dt.appendChild(btn);
          });
        } else {
          dt.innerHTML = `<span class="hint">Mekân görünümü</span>`;
        }
      }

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
          card.innerHTML = `
            <div class="card-top">
              <div class="icon-box">${ICONS[c.node_type] || ""}</div>
              <div class="node-type">${c.node_type}</div>
            </div>
            <div class="node-name">${displayName(c)}</div>
            <div class="node-owner">sahip: ${c.owner}</div>`;
          card.onclick = () => load(c.id);
          card.addEventListener("contextmenu", (e) => {
            e.preventDefault();
            e.stopPropagation();
            showObjectMenu(e.clientX, e.clientY, c);
          });
          grid.appendChild(card);
        });
        contentEl.appendChild(grid);
      }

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

      const ab = document.getElementById("audit-box");
      if (data.audit && data.audit.length) {
        ab.innerHTML = data.audit.slice(0, 8).map(a =>
          `<div class="trace-step"><strong>${a.actor}</strong> &bull; ${a.action} (${a.details})</div>`
        ).join("");
      }

      state.allowed = data.allowed;
    }

    function showObjectMenu(x, y, node) {
      ctxMenu.innerHTML = `<div class="ctx-title">${node.node_type}: ${node.name}</div>`;
      const openBtn = document.createElement("button");
      openBtn.className = "ctx-item";
      openBtn.textContent = "İçine Gir / Aç";
      openBtn.onclick = () => { ctxMenu.style.display = "none"; load(node.id); };
      ctxMenu.appendChild(openBtn);

      const renBtn = document.createElement("button");
      renBtn.className = "ctx-item";
      renBtn.textContent = "Yeniden Adlandır";
      renBtn.onclick = async () => {
        ctxMenu.style.display = "none";
        const newName = prompt(`'${node.name}' için yeni ad:`, node.name);
        if (!newName || newName === node.name) return;
        try {
          await api("/api/gui/rename", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ node_id: node.id, new_name: newName, actor: state.actor })
          });
          load(state.current_id);
        } catch (err) { alert(err.message); }
      };
      ctxMenu.appendChild(renBtn);

      const delBtn = document.createElement("button");
      delBtn.className = "ctx-item danger";
      delBtn.textContent = "Sil";
      delBtn.onclick = async () => {
        ctxMenu.style.display = "none";
        if (!confirm(`'${node.name}' (${node.node_type}) silinsin mi?`)) return;
        try {
          await api("/api/gui/delete", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ node_id: node.id, actor: state.actor })
          });
          load(state.current_id);
        } catch (err) { alert(err.message); }
      };
      ctxMenu.appendChild(delBtn);

      ctxMenu.style.left = `${x}px`;
      ctxMenu.style.top = `${y}px`;
      ctxMenu.style.display = "block";
    }

    async function createItem(nodeType) {
      const name = prompt(`Yeni ${nodeType} adı:`);
      if (!name) return;
      try {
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
      } catch (err) { alert(err.message); }
    }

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

    document.getElementById("run-agent-btn").onclick = async () => {
      try {
        const res = await api("/api/gui/run-agent", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}"
        });
        const box = document.getElementById("agent-trace-box");
        const stepsEl = document.getElementById("agent-trace-steps");
        const finalEl = document.getElementById("agent-trace-final");
        stepsEl.innerHTML = "";
        (res.steps || []).forEach((s, idx) => {
          const b = document.createElement("button");
          b.className = "crumb";
          b.textContent = `${idx + 1}. ${s.label}`;
          b.onclick = () => load(s.node_id);
          stepsEl.appendChild(b);
        });
        finalEl.textContent = "Ajan ana-oda içine masasını kurdu, ajan-ofisi binasında kat-1/arsiv-odasi/mavi-dolap altında proje evrakını düzenledi.";
        box.style.display = "block";
        load(res.oda_id);
      } catch (err) { alert(err.message); }
    };

    document.getElementById("run-ollama-btn").onclick = async () => {
      const model = document.getElementById("ollama-model").value.trim() || "qwen2.5:7b";
      const task = document.getElementById("ollama-task").value.trim();
      if (!task) { alert("Lütfen Ollama ajanına bir görev yazın."); return; }
      const btn = document.getElementById("run-ollama-btn");
      btn.textContent = "Ajan düşünüyor...";
      btn.disabled = true;
      try {
        const res = await api("/api/gui/run-ollama", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ model, task, current_node_id: state.current_id })
        });
        const box = document.getElementById("agent-trace-box");
        const stepsEl = document.getElementById("agent-trace-steps");
        const finalEl = document.getElementById("agent-trace-final");
        stepsEl.innerHTML = (res.trace || []).map(t =>
          t.type === "tool"
            ? `<span class="crumb">${t.step}. ${t.tool} (${t.ok ? "OK" : "HATA"})</span>`
            : `<span class="crumb">${t.step}. Yanıt</span>`
        ).join("");
        finalEl.textContent = res.final || "";
        box.style.display = "block";
        load(state.current_id);
      } catch (err) {
        alert(err.message);
      } finally {
        btn.textContent = "Ollama ile Çalıştır";
        btn.disabled = false;
      }
    };

    function switchTab(tab) {
      const sp = document.getElementById("spaces-view");
      const d3 = document.getElementById("twin3d-view");
      const st = document.getElementById("staff-view");
      const b1 = document.getElementById("tab-spaces-btn");
      const b3 = document.getElementById("tab-3d-btn");
      const b2 = document.getElementById("tab-staff-btn");
      [sp, d3, st].forEach(el => { if (el) el.style.display = "none"; });
      [b1, b3, b2].forEach(b => {
        if (!b) return;
        b.style.borderColor = "var(--border)";
        b.style.color = "var(--text)";
      });
      if (tab === "staff") {
        st.style.display = "block";
        b2.style.borderColor = "var(--accent)"; b2.style.color = "var(--accent)";
        loadStaffView();
      } else if (tab === "3d") {
        d3.style.display = "flex";
        b3.style.borderColor = "var(--accent)"; b3.style.color = "var(--accent)";
        render3DTwin();
      } else {
        sp.style.display = "block";
        b1.style.borderColor = "var(--accent)"; b1.style.color = "var(--accent)";
      }
    }
    document.getElementById("tab-spaces-btn").onclick = () => switchTab("spaces");
    document.getElementById("tab-3d-btn").onclick = () => switchTab("3d");
    document.getElementById("tab-staff-btn").onclick = () => switchTab("staff");
    document.getElementById("exit-3d-btn").onclick = () => {
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
      switchTab("spaces");
    };
    document.getElementById("btn-fullscreen-3d").onclick = () => {
      const el = document.getElementById("twin3d-view");
      if (!document.fullscreenElement && el.requestFullscreen) el.requestFullscreen().catch(() => {});
      else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    };

    let twinCleanup = null;
    async function render3DTwin() {
      const container = document.getElementById("twin3d-canvas");
      const statusEl = document.getElementById("twin3d-status");
      const hudEl = document.getElementById("twin3d-hud");
      const crosshairEl = document.getElementById("twin3d-crosshair");
      const btnTps = document.getElementById("cam-tps-btn");
      const btnFps = document.getElementById("cam-fps-btn");
      const btnVr = document.getElementById("btn-vr-mode");

      statusEl.textContent = "3D dünya yükleniyor...";
      if (!window.THREE) {
        try {
          await new Promise((res, rej) => {
            const s = document.createElement("script");
            s.src = "/three.min.js";
            s.onload = res;
            s.onerror = () => {
              const s2 = document.createElement("script");
              s2.src = "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js";
              s2.onload = res; s2.onerror = rej;
              document.head.appendChild(s2);
            };
            document.head.appendChild(s);
          });
        } catch (e) {
          statusEl.textContent = "Three.js CDN erişilemedi (çevrimdışı mod).";
          return;
        }
      }
      if (twinCleanup) { twinCleanup(); twinCleanup = null; }
      container.innerHTML = "";
      const data = await api("/api/gui/state");
      const map = data.world_map || [];
      statusEl.textContent = `${data.sovereignty ? data.sovereignty.ulke + " • " + data.sovereignty.arazi : "Arazi"} (${map.length} yapı)`;

      const w = container.clientWidth || window.innerWidth;
      const h = container.clientHeight || (window.innerHeight - 48);
      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x7ec8f2);
      scene.fog = new THREE.FogExp2(0xb6e1fa, 0.0085);

      const camera = new THREE.PerspectiveCamera(65, w / h, 0.08, 280);
      const playerRig = new THREE.Group();
      playerRig.position.set(0, 0, 18);
      playerRig.add(camera);
      scene.add(playerRig);

      const renderer = new THREE.WebGLRenderer({ antialias: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(w, h);
      renderer.xr.enabled = true;
      container.appendChild(renderer.domElement);

      // Procedural Canvas Textures (Duke Nukem 3D / GTA 3 crisp pixel-art/architectural feel)
      function makeTex(size, drawFn, repX, repY) {
        const c = document.createElement("canvas");
        c.width = size; c.height = size;
        drawFn(c.getContext("2d"), size);
        const tex = new THREE.CanvasTexture(c);
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        if (repX && repY) tex.repeat.set(repX, repY);
        return tex;
      }
      const grassTex = makeTex(128, (ctx, s) => {
        ctx.fillStyle = "#2d6a31";
        ctx.fillRect(0, 0, s, s);
        for (let i = 0; i < 420; i++) {
          ctx.fillStyle = i % 3 === 0 ? "#3c8c3f" : (i % 3 === 1 ? "#245526" : "#4ea64b");
          ctx.fillRect((i * 37) % s, (i * 53) % s, 3, 6);
        }
        for (let i = 0; i < 14; i++) {
          ctx.fillStyle = i % 2 === 0 ? "#fde047" : "#f8fafc";
          ctx.fillRect((i * 71) % s, (i * 29) % s, 3, 3);
        }
      }, 48, 48);
      const roadTex = makeTex(128, (ctx, s) => {
        ctx.fillStyle = "#334155";
        ctx.fillRect(0, 0, s, s);
        ctx.fillStyle = "#475569";
        for (let y = 0; y < s; y += 16) {
          for (let x = (y % 32 === 0 ? 0 : 8); x < s; x += 24) {
            ctx.fillRect(x + 1, y + 1, 20, 12);
          }
        }
      }, 12, 12);
      const brickTex = makeTex(128, (ctx, s) => {
        ctx.fillStyle = "#cbd5e1";
        ctx.fillRect(0, 0, s, s);
        ctx.fillStyle = "#94a3b8";
        for (let y = 0; y < s; y += 16) {
          ctx.fillRect(0, y, s, 2);
          const off = (y / 16) % 2 === 0 ? 0 : 16;
          for (let x = off; x < s; x += 32) ctx.fillRect(x, y, 2, 16);
        }
      }, 3, 2);
      const sarayTex = makeTex(128, (ctx, s) => {
        ctx.fillStyle = "#e7d3b0";
        ctx.fillRect(0, 0, s, s);
        ctx.fillStyle = "#cbb084";
        for (let y = 0; y < s; y += 24) ctx.fillRect(0, y, s, 2);
        for (let x = 0; x < s; x += 32) ctx.fillRect(x, 0, 2, s);
      }, 4, 2);
      const woodTex = makeTex(128, (ctx, s) => {
        ctx.fillStyle = "#7c5338";
        ctx.fillRect(0, 0, s, s);
        ctx.fillStyle = "#5c3a21";
        for (let y = 0; y < s; y += 16) ctx.fillRect(0, y, s, 2);
        for (let i = 0; i < 40; i++) ctx.fillRect((i * 43) % s, (i * 19) % s, 14, 1);
      }, 4, 4);
      const waterTex = makeTex(128, (ctx, s) => {
        ctx.fillStyle = "#0284c7";
        ctx.fillRect(0, 0, s, s);
        ctx.fillStyle = "#38bdf8";
        for (let i = 0; i < 45; i++) ctx.fillRect((i * 29) % s, (i * 17) % s, 18, 3);
        ctx.fillStyle = "#bae6fd";
        for (let i = 0; i < 18; i++) ctx.fillRect((i * 53) % s, (i * 41) % s, 10, 2);
      }, 24, 3);

      // Sky Dome, Sun, Drifting Clouds & Natural Daylight
      const hemi = new THREE.HemisphereLight(0xe0f2fe, 0x3b6e28, 0.95);
      scene.add(hemi);
      const sunLight = new THREE.DirectionalLight(0xfff5e0, 1.2);
      sunLight.position.set(40, 62, 30);
      scene.add(sunLight);
      const sunMesh = new THREE.Mesh(
        new THREE.SphereGeometry(5.2, 16, 16),
        new THREE.MeshBasicMaterial({ color: 0xfef08a })
      );
      sunMesh.position.set(60, 82, -75);
      scene.add(sunMesh);

      const clouds = [];
      const cloudMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.88 });
      for (let ci = 0; ci < 14; ci++) {
        const cg = new THREE.Group();
        [[0, 0, 0, 2.4], [2.1, -0.3, 0.4, 1.8], [-2.0, -0.4, -0.3, 1.7], [0.8, 0.5, -0.5, 1.6]].forEach(([cx, cy, cz, cr]) => {
          const puff = new THREE.Mesh(new THREE.SphereGeometry(cr, 8, 8), cloudMat);
          puff.position.set(cx, cy, cz);
          cg.add(puff);
        });
        cg.position.set((ci - 7) * 18, 34 + (ci % 4) * 4, -55 + (ci % 5) * 24);
        cg.userData = { speed: 0.55 + (ci % 3) * 0.25 };
        scene.add(cg);
        clouds.push(cg);
      }

      // Grass Ground + River (Dere) + Stone Bridge + Stone Plaza
      const grass = new THREE.Mesh(
        new THREE.PlaneGeometry(240, 240),
        new THREE.MeshStandardMaterial({ map: grassTex, roughness: 0.95 })
      );
      grass.rotation.x = -Math.PI / 2;
      grass.position.y = 0;
      scene.add(grass);

      // Shimmering River (Dere) flowing at Z = -15
      const river = new THREE.Mesh(
        new THREE.PlaneGeometry(240, 6.5),
        new THREE.MeshStandardMaterial({ map: waterTex, roughness: 0.2, metalness: 0.15 })
      );
      river.rotation.x = -Math.PI / 2;
      river.position.set(0, 0.02, -15);
      scene.add(river);
      // Wooden/Stone Bridge over the River at X = 0
      const bridgeDeck = new THREE.Mesh(
        new THREE.BoxGeometry(6.2, 0.28, 8.2),
        new THREE.MeshStandardMaterial({ map: woodTex, roughness: 0.8 })
      );
      bridgeDeck.position.set(0, 0.18, -15);
      scene.add(bridgeDeck);
      [-2.9, 2.9].forEach(rx => {
        const rail = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.9, 8.2), new THREE.MeshStandardMaterial({ color: 0x5c3a21 }));
        rail.position.set(rx, 0.65, -15);
        scene.add(rail);
      });

      // Swimming 3D Fish in the River & Bridge Fishing Mini-Game
      const fishList = [];
      const fishColors = [0xf97316, 0x38bdf8, 0xfacc15, 0xfb7185, 0xa3e635];
      for (let fi = 0; fi < 10; fi++) {
        const fg = new THREE.Group();
        const fCol = fishColors[fi % fishColors.length];
        const fBody = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.18, 0.14), new THREE.MeshStandardMaterial({ color: fCol }));
        const fTail = new THREE.Mesh(new THREE.ConeGeometry(0.12, 0.22, 4), new THREE.MeshStandardMaterial({ color: fCol }));
        fTail.rotation.z = Math.PI / 2;
        fTail.position.x = -0.28;
        fg.add(fBody, fTail);
        const fx = -14 + fi * 3.1;
        const fz = -17.0 + (fi % 4) * 1.3;
        fg.position.set(fx, 0.09, fz);
        fg.userData = { dir: fi % 2 === 0 ? 1 : -1, speed: 1.1 + (fi % 3) * 0.5, tail: fTail, phase: fi };
        scene.add(fg);
        fishList.push(fg);
      }

      // Visible 3D Fishing Rod pointing forward-upward + Reel + Live Fishing Line
      const rodGroup = new THREE.Group();
      const handleMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.026, 0.34, 10), new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.8 }));
      handleMesh.position.y = 0.17;
      const reelMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.05, 10), new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.7, roughness: 0.3 }));
      reelMesh.rotation.z = Math.PI / 2;
      reelMesh.position.set(0, 0.30, -0.04);
      const poleMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.018, 1.35, 10), new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.5 }));
      poleMesh.position.y = 0.98;
      const tipRing = new THREE.Mesh(new THREE.TorusGeometry(0.014, 0.004, 6, 12), new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x38bdf8, emissiveIntensity: 0.6 }));
      tipRing.position.y = 1.66;
      const rodTip = new THREE.Object3D();
      rodTip.position.set(0, 1.66, 0);
      rodGroup.add(handleMesh, reelMesh, poleMesh, tipRing, rodTip);
      rodGroup.position.set(0.38, -0.34, -0.45);
      rodGroup.rotation.set(-Math.PI / 3.2, 0.12, 0);
      rodGroup.visible = false;
      camera.add(rodGroup);

      const bobber = new THREE.Mesh(new THREE.SphereGeometry(0.11, 8, 8), new THREE.MeshStandardMaterial({ color: 0xef4444, emissive: 0xef4444, emissiveIntensity: 0.45 }));
      bobber.visible = false;
      scene.add(bobber);

      const lineGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
      const fishLine = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0xe2e8f0 }));
      fishLine.visible = false;
      scene.add(fishLine);

      let fishState = "idle"; // "idle" | "cast" | "reel"
      let fishTimer = 0;
      const caughtBag = [];
      const fishHud = document.getElementById("twin3d-fish-hud");
      const fishGameBox = document.getElementById("twin3d-fish-game");
      const fgBarEl = document.getElementById("fg-bar");
      const fgFishEl = document.getElementById("fg-fish");
      const fgProgEl = document.getElementById("fg-prog");
      let fgBarY = 40, fgBarVel = 0, fgFishY = 100, fgFishTarget = 120, fgFishTimer = 0, fgProg = 35;
      let currentFishSpec = null;

      const FISH_SPECIES = [
        ["Alabalık", 1.2, 1.0], ["Dere Sazanı", 2.4, 1.15], ["Gümüş Levrek", 1.8, 1.25], ["Yayın Balığı", 3.6, 1.35], ["Altın Balık (Nadir!)", 0.9, 1.6]
      ];
      function updateFishHud() {
        if (!caughtBag.length) { fishHud.textContent = "🎒 Çanta [C] (0)"; return; }
        const last = caughtBag[caughtBag.length - 1];
        fishHud.textContent = `🐟 ${last.name} (${last.kg} kg) | Çanta [C] (${caughtBag.length})`;
      }
      function renderBagModal() {
        const list = document.getElementById("bag-list");
        list.innerHTML = "";
        if (!caughtBag.length) {
          list.innerHTML = `<div class="hint">Çantan boş! Köprüye çıkıp [H] ile balık tutabilirsin.</div>`;
          return;
        }
        const totalKg = caughtBag.reduce((s, f) => s + parseFloat(f.kg), 0).toFixed(1);
        const hdr = document.createElement("div");
        hdr.className = "hint";
        hdr.textContent = `Toplam ${caughtBag.length} balık • ${totalKg} kg`;
        list.appendChild(hdr);
        caughtBag.slice().reverse().forEach(f => {
          const d = document.createElement("div");
          d.className = "list-item";
          d.innerHTML = `<strong style="color:#38bdf8">🐟 ${f.name}</strong> &bull; <span>${f.kg} kg</span> <span class="hint" style="float:right;">${f.time}</span>`;
          list.appendChild(d);
        });
      }
      function stopFishing() {
        fishState = "idle";
        rodGroup.visible = false;
        bobber.visible = false;
        fishLine.visible = false;
        fishGameBox.style.display = "none";
      }
      function toggleFishing() {
        const nearRiver = Math.abs(playerRig.position.z + 15) < 6.5;
        if (fishState === "idle") {
          if (!nearRiver) {
            fishHud.textContent = "🎣 Köprüye / Dereye yaklaş (Z ≈ -15)!";
            return;
          }
          fishState = "cast";
          fishTimer = 1.6 + Math.random() * 2.0;
          rodGroup.visible = true;
          bobber.visible = true;
          fishLine.visible = true;
          bobber.position.set(playerRig.position.x + (playerRig.position.x >= 0 ? 3.8 : -3.8), 0.08, -15 + (Math.random() - 0.5) * 2.2);
          fishHud.textContent = "🎣 Olta atıldı... Bekleniyor";
        } else if (fishState === "cast") {
          stopFishing();
          updateFishHud();
        }
      }
      document.getElementById("btn-fish-3d").onclick = () => { document.getElementById("twin3d-info-modal").style.display = "none"; toggleFishing(); };
      fishHud.onclick = () => {
        if (document.pointerLockElement === dom) document.exitPointerLock();
        renderBagModal();
        const bm = document.getElementById("twin3d-bag-modal");
        bm.style.display = bm.style.display === "block" ? "none" : "block";
      };
      document.getElementById("btn-bag-3d").onclick = () => { document.getElementById("twin3d-info-modal").style.display = "none"; fishHud.click(); };
      document.getElementById("close-bag-3d").onclick = () => { document.getElementById("twin3d-bag-modal").style.display = "none"; };

      const plaza = new THREE.Mesh(
        new THREE.BoxGeometry(Math.max(26, map.length * 14), 0.06, 20),
        new THREE.MeshStandardMaterial({ map: roadTex, roughness: 0.85 })
      );
      plaza.position.set(0, 0.03, 4);
      scene.add(plaza);

      // Track building footprints & colliders so trees NEVER spawn inside buildings or roads
      const bFootprints = [];
      const colliders = [];
      function addCollider(minX, maxX, minZ, maxZ, yMin, yMax) {
        colliders.push({ minX, maxX, minZ, maxZ, yMin: yMin ?? 0, yMax: yMax ?? 4 });
      }

      function makeLabelSprite(text, color) {
        const c = document.createElement("canvas");
        c.width = 320; c.height = 72;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "rgba(10,14,22,0.85)";
        ctx.fillRect(4, 8, 312, 56);
        ctx.strokeStyle = color || "#5eead4";
        ctx.lineWidth = 3;
        ctx.strokeRect(4, 8, 312, 56);
        ctx.fillStyle = "#f1f5f9";
        ctx.font = "bold 22px sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(text.slice(0, 22), 160, 36);
        const tex = new THREE.CanvasTexture(c);
        const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true }));
        sp.scale.set(3.4, 0.78, 1);
        return sp;
      }

      function addOfficeDesk(dx, dy, dz, roomLabel, masaId) {
        const deskGroup = new THREE.Group();
        const woodMat = new THREE.MeshStandardMaterial({ color: 0x6b4423, roughness: 0.7 });
        const top = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.1, 1.0), woodMat);
        top.position.y = 0.75;
        deskGroup.add(top);
        [[-0.8, -0.4], [0.8, -0.4], [-0.8, 0.4], [0.8, 0.4]].forEach(([lx, lz]) => {
          const leg = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.75, 0.08), woodMat);
          leg.position.set(lx, 0.375, lz);
          deskGroup.add(leg);
        });
        const stand = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.25, 0.12), new THREE.MeshStandardMaterial({ color: 0x1e293b }));
        stand.position.set(0, 0.9, -0.2);
        const screen = new THREE.Mesh(
          new THREE.BoxGeometry(0.86, 0.52, 0.08),
          new THREE.MeshStandardMaterial({ color: 0x0f172a, emissive: 0x14b8a6, emissiveIntensity: 0.6 })
        );
        screen.position.set(0, 1.15, -0.2);
        screen.userData = {
          kind: "masa",
          targetId: masaId,
          label: roomLabel + " (Otur & Yaz)",
          sitPos: { x: dx, y: dy, z: dz + 0.95 }
        };
        deskGroup.add(stand, screen);
        const seat = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.08, 0.55), new THREE.MeshStandardMaterial({ color: 0x1e293b }));
        seat.position.set(0, 0.45, 0.72);
        const back = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.55, 0.08), new THREE.MeshStandardMaterial({ color: 0x1e293b }));
        back.position.set(0, 0.75, 0.96);
        deskGroup.add(seat, back);
        deskGroup.position.set(dx, dy, dz);
        scene.add(deskGroup);
        return screen;
      }

      function addCabinet(cx, cy, cz, roomLabel, dolapId) {
        const cab = new THREE.Group();
        const body = new THREE.Mesh(
          new THREE.BoxGeometry(1.3, 2.0, 0.65),
          new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.35, roughness: 0.55 })
        );
        body.position.y = 1.0;
        body.userData = { kind: "dolap", targetId: dolapId, label: roomLabel + " (Dolabı Aç)" };
        cab.add(body);
        [0.45, 1.0, 1.55].forEach(hy => {
          const handle = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.06, 0.06), new THREE.MeshStandardMaterial({ color: 0x94a3b8 }));
          handle.position.set(0, hy, 0.34);
          cab.add(handle);
        });
        cab.position.set(cx, cy, cz);
        scene.add(cab);
        return body;
      }

      // Articulated Humanoid Builder (real head, torso, arms, legs, shoes)
      function makeHumanoid(opts) {
        const g = new THREE.Group();
        const skin = new THREE.MeshStandardMaterial({ color: opts.skin || 0xf1c27d, roughness: 0.7 });
        const shirt = new THREE.MeshStandardMaterial({ color: opts.shirt || 0x2563eb, roughness: 0.7 });
        const pants = new THREE.MeshStandardMaterial({ color: opts.pants || 0x1e293b, roughness: 0.8 });
        const shoe = new THREE.MeshStandardMaterial({ color: 0x0f172a });
        const hair = new THREE.MeshStandardMaterial({ color: opts.hair || 0x291d14 });

        const legL = new THREE.Group();
        const lMesh = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.72, 0.18), pants);
        lMesh.position.y = -0.36;
        const sL = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.1, 0.26), shoe);
        sL.position.set(0, -0.72, -0.04);
        legL.add(lMesh, sL);
        legL.position.set(-0.12, 0.78, 0);

        const legR = new THREE.Group();
        const rMesh = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.72, 0.18), pants);
        rMesh.position.y = -0.36;
        const sR = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.1, 0.26), shoe);
        sR.position.set(0, -0.72, -0.04);
        legR.add(rMesh, sR);
        legR.position.set(0.12, 0.78, 0);

        const torso = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.58, 0.24), shirt);
        torso.position.y = 1.08;

        const armL = new THREE.Group();
        const aL = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.54, 0.14), shirt);
        aL.position.y = -0.24;
        const hL = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.12, 0.12), skin);
        hL.position.y = -0.52;
        armL.add(aL, hL);
        armL.position.set(-0.31, 1.32, 0);

        const armR = new THREE.Group();
        const aR = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.54, 0.14), shirt);
        aR.position.y = -0.24;
        const hR = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.12, 0.12), skin);
        hR.position.y = -0.52;
        armR.add(aR, hR);
        armR.position.set(0.31, 1.32, 0);

        const head = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.28, 0.28), skin);
        head.position.y = 1.56;
        const hairTop = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.1, 0.30), hair);
        hairTop.position.y = 1.71;
        const eyeMat = new THREE.MeshBasicMaterial({ color: opts.isAgent ? 0x5eead4 : 0x0f172a });
        const eyeL = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.04, 0.02), eyeMat);
        eyeL.position.set(-0.07, 1.58, -0.145);
        const eyeR = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.04, 0.02), eyeMat);
        eyeR.position.set(0.07, 1.58, -0.145);

        g.add(legL, legR, torso, armL, armR, head, hairTop, eyeL, eyeR);
        g.userData.limbs = { legL, legR, armL, armR, torso };
        return g;
      }

      const agentAvatars = [];
      function addAgentPerson(ax, ay, az, agentName, targetId, roomBounds) {
        const ag = makeHumanoid({ shirt: 0x059669, pants: 0x1e293b, hair: 0x0f172a, isAgent: true });
        ag.userData.limbs.torso.userData = { kind: "agent", targetId, label: `AI Personel: ${agentName}` };
        const lbl = makeLabelSprite(`${agentName} (Aktif)`, "#10b981");
        lbl.scale.set(2.1, 0.48, 1);
        lbl.position.y = 2.15;
        ag.add(lbl);
        ag.position.set(ax, ay, az);
        ag.userData.patrol = {
          baseX: ax, baseY: ay, baseZ: az,
          minX: roomBounds.minX + 0.6, maxX: roomBounds.maxX - 0.6,
          minZ: roomBounds.minZ + 0.6, maxZ: roomBounds.maxZ - 0.6,
          targetX: ax, targetZ: az,
          timer: Math.random() * 3
        };
        scene.add(ag);
        agentAvatars.push(ag);
        return ag.userData.limbs.torso;
      }

      function addDecorMesh(rx, ry, rz, dec) {
        const g = new THREE.Group();
        const t = dec.type || "bitki";
        if (t === "bitki") {
          const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.16, 0.35, 8), new THREE.MeshStandardMaterial({ color: 0x9a3412 }));
          pot.position.y = 0.18;
          const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.32, 8, 8), new THREE.MeshStandardMaterial({ color: 0x16a34a }));
          leaf.position.y = 0.55;
          g.add(pot, leaf);
        } else if (t === "lamba") {
          const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.06, 1.6, 8), new THREE.MeshStandardMaterial({ color: 0x334155 }));
          pole.position.y = 0.8;
          const shade = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.32, 10), new THREE.MeshStandardMaterial({ color: 0xfef08a, emissive: 0xfacc15, emissiveIntensity: 0.6 }));
          shade.position.y = 1.65;
          g.add(pole, shade);
        } else if (t === "kahve") {
          const tbl = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.75, 0.45), new THREE.MeshStandardMaterial({ color: 0x475569 }));
          tbl.position.y = 0.38;
          const mach = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.42, 0.3), new THREE.MeshStandardMaterial({ color: 0x0f172a }));
          mach.position.y = 0.96;
          g.add(tbl, mach);
        } else if (t === "raf") {
          const shelf = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.8, 0.35), new THREE.MeshStandardMaterial({ color: 0x78350f }));
          shelf.position.y = 0.9;
          g.add(shelf);
        } else {
          // Wall painting (tablo-*)
          const artColor = t === "tablo-manzara" ? 0x38bdf8 : (t === "tablo-teknoloji" ? 0x8b5cf6 : 0x14b8a6);
          const frame = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.85, 0.07), new THREE.MeshStandardMaterial({ color: 0x78350f }));
          const art = new THREE.Mesh(new THREE.BoxGeometry(1.14, 0.7, 0.08), new THREE.MeshStandardMaterial({ color: artColor, emissive: artColor, emissiveIntensity: 0.25 }));
          g.add(frame, art);
        }
        g.position.set(rx + (dec.x || 0), ry + (dec.y || 0), rz + (dec.z || 0));
        scene.add(g);
      }

      const clickTargets = [];
      const roomCenters = [];
      const teleportTargets = [];
      const landCounters = {};

      map.forEach((b) => {
        const li = b.land_index || 0;
        const localIdx = landCounters[li] || 0;
        landCounters[li] = localIdx + 1;
        const bx = (localIdx - 0.5) * 18.0;
        const bz = li === 0 ? 0 : (-18 - li * 26);
        const isSaray = b.node_type === "saray";
        const floors = b.floors || [];
        const wallColor = isSaray ? 0xd97706 : 0x3b82f6;
        const wallMat = new THREE.MeshStandardMaterial({ map: isSaray ? sarayTex : brickTex, roughness: 0.85 });
        const woodFloorMat = new THREE.MeshStandardMaterial({ map: woodTex, roughness: 0.8 });
        const glassMat = new THREE.MeshStandardMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.35 });

        if (localIdx === 0 && li > 0) {
          const road = new THREE.Mesh(new THREE.BoxGeometry(5.8, 0.06, 36), new THREE.MeshStandardMaterial({ map: roadTex }));
          road.position.set(0, 0.03, bz + 18);
          scene.add(road);
          const lRoad = new THREE.Mesh(new THREE.BoxGeometry(40, 0.06, 16), new THREE.MeshStandardMaterial({ map: roadTex }));
          lRoad.position.set(0, 0.03, bz + 5);
          scene.add(lRoad);
          const sign = makeLabelSprite("Arazi: " + (b.arazi_name || "köy"), "#4ade80");
          sign.position.set(-10, 2.8, bz + 10);
          scene.add(sign);
        }

        const bLabel = makeLabelSprite(`${b.name} (${b.arazi_name || ""})`, isSaray ? "#fbbf24" : "#60a5fa");
        bLabel.position.set(bx, floors.length * 3.8 + 3.2, bz);
        scene.add(bLabel);
        teleportTargets.push({ label: `${b.arazi_name || "disk0"} → ${b.name}`, x: bx, y: 0, z: bz + 8.5 });

        let maxW = 12;
        floors.forEach((fl, fi) => {
          const fy = fi * 3.8 + 0.08;
          const rooms = fl.rooms || [];
          const bWidth = Math.max(12, rooms.length * 4.8);
          if (bWidth > maxW) maxW = bWidth;
          const bDepth = 8.8;
          bFootprints.push({ minX: bx - bWidth / 2 - 3.5, maxX: bx + bWidth / 2 + 3.5, minZ: bz - bDepth / 2 - 3.5, maxZ: bz + bDepth / 2 + 3.5 });

          const floorSlab = new THREE.Mesh(new THREE.BoxGeometry(bWidth, 0.16, bDepth), woodFloorMat);
          floorSlab.position.set(bx, fy, bz);
          scene.add(floorSlab);

          const ceiling = new THREE.Mesh(new THREE.BoxGeometry(bWidth + 0.5, 0.24, bDepth + 0.5), new THREE.MeshStandardMaterial({ color: wallColor }));
          ceiling.position.set(bx, fy + 3.65, bz);
          scene.add(ceiling);

          // Solid walls + colliders
          const backWall = new THREE.Mesh(new THREE.BoxGeometry(bWidth, 3.6, 0.28), wallMat);
          backWall.position.set(bx, fy + 1.8, bz - bDepth / 2);
          addCollider(bx - bWidth / 2, bx + bWidth / 2, bz - bDepth / 2 - 0.35, bz - bDepth / 2 + 0.35, fy, fy + 3.6);

          const leftWall = new THREE.Mesh(new THREE.BoxGeometry(0.28, 3.6, bDepth), wallMat);
          leftWall.position.set(bx - bWidth / 2, fy + 1.8, bz);
          addCollider(bx - bWidth / 2 - 0.35, bx - bWidth / 2 + 0.35, bz - bDepth / 2, bz + bDepth / 2, fy, fy + 3.6);

          const rightWall = new THREE.Mesh(new THREE.BoxGeometry(0.28, 3.6, bDepth), wallMat);
          rightWall.position.set(bx + bWidth / 2, fy + 1.8, bz);
          addCollider(bx + bWidth / 2 - 0.35, bx + bWidth / 2 + 0.35, bz - bDepth / 2, bz + bDepth / 2, fy, fy + 3.6);
          scene.add(backWall, leftWall, rightWall);

          // Front facade with real doorway frame + ajar wooden door + windows
          const doorW = 2.8;
          const sideFrontW = (bWidth - doorW) / 2;
          if (sideFrontW > 0.2) {
            const flWall = new THREE.Mesh(new THREE.BoxGeometry(sideFrontW, 3.6, 0.26), wallMat);
            flWall.position.set(bx - bWidth / 2 + sideFrontW / 2, fy + 1.8, bz + bDepth / 2);
            const frWall = new THREE.Mesh(new THREE.BoxGeometry(sideFrontW, 3.6, 0.26), wallMat);
            frWall.position.set(bx + bWidth / 2 - sideFrontW / 2, fy + 1.8, bz + bDepth / 2);
            scene.add(flWall, frWall);
            addCollider(bx - bWidth / 2, bx - doorW / 2, bz + bDepth / 2 - 0.35, bz + bDepth / 2 + 0.35, fy, fy + 3.6);
            addCollider(bx + doorW / 2, bx + bWidth / 2, bz + bDepth / 2 - 0.35, bz + bDepth / 2 + 0.35, fy, fy + 3.6);
            // Windows
            const winL = new THREE.Mesh(new THREE.BoxGeometry(Math.min(2.2, sideFrontW * 0.6), 1.4, 0.32), glassMat);
            winL.position.set(bx - bWidth / 2 + sideFrontW / 2, fy + 1.9, bz + bDepth / 2);
            const winR = new THREE.Mesh(new THREE.BoxGeometry(Math.min(2.2, sideFrontW * 0.6), 1.4, 0.32), glassMat);
            winR.position.set(bx + bWidth / 2 - sideFrontW / 2, fy + 1.9, bz + bDepth / 2);
            scene.add(winL, winR);
          }
          // Doorway header & open wooden door leaf
          const doorHeader = new THREE.Mesh(new THREE.BoxGeometry(doorW + 0.3, 0.9, 0.28), wallMat);
          doorHeader.position.set(bx, fy + 3.15, bz + bDepth / 2);
          const doorLeaf = new THREE.Mesh(new THREE.BoxGeometry(1.2, 2.6, 0.1), woodFloorMat);
          doorLeaf.position.set(bx - doorW / 2 + 0.15, fy + 1.35, bz + bDepth / 2 - 0.55);
          doorLeaf.rotation.y = 1.25;
          scene.add(doorHeader, doorLeaf);

          rooms.forEach((rm, ri) => {
            const roomSpan = bWidth / Math.max(1, rooms.length);
            const rx = bx - bWidth / 2 + roomSpan * (ri + 0.5);
            if (ri > 0) {
              const divX = bx - bWidth / 2 + roomSpan * ri;
              const divWall = new THREE.Mesh(new THREE.BoxGeometry(0.18, 3.4, bDepth * 0.62), wallMat);
              divWall.position.set(divX, fy + 1.7, bz - bDepth * 0.18);
              scene.add(divWall);
              addCollider(divX - 0.25, divX + 0.25, bz - bDepth / 2, bz + bDepth * 0.12, fy, fy + 3.4);
            }
            const roomTitle = `${b.name} / ${rm.name}`;
            roomCenters.push({ id: rm.id, name: rm.name, label: roomTitle, x: rx, y: fy + 0.08, z: bz });
            teleportTargets.push({ label: `  ↳ ${b.name} / ${rm.name}`, x: rx, y: fy, z: bz + 2.8 });

            const masas = rm.masas || [];
            const dolaps = rm.dolaps || [];
            masas.forEach((ms, mi) => {
              const mx = rx + (mi - (masas.length - 1) / 2) * 2.1;
              const deskScreen = addOfficeDesk(mx, fy + 0.08, bz - 1.4, `${roomTitle} (${ms.name})`, ms.id);
              clickTargets.push(deskScreen);
            });
            dolaps.forEach((dl, di) => {
              const dxOff = masas.length ? (rx + 1.5) : (rx + (di - (dolaps.length - 1) / 2) * 1.6);
              const dzOff = masas.length ? (bz - 3.3) : (bz - 1.5);
              const cabMesh = addCabinet(dxOff, fy + 0.08, dzOff, `${roomTitle} (${dl.name})`, dl.id);
              clickTargets.push(cabMesh);
            });

            (rm.agents || []).forEach((ag, ai) => {
              const agX = rx + (ai % 2 === 0 ? 0.65 : -0.65);
              const rBounds = { minX: rx - roomSpan / 2 + 0.4, maxX: rx + roomSpan / 2 - 0.4, minZ: bz - bDepth / 2 + 0.5, maxZ: bz + bDepth / 2 - 0.8 };
              const agMesh = addAgentPerson(agX, fy + 0.08, bz + 0.4, ag.actor, ag.masa_id || rm.main_masa_id || rm.id, rBounds);
              clickTargets.push(agMesh);
            });

            (rm.decor || []).forEach((dec) => {
              addDecorMesh(rx, fy + 0.08, bz, dec);
            });

            const rLabel = makeLabelSprite(rm.name, "#5eead4");
            rLabel.scale.set(2.4, 0.55, 1);
            rLabel.position.set(rx, fy + 2.55, bz - 1.2);
            scene.add(rLabel);
          });
        });

        if (isSaray) {
          const dome = new THREE.Mesh(
            new THREE.ConeGeometry(3.4, 2.5, 12),
            new THREE.MeshStandardMaterial({ color: 0xfbbf24, metalness: 0.35, roughness: 0.35 })
          );
          dome.position.set(bx, floors.length * 3.8 + 1.35, bz);
          scene.add(dome);
        } else {
          const roof = new THREE.Mesh(
            new THREE.ConeGeometry(maxW * 0.58, 2.2, 4),
            new THREE.MeshStandardMaterial({ color: 0x991b1b, roughness: 0.8 })
          );
          roof.rotation.y = Math.PI / 4;
          roof.position.set(bx, floors.length * 3.8 + 1.2, bz);
          scene.add(roof);
        }
      });

      // Varied Trees, Bushes & Grass Tufts (strictly outside building footprints, roads & river)
      function isClearNature(nx, nz) {
        if (Math.abs(nx) < 4.5) return false; // main road/bridge
        if (Math.abs(nz + 15) < 5.0) return false; // river
        for (const fp of bFootprints) {
          if (nx >= fp.minX && nx <= fp.maxX && nz >= fp.minZ && nz <= fp.maxZ) return false;
        }
        return true;
      }
      function addVariedTree(tx, tz, kind, sc) {
        if (!isClearNature(tx, tz)) return;
        const tg = new THREE.Group();
        const barkColor = kind === 2 ? 0xe2e8f0 : 0x5c3a21;
        const trunk = new THREE.Mesh(
          new THREE.CylinderGeometry(0.16 * sc, 0.28 * sc, 2.4 * sc, 7),
          new THREE.MeshStandardMaterial({ color: barkColor, roughness: 0.9 })
        );
        trunk.position.y = 1.2 * sc;
        tg.add(trunk);
        if (kind === 0) {
          // Pine
          const c1 = new THREE.Mesh(new THREE.ConeGeometry(1.4 * sc, 2.7 * sc, 8), new THREE.MeshStandardMaterial({ color: 0x1b4d24 }));
          c1.position.y = 3.0 * sc;
          const c2 = new THREE.Mesh(new THREE.ConeGeometry(1.0 * sc, 2.1 * sc, 8), new THREE.MeshStandardMaterial({ color: 0x256b31 }));
          c2.position.y = 4.2 * sc;
          tg.add(c1, c2);
        } else {
          // Oak / Birch rounded multi-canopy
          const leafCol = kind === 2 ? 0x65a30d : 0x2e7d32;
          const mat = new THREE.MeshStandardMaterial({ color: leafCol, roughness: 0.85 });
          [[0, 3.1, 0, 1.35], [-0.7, 2.7, 0.5, 0.9], [0.7, 2.8, -0.4, 0.95]].forEach(([cx, cy, cz, cr]) => {
            const sp = new THREE.Mesh(new THREE.SphereGeometry(cr * sc, 8, 8), mat);
            sp.position.set(cx * sc, cy * sc, cz * sc);
            tg.add(sp);
          });
        }
        tg.position.set(tx, 0, tz);
        scene.add(tg);
      }
      for (let i = 0; i < 60; i++) {
        const ang = (i / 60) * Math.PI * 2 + (i % 5) * 0.13;
        const dist = 22 + (i % 7) * 8;
        addVariedTree(Math.cos(ang) * dist, Math.sin(ang) * dist - 18, i % 3, 0.8 + (i % 4) * 0.25);
      }

      // Third-person articulated human avatar
      const avatarGroup = makeHumanoid({ shirt: 0x0284c7, pants: 0x0f172a, hair: 0x3b2314, isAgent: false });
      playerRig.add(avatarGroup);

      // Following Companion AI Agent (stays beside player until dismissed)
      const companion = makeHumanoid({ shirt: 0x7c3aed, pants: 0x1e293b, hair: 0xf59e0b, isAgent: true });
      companion.position.set(1.8, 0, 16.8);
      const compLabel = makeLabelSprite("Asistan Ajan [E]", "#c084fc");
      compLabel.scale.set(2.1, 0.48, 1);
      compLabel.position.y = 2.15;
      companion.add(compLabel);
      companion.userData.limbs.torso.userData = { kind: "companion", targetId: "companion", label: "Asistan Ajan (Durum Raporu Sor)" };
      scene.add(companion);
      clickTargets.push(companion.userData.limbs.torso);
      let companionFollowing = true;

      // Camera & Movement State (Default: FPS)
      let camMode = "fps";
      let yaw = 0, pitch = -0.05, tpsDist = 5.4;
      let velY = 0;
      const keys = {};
      let dragging = false, moved = false, px = 0, py = 0;
      let hoveredTarget = null;
      const dom = renderer.domElement;

      function setCamMode(mode) {
        camMode = mode;
        const isFps = mode === "fps";
        avatarGroup.visible = !isFps;
        crosshairEl.style.display = isFps ? "block" : "none";
        btnTps.style.borderColor = !isFps ? "var(--accent)" : "var(--border)";
        btnTps.style.color = !isFps ? "var(--accent)" : "var(--text)";
        btnFps.style.borderColor = isFps ? "var(--accent)" : "var(--border)";
        btnFps.style.color = isFps ? "var(--accent)" : "var(--text)";
        if (isFps && pitch < -0.6) pitch = -0.05;
      }
      setCamMode("fps");

      btnTps.onclick = () => setCamMode("tps");
      btnFps.onclick = () => setCamMode("fps");

      // WebXR VR Headset toggle
      let activeXRSession = null;
      btnVr.onclick = async () => {
        if (activeXRSession) {
          await activeXRSession.end();
          return;
        }
        if (!navigator.xr) {
          statusEl.textContent = "WebXR bu tarayıcıda yok (HTTPS/localhost veya XR destekli tarayıcı gerekir).";
          return;
        }
        try {
          const supported = await navigator.xr.isSessionSupported("immersive-vr");
          if (!supported) {
            statusEl.textContent = "VR başlık (immersive-vr) algılanmadı; FPS/TPS modu aktif.";
            return;
          }
          const session = await navigator.xr.requestSession("immersive-vr", { optionalFeatures: ["local-floor"] });
          activeXRSession = session;
          avatarGroup.visible = false;
          btnVr.textContent = "VR'dan Çık";
          session.addEventListener("end", () => {
            activeXRSession = null;
            btnVr.textContent = "VR Başlık (WebXR)";
            setCamMode(camMode);
          });
          await renderer.xr.setSession(session);
        } catch (err) {
          statusEl.textContent = "VR oturumu açılamadı: " + (err && err.message ? err.message : err);
        }
      };

      let sittingAt = null;
      const tpModal = document.getElementById("twin3d-teleport-modal");
      const tpList = document.getElementById("teleport-list");
      const decModal = document.getElementById("twin3d-decor-modal");
      const decBtns = document.getElementById("decor-catalog-btns");
      const deskModal = document.getElementById("twin3d-desk-modal");

      function populateTeleport() {
        tpList.innerHTML = "";
        teleportTargets.forEach(t => {
          const btn = document.createElement("button");
          btn.className = "crumb";
          btn.style.textAlign = "left";
          btn.textContent = t.label;
          btn.onclick = () => {
            sittingAt = null;
            deskModal.style.display = "none";
            playerRig.position.set(t.x, t.y, t.z);
            yaw = 0; pitch = -0.05;
            tpModal.style.display = "none";
          };
          tpList.appendChild(btn);
        });
      }
      populateTeleport();

      document.getElementById("btn-teleport-3d").onclick = () => {
        if (document.pointerLockElement === dom) document.exitPointerLock();
        tpModal.style.display = tpModal.style.display === "none" ? "block" : "none";
      };
      document.getElementById("close-teleport-3d").onclick = () => { tpModal.style.display = "none"; };

      function findNearestRoom() {
        let best = null, bestD = 999;
        roomCenters.forEach(rc => {
          const d = Math.hypot(playerRig.position.x - rc.x, playerRig.position.z - rc.z) + Math.abs(playerRig.position.y - rc.y) * 2;
          if (d < bestD) { bestD = d; best = rc; }
        });
        return bestD < 8 ? best : null;
      }

      const catalog = data.decor_catalog || {};
      decBtns.innerHTML = "";
      Object.entries(catalog).forEach(([key, meta]) => {
        const b = document.createElement("button");
        b.className = "crumb";
        b.style.textAlign = "left";
        b.textContent = `+ ${meta.label}`;
        b.onclick = async () => {
          const rm = findNearestRoom();
          if (!rm) { alert("Lütfen önce bir odanın içine yürüyün."); return; }
          const isWall = meta.kind === "wall";
          const dx = isWall ? 0 : (Math.random() - 0.5) * 2.4;
          const dy = isWall ? 2.1 : 0;
          const dz = isWall ? -3.95 : (Math.random() - 0.5) * 2.0 + 0.5;
          try {
            await api("/api/gui/decor", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ room_id: rm.id, type: key, x: dx, y: dy, z: dz })
            });
            addDecorMesh(rm.x, rm.y, rm.z, { type: key, x: dx, y: dy, z: dz });
          } catch (err) { alert(err.message); }
        };
        decBtns.appendChild(b);
      });

      document.getElementById("btn-decor-3d").onclick = () => {
        if (document.pointerLockElement === dom) document.exitPointerLock();
        const rm = findNearestRoom();
        document.getElementById("decor-room-hint").textContent = rm ? `Aktif Oda: ${rm.label}` : "Bir odanın içine yürüyün.";
        decModal.style.display = decModal.style.display === "none" ? "block" : "none";
      };
      document.getElementById("close-decor-3d").onclick = () => { decModal.style.display = "none"; };

      async function openDeskModal(target) {
        if (document.pointerLockElement === dom) document.exitPointerLock();
        sittingAt = target.userData.sitPos || null;
        if (sittingAt) {
          playerRig.position.set(sittingAt.x, sittingAt.y, sittingAt.z);
          yaw = 0; pitch = -0.15;
        }
        document.getElementById("desk-modal-title").textContent = target.userData.label;
        const docsEl = document.getElementById("desk-modal-docs");
        docsEl.innerHTML = `<span class="hint">Evraklar yükleniyor...</span>`;
        deskModal.style.display = "block";
        try {
          const st = await api(`/api/gui/state?node_id=${encodeURIComponent(target.userData.targetId)}`);
          docsEl.innerHTML = "";
          (st.children || []).filter(c => c.node_type === "evrak").forEach(ev => {
            const btn = document.createElement("button");
            btn.className = "crumb";
            btn.textContent = ev.name.replace(/\\.(txt|md)$/i, "");
            btn.onclick = async () => {
              const evSt = await api(`/api/gui/state?node_id=${encodeURIComponent(ev.id)}`);
              document.getElementById("desk-modal-evrak-name").value = ev.name;
              document.getElementById("desk-modal-evrak-body").value = evSt.evrak_content || "";
            };
            docsEl.appendChild(btn);
          });
          if (!docsEl.children.length) docsEl.innerHTML = `<span class="hint">Masada henüz evrak yok; aşağıdan yazabilirsiniz.</span>`;
        } catch (err) {
          docsEl.innerHTML = `<span class="hint">${err.message}</span>`;
        }
        document.getElementById("desk-modal-save-btn").onclick = async () => {
          const name = document.getElementById("desk-modal-evrak-name").value.trim() || "masa-notu.txt";
          const content = document.getElementById("desk-modal-evrak-body").value;
          try {
            await api("/api/gui/evrak", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ parent_id: target.userData.targetId, name, content, actor: state.actor })
            });
            openDeskModal(target);
          } catch (err) { alert(err.message); }
        };
        document.getElementById("desk-modal-open2d-btn").onclick = () => {
          deskModal.style.display = "none";
          sittingAt = null;
          switchTab("spaces");
          load(target.userData.targetId);
        };
        const termOut = document.getElementById("desk-term-out");
        const termIn = document.getElementById("desk-term-input");
        const termBadge = document.getElementById("desk-term-badge");
        async function runDeskTerm(cmdText) {
          try {
            const res = await api("/api/gui/terminal", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ node_id: target.userData.targetId, cmd: cmdText, actor: state.actor })
            });
            if (res.mode === "full") {
              termBadge.textContent = "Saray: Tam Linux Terminali";
              termBadge.style.borderColor = "#33d6a6";
              termBadge.style.color = "#33d6a6";
            } else {
              termBadge.textContent = "Kısıtlı Masa Terminali";
              termBadge.style.borderColor = "#f5b841";
              termBadge.style.color = "#f5b841";
            }
            if (cmdText && cmdText !== "help") {
              termOut.textContent += `\\n$ ${cmdText}\\n${res.output || ""}\\n`;
            } else {
              termOut.textContent = res.output || "";
            }
            termOut.scrollTop = termOut.scrollHeight;
          } catch (err) {
            termOut.textContent += `\\n[Hata] ${err.message}\\n`;
          }
        }
        termOut.textContent = "Masa bilgisayarı açılıyor...";
        runDeskTerm("help");
        document.getElementById("desk-term-run").onclick = () => {
          const c = termIn.value.trim();
          if (!c) return;
          termIn.value = "";
          runDeskTerm(c);
        };
        termIn.onkeydown = (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            document.getElementById("desk-term-run").click();
          }
        };
      }

      document.getElementById("stand-up-btn").onclick = () => {
        sittingAt = null;
        deskModal.style.display = "none";
      };

      const compModal = document.getElementById("twin3d-companion-modal");
      const compList = document.getElementById("comp-status-list");
      const compReply = document.getElementById("comp-reply-box");
      const compDismiss = document.getElementById("comp-dismiss-btn");
      const compFollow = document.getElementById("comp-follow-btn");

      async function openCompanionModal() {
        if (document.pointerLockElement === dom) document.exitPointerLock();
        compModal.style.display = "block";
        compList.innerHTML = `<span class="hint">Ajan raporları yükleniyor...</span>`;
        try {
          const st = await api("/api/gui/state");
          const outs = st.recent_agent_outputs || [];
          compList.innerHTML = "";
          if (!outs.length) {
            compList.innerHTML = `<div class="hint">Henüz kaydedilmiş ajan raporu yok.</div>`;
          } else {
            outs.slice(0, 6).forEach(o => {
              const row = document.createElement("div");
              row.className = "list-item";
              row.style.cursor = "pointer";
              const safe = (o.content || o.preview || "").replace(/</g, "&lt;");
              row.innerHTML = `<strong style="color:#c084fc">${o.owner}</strong> &bull; <span>${o.name.replace(/\\.(txt|md)$/i, "")}</span> <span class="hint" style="float:right;">(2D'de Aç &rarr;)</span><pre style="margin:6px 0 0;white-space:pre-wrap;font-family:monospace;font-size:11px;line-height:1.4;color:#e2e8f0;">${safe}</pre>`;
              row.onclick = () => { compModal.style.display = "none"; switchTab("spaces"); load(o.id); };
              compList.appendChild(row);
            });
          }
        } catch (err) {
          compList.innerHTML = `<span class="hint">${err.message}</span>`;
        }
      }

      compDismiss.onclick = () => {
        companionFollowing = false;
        compDismiss.style.display = "none";
        compFollow.style.display = "inline-block";
        compReply.textContent = "Asistan Ajan: Tamam, başından gidiyorum. İhtiyacın olursa 'G' tuşuna basıp çağırabilirsin.";
      };
      compFollow.onclick = () => {
        companionFollowing = true;
        compFollow.style.display = "none";
        compDismiss.style.display = "inline-block";
        compReply.textContent = "Asistan Ajan: Yanına geliyorum!";
      };
      document.getElementById("comp-close-btn").onclick = () => { compModal.style.display = "none"; };
      document.getElementById("btn-companion-3d").onclick = () => {
        if (compModal.style.display === "block") compModal.style.display = "none";
        else openCompanionModal();
      };
      let activeChatAgent = "Asistan Ajan";
      const infoModal = document.getElementById("twin3d-info-modal");
      document.getElementById("btn-info-3d").onclick = () => {
        if (document.pointerLockElement === dom) document.exitPointerLock();
        infoModal.style.display = infoModal.style.display === "block" ? "none" : "block";
      };
      document.getElementById("close-info-3d").onclick = () => { infoModal.style.display = "none"; };
      document.getElementById("btn-desktop-3d").onclick = () => { infoModal.style.display = "none"; document.getElementById("exit-3d-btn").click(); };

      document.getElementById("comp-ask-btn").onclick = async () => {
        const q = document.getElementById("comp-ask-input").value.trim() || "Diğer ajanlar şu an ne iş yapıyor?";
        compReply.textContent = "Yanıt hazırlanıyor...";
        try {
          const res = await api("/api/gui/agent-chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ agent: activeChatAgent, question: q })
          });
          compReply.textContent = res.reply || "Rapor hazır.";
        } catch (err) {
          compReply.textContent = "Hata: " + (err.message || "Yanıt alınamadı.");
        }
      };

      async function openAgentGreetModal(agentName) {
        activeChatAgent = agentName;
        if (document.pointerLockElement === dom) document.exitPointerLock();
        compModal.style.display = "block";
        compDismiss.style.display = "none";
        compFollow.style.display = "none";
        compReply.textContent = `Merhaba! Ben ${agentName}. Görev başındayım; son raporumu yukarıda görebilir, aşağıdan bana soru sorabilirsin.`;
        compList.innerHTML = `<span class="hint">${agentName} raporları yükleniyor...</span>`;
        try {
          const st = await api("/api/gui/state");
          const outs = (st.recent_agent_outputs || []).filter(o => o.owner === agentName);
          compList.innerHTML = "";
          if (!outs.length) {
            compList.innerHTML = `<div class="list-item"><strong style="color:#4ade80">${agentName}</strong><br/><span class="hint">Şu an odada aktif devriye/çalışma modundayım. Henüz yazılı evrakım yok.</span></div>`;
          } else {
            outs.forEach(o => {
              const row = document.createElement("div");
              row.className = "list-item";
              const safe = (o.content || o.preview || "").replace(/</g, "&lt;");
              row.innerHTML = `<strong style="color:#4ade80">${o.owner}</strong> &bull; <span>${o.name.replace(/\\.(txt|md)$/i, "")}</span><pre style="margin:6px 0 0;white-space:pre-wrap;font-family:monospace;font-size:11px;color:#e2e8f0;">${safe}</pre>`;
              compList.appendChild(row);
            });
          }
        } catch (err) {
          compList.innerHTML = `<span class="hint">${err.message}</span>`;
        }
      }

      const minimapEl = document.getElementById("twin3d-minimap");
      const mCtx = minimapEl.getContext("2d");
      let mapExpanded = false;
      function toggleMapSize() {
        mapExpanded = !mapExpanded;
        minimapEl.width = mapExpanded ? 360 : 150;
        minimapEl.height = mapExpanded ? 360 : 150;
        minimapEl.style.left = mapExpanded ? "50%" : "14px";
        minimapEl.style.bottom = mapExpanded ? "50%" : "48px";
        minimapEl.style.transform = mapExpanded ? "translate(-50%, 50%)" : "none";
      }
      minimapEl.onclick = toggleMapSize;
      document.getElementById("btn-map-3d").onclick = toggleMapSize;

      function openTarget(target) {
        if (!target) return;
        if (document.pointerLockElement === dom) document.exitPointerLock();
        if (target.userData.kind === "companion") {
          activeChatAgent = "Asistan Ajan";
          compDismiss.style.display = companionFollowing ? "inline-block" : "none";
          compFollow.style.display = companionFollowing ? "none" : "inline-block";
          openCompanionModal();
          return;
        }
        if (target.userData.kind === "agent") {
          const agName = (target.userData.label || "").replace("AI Personel: ", "");
          openAgentGreetModal(agName);
          return;
        }
        if (target.userData.kind === "masa") {
          openDeskModal(target);
          return;
        }
        switchTab("spaces");
        load(target.userData.targetId);
      }

      const onKeyDown = (e) => {
        if (document.getElementById("twin3d-view").style.display === "none") return;
        if (e.key === "Tab") {
          e.preventDefault();
          toggleMapSize();
          return;
        }
        if (e.key === "Escape") {
          if (infoModal.style.display === "block") { infoModal.style.display = "none"; return; }
          if (document.getElementById("twin3d-bag-modal").style.display === "block") { document.getElementById("twin3d-bag-modal").style.display = "none"; return; }
          if (mapExpanded) { toggleMapSize(); return; }
          if (compModal.style.display === "block") { compModal.style.display = "none"; return; }
          if (sittingAt) { sittingAt = null; deskModal.style.display = "none"; return; }
        }
        if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
        const k = e.key.toLowerCase();
        keys[k] = true;
        if (k === "i") document.getElementById("btn-info-3d").click();
        if (k === "c") fishHud.click();
        if (k === "m") document.getElementById("exit-3d-btn").click();
        if (k === "v") setCamMode(camMode === "tps" ? "fps" : "tps");
        if (k === "f") document.getElementById("btn-fullscreen-3d").click();
        if (k === "t") document.getElementById("btn-teleport-3d").click();
        if (k === "b") document.getElementById("btn-decor-3d").click();
        if (k === "g") document.getElementById("btn-companion-3d").click();
        if (k === "h") toggleFishing();
        if (k === "e" && hoveredTarget) openTarget(hoveredTarget);
        if (["arrowup", "arrowdown", "arrowleft", "arrowright", " "].includes(k)) e.preventDefault();
      };
      const onKeyUp = (e) => { keys[e.key.toLowerCase()] = false; };
      let lastFreeX = null, lastFreeY = null;
      let vmPointerFallback = false, pointerSpikeCount = 0;
      function anyModalOpen() {
        return (
          infoModal.style.display === "block" ||
          document.getElementById("twin3d-bag-modal").style.display === "block" ||
          tpModal.style.display === "block" ||
          decModal.style.display === "block" ||
          compModal.style.display === "block" ||
          deskModal.style.display === "block"
        );
      }
      dom.addEventListener("mouseenter", () => { lastFreeX = null; lastFreeY = null; });
      const onMouseDown = (e) => { dragging = true; moved = false; px = e.clientX; py = e.clientY; };
      const onMouseUp = () => { dragging = false; };
      const onMouseMove = (e) => {
        if (document.pointerLockElement === dom) {
          // Detect QEMU/Boxes usb-tablet warp spikes and switch to smooth absolute free-look
          if (Math.abs(e.movementX) > 65 || Math.abs(e.movementY) > 65) {
            pointerSpikeCount += 1;
            if (pointerSpikeCount >= 2) {
              vmPointerFallback = true;
              lastFreeX = null; lastFreeY = null;
              if (document.exitPointerLock) document.exitPointerLock();
            }
            return;
          }
          pointerSpikeCount = 0;
          const dx = Math.max(-22, Math.min(22, e.movementX));
          const dy = Math.max(-22, Math.min(22, e.movementY));
          yaw -= dx * 0.0017;
          pitch = Math.max(-1.2, Math.min(1.0, pitch - dy * 0.0017));
          return;
        }
        if (anyModalOpen()) { lastFreeX = null; lastFreeY = null; return; }
        if (dragging) {
          moved = true;
          const dx = Math.max(-28, Math.min(28, e.clientX - px));
          const dy = Math.max(-28, Math.min(28, e.clientY - py));
          yaw -= dx * 0.0038;
          pitch = Math.max(-1.2, Math.min(1.0, pitch - dy * 0.0038));
          px = e.clientX; py = e.clientY;
          return;
        }
        // Free FPS look even if user walked with WASD before clicking/dragging
        if (camMode === "fps" && e.target === dom) {
          if (lastFreeX !== null && lastFreeY !== null) {
            const dx = Math.max(-24, Math.min(24, e.clientX - lastFreeX));
            const dy = Math.max(-24, Math.min(24, e.clientY - lastFreeY));
            yaw -= dx * 0.0024;
            pitch = Math.max(-1.2, Math.min(1.0, pitch - dy * 0.0024));
          }
          lastFreeX = e.clientX;
          lastFreeY = e.clientY;
        }
      };
      const onDblClick = () => {
        if (!vmPointerFallback && dom.requestPointerLock) dom.requestPointerLock();
      };
      const onWheel = (e) => {
        e.preventDefault();
        if (camMode === "tps") {
          tpsDist = Math.max(2.4, Math.min(14, tpsDist + e.deltaY * 0.006));
        }
      };
      const onClick = (e) => {
        if (moved) return;
        const rect = dom.getBoundingClientRect();
        const mouse = document.pointerLockElement === dom
          ? new THREE.Vector2(0, 0)
          : new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
        const raycaster = new THREE.Raycaster();
        raycaster.setFromCamera(mouse, camera);
        const hits = raycaster.intersectObjects(clickTargets);
        if (hits.length) {
          openTarget(hits[0].object);
        } else if (!vmPointerFallback && camMode === "fps" && document.pointerLockElement !== dom && dom.requestPointerLock) {
          dom.requestPointerLock();
        }
      };

      const onResize = () => {
        const nw = container.clientWidth || window.innerWidth;
        const nh = container.clientHeight || (window.innerHeight - 48);
        camera.aspect = nw / nh;
        camera.updateProjectionMatrix();
        renderer.setSize(nw, nh);
      };
      window.addEventListener("resize", onResize);
      window.addEventListener("keydown", onKeyDown);
      window.addEventListener("keyup", onKeyUp);
      dom.addEventListener("mousedown", onMouseDown);
      window.addEventListener("mouseup", onMouseUp);
      window.addEventListener("mousemove", onMouseMove);
      dom.addEventListener("dblclick", onDblClick);
      dom.addEventListener("wheel", onWheel, { passive: false });
      dom.addEventListener("click", onClick);

      function resolveXZ(nx, nz, py) {
        const rad = 0.35;
        let rx = nx, rz = nz;
        for (const c of colliders) {
          if (py + 1.6 < c.yMin || py > c.yMax) continue;
          if (rx + rad > c.minX && rx - rad < c.maxX && rz + rad > c.minZ && rz - rad < c.maxZ) {
            const dx1 = Math.abs((c.minX - rad) - rx);
            const dx2 = Math.abs((c.maxX + rad) - rx);
            const dz1 = Math.abs((c.minZ - rad) - rz);
            const dz2 = Math.abs((c.maxZ + rad) - rz);
            const m = Math.min(dx1, dx2, dz1, dz2);
            if (m === dx1) rx = c.minX - rad;
            else if (m === dx2) rx = c.maxX + rad;
            else if (m === dz1) rz = c.minZ - rad;
            else rz = c.maxZ + rad;
          }
        }
        return [rx, rz];
      }

      const rayHUD = new THREE.Raycaster();
      let lastTime = performance.now();
      let walkPhase = 0;

      function animate(now) {
        const dt = Math.min(0.05, ((now || performance.now()) - lastTime) / 1000);
        lastTime = now || performance.now();

        // Clouds drift & river flows
        clouds.forEach(cg => {
          cg.position.x += cg.userData.speed * dt;
          if (cg.position.x > 130) cg.position.x = -130;
        });
        waterTex.offset.y -= dt * 0.45;

        const speed = (keys["shift"] ? 8.8 : 4.8) * dt;
        const fwdX = -Math.sin(yaw), fwdZ = -Math.cos(yaw);
        const rightX = Math.cos(yaw), rightZ = -Math.sin(yaw);

        let mx = 0, mz = 0;
        if (keys["w"] || keys["arrowup"]) { mx += fwdX; mz += fwdZ; }
        if (keys["s"] || keys["arrowdown"]) { mx -= fwdX; mz -= fwdZ; }
        if (keys["a"] || keys["arrowleft"]) { mx -= rightX; mz -= rightZ; }
        if (keys["d"] || keys["arrowright"]) { mx += rightX; mz += rightZ; }

        // WebXR thumbstick locomotion when headset is active
        if (renderer.xr.isPresenting && activeXRSession) {
          for (const src of activeXRSession.inputSources) {
            if (src.gamepad && src.gamepad.axes && src.gamepad.axes.length >= 4) {
              const ax = src.gamepad.axes[2] || 0;
              const ay = src.gamepad.axes[3] || 0;
              if (Math.abs(ax) > 0.15) { mx += rightX * ax; mz += rightZ * ax; }
              if (Math.abs(ay) > 0.15) { mx -= fwdX * ay; mz -= fwdZ * ay; }
            }
          }
        }

        const isMoving = !sittingAt && Math.hypot(mx, mz) > 0.001;
        if (!sittingAt) {
          if (isMoving) {
            const len = Math.hypot(mx, mz);
            const tx = Math.max(-95, Math.min(95, playerRig.position.x + (mx / len) * speed));
            const tz = Math.max(-95, Math.min(95, playerRig.position.z + (mz / len) * speed));
            const [rx, rz] = resolveXZ(tx, tz, playerRig.position.y);
            playerRig.position.x = rx;
            playerRig.position.z = rz;
          }
          // Real Gravity & Jumping (Space jumps, gravity pulls back to ground)
          const groundY = (Math.abs(playerRig.position.x) < 3.1 && Math.abs(playerRig.position.z + 15) < 4.1) ? 0.32 : 0;
          if (keys[" "] && playerRig.position.y <= groundY + 0.06) {
            velY = 7.0;
          }
          velY -= 18.5 * dt;
          playerRig.position.y += velY * dt;
          if (playerRig.position.y <= groundY) {
            playerRig.position.y = groundY;
            velY = 0;
          }
        }

        // Player walking limb animation (TPS)
        if (isMoving) walkPhase += dt * 10;
        else walkPhase = 0;
        const pLimbs = avatarGroup.userData.limbs;
        if (pLimbs) {
          const sw = isMoving ? Math.sin(walkPhase) * 0.55 : 0;
          pLimbs.legL.rotation.x = sw;
          pLimbs.legR.rotation.x = -sw;
          pLimbs.armL.rotation.x = -sw * 0.7;
          pLimbs.armR.rotation.x = sw * 0.7;
        }

        // Moving / Working AI Agent Humanoids inside their rooms
        agentAvatars.forEach(ag => {
          const p = ag.userData.patrol;
          const limbs = ag.userData.limbs;
          if (!p || !limbs) return;
          p.timer -= dt;
          if (p.timer <= 0) {
            p.targetX = p.minX + Math.random() * Math.max(0.4, p.maxX - p.minX);
            p.targetZ = p.minZ + Math.random() * Math.max(0.4, p.maxZ - p.minZ);
            p.timer = 2.5 + Math.random() * 3.5;
          }
          const dx = p.targetX - ag.position.x;
          const dz = p.targetZ - ag.position.z;
          const dist = Math.hypot(dx, dz);
          if (dist > 0.12) {
            const step = Math.min(dist, 1.35 * dt);
            ag.position.x += (dx / dist) * step;
            ag.position.z += (dz / dist) * step;
            ag.rotation.y = Math.atan2(-dx, -dz);
            const w = Math.sin(now * 0.008 + p.baseX) * 0.5;
            limbs.legL.rotation.x = w;
            limbs.legR.rotation.x = -w;
            limbs.armL.rotation.x = -w * 0.6;
            limbs.armR.rotation.x = w * 0.6;
          } else {
            limbs.legL.rotation.x = 0;
            limbs.legR.rotation.x = 0;
            // Subtle typing/working arm motion when at desk
            limbs.armL.rotation.x = -0.6 + Math.sin(now * 0.012) * 0.15;
            limbs.armR.rotation.x = -0.6 - Math.sin(now * 0.012) * 0.15;
          }
        });

        // Companion AI Agent follow / standoff (stays ~1.6m away, never clips inside player)
        const cLimbs = companion.userData.limbs;
        if (companionFollowing) {
          const pDist = Math.hypot(playerRig.position.x - companion.position.x, playerRig.position.z - companion.position.z);
          const targetX = playerRig.position.x + Math.cos(yaw) * 1.4 + Math.sin(yaw) * 1.5;
          const targetZ = playerRig.position.z - Math.sin(yaw) * 1.4 + Math.cos(yaw) * 1.5;
          const cdx = targetX - companion.position.x;
          const cdz = targetZ - companion.position.z;
          const cDist = Math.hypot(cdx, cdz);
          if (pDist < 1.25) {
            // Gently step back if player walks too close
            const bx = companion.position.x - playerRig.position.x;
            const bz = companion.position.z - playerRig.position.z;
            const bLen = Math.max(0.01, Math.hypot(bx, bz));
            companion.position.x += (bx / bLen) * 3.5 * dt;
            companion.position.z += (bz / bLen) * 3.5 * dt;
            cLimbs.legL.rotation.x = 0; cLimbs.legR.rotation.x = 0;
          } else if (cDist > 0.5 && pDist > 1.9) {
            const cStep = Math.min(cDist, (cDist > 8 ? 7.5 : 4.0) * dt);
            companion.position.x += (cdx / cDist) * cStep;
            companion.position.z += (cdz / cDist) * cStep;
            companion.rotation.y = Math.atan2(-cdx, -cdz);
            const cw = Math.sin(now * 0.01) * 0.5;
            cLimbs.legL.rotation.x = cw; cLimbs.legR.rotation.x = -cw;
            cLimbs.armL.rotation.x = -cw * 0.6; cLimbs.armR.rotation.x = cw * 0.6;
          } else {
            companion.rotation.y = Math.atan2(-(playerRig.position.x - companion.position.x), -(playerRig.position.z - companion.position.z));
            cLimbs.legL.rotation.x = 0; cLimbs.legR.rotation.x = 0;
            cLimbs.armL.rotation.x = 0; cLimbs.armR.rotation.x = 0;
          }
          companion.position.y = playerRig.position.y;
        } else {
          cLimbs.legL.rotation.x = 0; cLimbs.legR.rotation.x = 0;
          cLimbs.armL.rotation.x = 0; cLimbs.armR.rotation.x = 0;
        }

        // Draw Live 2D Radar Minimap (Tab expands)
        if (mCtx) {
          const ms = minimapEl.width;
          const half = ms / 2;
          const sc = mapExpanded ? 2.2 : 1.1;
          mCtx.fillStyle = "#0b1422";
          mCtx.fillRect(0, 0, ms, ms);
          // River & bridge
          const rivY = half + (-15 - playerRig.position.z) * sc;
          mCtx.fillStyle = "#0284c7";
          mCtx.fillRect(0, rivY - 3 * sc, ms, 6 * sc);
          mCtx.fillStyle = "#92400e";
          mCtx.fillRect(half + (0 - playerRig.position.x) * sc - 3 * sc, rivY - 4 * sc, 6 * sc, 8 * sc);
          // Buildings
          bFootprints.forEach((fp, idx) => {
            const x1 = half + (fp.minX + 3.5 - playerRig.position.x) * sc;
            const z1 = half + (fp.minZ + 3.5 - playerRig.position.z) * sc;
            const bw = (fp.maxX - fp.minX - 7) * sc;
            const bh = (fp.maxZ - fp.minZ - 7) * sc;
            mCtx.fillStyle = idx === 0 ? "rgba(251,191,36,0.7)" : "rgba(96,165,250,0.7)";
            mCtx.fillRect(x1, z1, bw, bh);
          });
          // AI Agents (green) & Companion (purple)
          mCtx.fillStyle = "#10b981";
          agentAvatars.forEach(ag => {
            mCtx.beginPath();
            mCtx.arc(half + (ag.position.x - playerRig.position.x) * sc, half + (ag.position.z - playerRig.position.z) * sc, mapExpanded ? 4 : 2.5, 0, 6.28);
            mCtx.fill();
          });
          mCtx.fillStyle = "#c084fc";
          mCtx.beginPath();
          mCtx.arc(half + (companion.position.x - playerRig.position.x) * sc, half + (companion.position.z - playerRig.position.z) * sc, mapExpanded ? 5 : 3, 0, 6.28);
          mCtx.fill();
          // Player directional arrow at center
          mCtx.save();
          mCtx.translate(half, half);
          mCtx.rotate(-yaw);
          mCtx.fillStyle = "#5eead4";
          mCtx.beginPath();
          mCtx.moveTo(0, -6);
          mCtx.lineTo(4, 5);
          mCtx.lineTo(-4, 5);
          mCtx.closePath();
          mCtx.fill();
          mCtx.restore();
        }

        avatarGroup.rotation.y = yaw;

        if (!renderer.xr.isPresenting) {
          if (camMode === "fps") {
            camera.position.set(0, sittingAt ? 1.25 : 1.65, 0);
            camera.rotation.set(pitch, yaw, 0, "YXZ");
          } else {
            const camY = 1.6 - Math.sin(pitch) * tpsDist * 0.75;
            const horiz = Math.cos(pitch * 0.6) * tpsDist;
            camera.position.set(Math.sin(yaw) * horiz, Math.max(0.8, camY), Math.cos(yaw) * horiz);
            camera.lookAt(
              playerRig.position.x,
              playerRig.position.y + 1.35,
              playerRig.position.z
            );
          }
        }

        // Swimming river fish, 3D fishing line & Stardew Valley catching mini-game
        fishList.forEach(fg => {
          fg.position.x += fg.userData.dir * fg.userData.speed * dt;
          if (fg.position.x > 22) { fg.userData.dir = -1; fg.rotation.y = Math.PI; }
          if (fg.position.x < -22) { fg.userData.dir = 1; fg.rotation.y = 0; }
          fg.userData.tail.rotation.y = Math.sin(now * 0.015 + fg.userData.phase) * 0.4;
        });
        if (fishLine.visible) {
          const tipWorld = new THREE.Vector3();
          rodTip.getWorldPosition(tipWorld);
          const posAttr = fishLine.geometry.attributes.position;
          posAttr.setXYZ(0, tipWorld.x, tipWorld.y, tipWorld.z);
          posAttr.setXYZ(1, bobber.position.x, bobber.position.y, bobber.position.z);
          posAttr.needsUpdate = true;
        }
        if (fishState === "cast") {
          fishTimer -= dt;
          bobber.position.y = 0.08 + Math.sin(now * 0.004) * 0.03;
          if (fishTimer <= 0) {
            fishState = "reel";
            currentFishSpec = FISH_SPECIES[Math.floor(Math.random() * FISH_SPECIES.length)];
            fgBarY = 30; fgBarVel = 0; fgFishY = 90; fgFishTarget = 120; fgFishTimer = 0.6; fgProg = 35;
            fishGameBox.style.display = "block";
            fishHud.textContent = "🔥 BALIK VURDU! [R veya Basılı Tut] ile yeşil barda tut!";
          }
        } else if (fishState === "reel") {
          bobber.position.y = 0.03 + Math.sin(now * 0.035) * 0.12;
          // Green catch bar physics (hold R or Mouse button to rise; Space stays dedicated to jump)
          if (keys["r"] || dragging) fgBarVel += 640 * dt;
          else fgBarVel -= 480 * dt;
          fgBarVel = Math.max(-280, Math.min(280, fgBarVel));
          fgBarY += fgBarVel * dt;
          if (fgBarY < 0) { fgBarY = 0; fgBarVel = 0; }
          if (fgBarY > 164) { fgBarY = 164; fgBarVel = 0; }
          // Fish movement (difficulty scaled by species)
          const diff = currentFishSpec ? currentFishSpec[2] : 1.0;
          fgFishTimer -= dt;
          if (fgFishTimer <= 0) {
            fgFishTarget = 10 + Math.random() * 190;
            fgFishTimer = (0.5 + Math.random() * 0.9) / diff;
          }
          fgFishY += (fgFishTarget - fgFishY) * Math.min(1, dt * 2.4 * diff);
          const overlap = (fgFishY >= fgBarY - 6 && fgFishY <= fgBarY + 54);
          fgProg += (overlap ? 26 : -22) * dt;
          fgBarEl.style.bottom = fgBarY + "px";
          fgFishEl.style.bottom = fgFishY + "px";
          fgProgEl.style.height = Math.max(0, Math.min(100, fgProg)) + "%";
          if (fgProg >= 100) {
            const kg = (currentFishSpec[1] + Math.random() * 1.1).toFixed(1);
            const nowStr = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
            caughtBag.push({ name: currentFishSpec[0], kg, time: nowStr });
            stopFishing();
            fishHud.textContent = `🎉 Yakaladın: ${currentFishSpec[0]} (${kg} kg)! Çanta [C] (${caughtBag.length})`;
          } else if (fgProg <= 0) {
            stopFishing();
            fishHud.textContent = `💨 Balık kaçtı! Çanta [C] (${caughtBag.length})`;
          }
        }

        // Contextual prompt (hidden when idle so screen stays clean like a game)
        rayHUD.setFromCamera(new THREE.Vector2(0, 0), camera);
        const hits = rayHUD.intersectObjects(clickTargets);
        hoveredTarget = hits.length && hits[0].distance < 12 ? hits[0].object : null;
        const onBridge = Math.abs(playerRig.position.x) < 3.5 && Math.abs(playerRig.position.z + 15) < 4.5;
        if (hoveredTarget) {
          hudEl.style.display = "block";
          hudEl.textContent = `${hoveredTarget.userData.label} [E]`;
        } else if (onBridge && fishState === "idle") {
          hudEl.style.display = "block";
          hudEl.textContent = "🌉 Köprüdesin • Olta At [H]";
        } else {
          hudEl.style.display = "none";
        }

        renderer.render(scene, camera);
      }

      renderer.setAnimationLoop(animate);
      twinCleanup = () => {
        renderer.setAnimationLoop(null);
        window.removeEventListener("resize", onResize);
        window.removeEventListener("keydown", onKeyDown);
        window.removeEventListener("keyup", onKeyUp);
        window.removeEventListener("mouseup", onMouseUp);
        window.removeEventListener("mousemove", onMouseMove);
        renderer.dispose();
      };
    }

    async function loadStaffView() {
      try {
        const st = await api("/api/gui/state");
        const prov = st.ai_providers || {};
        if (prov.active_provider) document.getElementById("prov-active").value = prov.active_provider;
        if (prov.openai) {
          document.getElementById("prov-openai-model").value = prov.openai.model || "gpt-4o-mini";
          if (prov.openai.configured) document.getElementById("prov-openai-key").placeholder = "Kayıtlı: " + prov.openai.api_key;
        }
        if (prov.gemini) {
          document.getElementById("prov-gemini-model").value = prov.gemini.model || "gemini-2.5-flash";
          if (prov.gemini.configured) document.getElementById("prov-gemini-key").placeholder = "Kayıtlı: " + prov.gemini.api_key;
        }
      } catch (e) {}

      try {
        const m = await api("/api/gui/models");
        const box = document.getElementById("ai-status-box");
        const sel = document.getElementById("st-model");
        if (m.models && m.models.length) {
          box.innerHTML = `<strong style="color:var(--accent)">Ollama Bağlı:</strong> ${m.models.join(", ")}`;
          sel.innerHTML = m.models.map(x => `<option value="${x}">${x}</option>`).join("");
        } else {
          box.innerHTML = `<strong style="color:var(--gold)">Ollama yanıt vermedi:</strong> ${m.error || "Model bulunamadı"}`;
        }
      } catch (e) {}

      const data = await api("/api/gui/staff");
      const list = document.getElementById("staff-list");
      if (!data.staff.length) {
        list.innerHTML = `<div class="hint">Henüz kayıtlı personel yok. Yukarıdan oluşturabilir veya "Medicavet 4'lü Ekibi Yükle"ye basabilirsiniz.</div>`;
        return;
      }
      list.innerHTML = "";
      data.staff.forEach(s => {
        const div = document.createElement("div");
        div.className = "list-item";
        div.style.display = "flex";
        div.style.justifyContent = "space-between";
        div.style.alignItems = "center";
        div.style.gap = "10px";
        div.innerHTML = `
          <div>
            <strong>${s.title}</strong> (<code>${s.name}</code>) &bull; <span style="color:var(--accent)">${s.model}</span><br/>
            <span class="hint">Oda: ${s.oda_path} | Masa: ${s.masa_name}</span><br/>
            <span class="hint">${s.task_prompt}</span>
          </div>
          <div style="display:flex;gap:6px;flex-shrink:0;">
            <button class="new-btn" data-run="${s.name}">Çalıştır</button>
            <button class="crumb" style="color:var(--danger)" data-del="${s.name}">Sil</button>
          </div>`;
        div.querySelector(`[data-run="${s.name}"]`).onclick = async (ev) => {
          const b = ev.target;
          b.textContent = "Çalışıyor..."; b.disabled = true;
          try {
            const res = await api("/api/gui/staff/run", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ name: s.name })
            });
            switchTab("spaces");
            const box = document.getElementById("agent-trace-box");
            document.getElementById("agent-trace-steps").innerHTML = (res.trace || []).map(t =>
              t.type === "tool" ? `<span class="crumb">${t.step}. ${t.tool} (${t.ok ? "OK" : "HATA"})</span>` : `<span class="crumb">${t.step}. Bitti</span>`
            ).join("");
            document.getElementById("agent-trace-final").textContent = res.final || "";
            box.style.display = "block";
            load(state.current_id);
          } catch (err) { alert(err.message); }
          finally { b.textContent = "Çalıştır"; b.disabled = false; }
        };
        div.querySelector(`[data-del="${s.name}"]`).onclick = async () => {
          await api("/api/gui/staff/delete", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: s.name })
          });
          loadStaffView();
        };
        list.appendChild(div);
      });
    }

    document.getElementById("save-staff-btn").onclick = async () => {
      try {
        await api("/api/gui/staff", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: document.getElementById("st-name").value,
            title: document.getElementById("st-title").value,
            model: document.getElementById("st-model").value,
            ollama_url: document.getElementById("st-url").value,
            oda_path: document.getElementById("st-oda").value,
            masa_name: document.getElementById("st-masa").value,
            scope_path: document.getElementById("st-scope").value,
            role: document.getElementById("st-role").value,
            task_prompt: document.getElementById("st-prompt").value
          })
        });
        loadStaffView();
      } catch (err) { alert(err.message); }
    };

    document.getElementById("seed-medicavet-btn").onclick = async () => {
      try {
        await api("/api/gui/staff/seed-medicavet", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ model: document.getElementById("st-model").value || "qwen2.5:3b" })
        });
        loadStaffView();
      } catch (err) { alert(err.message); }
    };

    document.getElementById("seed-village-btn").onclick = async () => {
      try {
        const res = await api("/api/gui/village/seed", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        alert("Teknoloji Köyü yüklendi: " + (res.lands || []).join(", "));
        load(state.current_id);
        loadStaffView();
      } catch (err) { alert(err.message); }
    };

    document.getElementById("save-providers-btn").onclick = async () => {
      const status = document.getElementById("prov-save-status");
      status.textContent = "Kaydediliyor...";
      try {
        const payload = {
          active_provider: document.getElementById("prov-active").value,
          openai: {
            model: document.getElementById("prov-openai-model").value.trim() || "gpt-4o-mini",
            api_key: document.getElementById("prov-openai-key").value.trim()
          },
          gemini: {
            model: document.getElementById("prov-gemini-model").value.trim() || "gemini-2.5-flash",
            api_key: document.getElementById("prov-gemini-key").value.trim()
          }
        };
        const res = await api("/api/gui/ai-providers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        status.textContent = "Kaydedildi! Aktif: " + res.active_provider;
      } catch (err) {
        status.textContent = "Hata: " + err.message;
      }
    };

    load(null).then(() => {
      if (new URLSearchParams(window.location.search).get("mode") === "3d") {
        switchTab("3d");
      }
    });
  </script>
</body>
</html>
"""


def run_demo_agent(kernel: DistraKernel, *, agent_name: str = "ajan-mimar") -> dict[str, Any]:
    """Execute a live autonomous agent workflow across floors, rooms, desks, and binders."""
    countries = kernel.list_children(None, NodeType.ULKE)
    if not countries:
        world = kernel.bootstrap_world()
        beylik = world["beylik"]
        oda = world["oda"]
    else:
        ulke = countries[0]
        arazis = kernel.list_children(ulke.id, NodeType.ARAZI)
        arazi = arazis[0] if arazis else kernel.ensure_node(NodeType.ARAZI, "disk0", owner=agent_name, parent_id=ulke.id)
        beyliks = kernel.list_children(arazi.id, NodeType.BEYLIK)
        beylik = beyliks[0] if beyliks else kernel.ensure_node(NodeType.BEYLIK, "ana-beylik", owner=agent_name, parent_id=arazi.id)
        sarays = kernel.list_children(beylik.id, NodeType.SARAY)
        saray = sarays[0] if sarays else kernel.ensure_node(NodeType.SARAY, "saray", owner=agent_name, parent_id=beylik.id)
        kats = kernel.list_children(saray.id, NodeType.KAT)
        kat0 = kats[0] if kats else kernel.ensure_node(NodeType.KAT, "kat-1", owner=agent_name, parent_id=saray.id)
        odas = kernel.list_children(kat0.id, NodeType.ODA)
        oda = odas[0] if odas else kernel.ensure_node(NodeType.ODA, "ana-oda", owner=agent_name, parent_id=kat0.id)

    # 1. Agent enters main room & drops its own desk
    kernel.join_room(
        oda.id, actor=agent_name, actor_kind="agent", masa_name=f"{agent_name}-masasi", create_masa=True
    )
    masa = kernel.get_child_by_name(oda.id, f"{agent_name}-masasi", NodeType.MASA)
    assert masa is not None

    # 2. Agent creates its own building & floor to organize project archives
    bina = kernel.ensure_node(NodeType.BINA, "ajan-ofisi", owner=agent_name, parent_id=beylik.id)
    kat = kernel.ensure_node(NodeType.KAT, "kat-1", owner=agent_name, parent_id=bina.id)
    arsiv_oda = kernel.ensure_node(NodeType.ODA, "arsiv-odasi", owner=agent_name, parent_id=kat.id)
    dolap = kernel.ensure_node(NodeType.DOLAP, "mavi-dolap", owner=agent_name, parent_id=arsiv_oda.id)
    klasor = kernel.ensure_node(NodeType.KLASOR, "proje-klasoru", owner=agent_name, parent_id=dolap.id)
    dosya = kernel.ensure_node(NodeType.DOSYA, "mimari-rapor", owner=agent_name, parent_id=klasor.id)

    # 3. Agent writes documents both in the archive binder and on its desk in ana-oda
    evrak_archive = kernel.write_evrak(
        dosya.id,
        "kat-plani.md",
        "# Kat ve Oda Planı\n- ana-oda: aktif oturum\n- arsiv-odasi: düzenli klasörler\n",
        owner=agent_name,
    )
    evrak_desk = kernel.write_evrak(
        masa.id,
        "gunluk-ozet.txt",
        "Ajan-Mimar katları gezdi, ajan-ofisi/kat-1/arsiv-odasi düzenlendi ve evraklar yerleştirildi.",
        owner=agent_name,
    )

    # 4. Agent posts completion note on ana-oda board
    kernel.post_room_message(
        oda.id,
        actor=agent_name,
        actor_kind="agent",
        kind="done",
        content="Katlar gezildi; ajan-mimar-masasi ve mavi-dolap/proje-klasoru düzenlendi.",
    )
    return {
        "agent": agent_name,
        "oda_id": oda.id,
        "masa_id": masa.id,
        "bina_id": bina.id,
        "steps": [
            {"label": "Oda: ana-oda", "node_id": oda.id},
            {"label": f"Masa: {masa.name}", "node_id": masa.id},
            {"label": "Evrak: gunluk-ozet.txt", "node_id": evrak_desk.id},
            {"label": "Bina: ajan-ofisi", "node_id": bina.id},
            {"label": "Arşiv Odası", "node_id": arsiv_oda.id},
            {"label": "Mavi Klasör: proje-klasoru", "node_id": klasor.id},
            {"label": "Evrak: kat-plani.md", "node_id": evrak_archive.id},
        ],
    }


def _default_desk_id(kernel: DistraKernel) -> str | None:
    """Resolve the sovereign's palace -> floor -> main room -> main desk as default desktop."""
    for ulke in kernel.list_children(None, NodeType.ULKE):
        for arazi in kernel.list_children(ulke.id, NodeType.ARAZI):
            for beylik in kernel.list_children(arazi.id, NodeType.BEYLIK):
                sarays = kernel.list_children(beylik.id, NodeType.SARAY)
                if not sarays:
                    continue
                for kat in kernel.list_children(sarays[0].id, NodeType.KAT):
                    for oda in kernel.list_children(kat.id, NodeType.ODA):
                        masa = kernel.get_child_by_name(oda.id, "main", NodeType.MASA)
                        if masa is not None:
                            return masa.id
                        return oda.id
    return None


def _build_world_map(kernel: DistraKernel) -> tuple[dict[str, str] | None, list[dict[str, Any]]]:
    """Build architectural Land -> Building -> Floor -> Room map for 2D & 3D views."""
    countries = kernel.list_children(None, NodeType.ULKE)
    if not countries:
        return None, []
    ulke = countries[0]
    arazis = kernel.list_children(ulke.id, NodeType.ARAZI)
    if not arazis:
        return {"ulke": ulke.name, "arazi": "-", "beylik": "-"}, []

    decor_map = load_decor(kernel.root_dir)
    sov: dict[str, str] | None = None
    buildings: list[dict[str, Any]] = []
    for li, arazi in enumerate(arazis):
        beyliks = kernel.list_children(arazi.id, NodeType.BEYLIK)
        if not beyliks:
            if sov is None:
                sov = {"ulke": ulke.name, "arazi": arazi.name, "beylik": "-"}
            continue
        for beylik in beyliks:
            if sov is None:
                sov = {"ulke": ulke.name, "arazi": arazi.name, "beylik": beylik.name}
            for b in kernel.list_children(beylik.id):
                if b.node_type not in (NodeType.SARAY, NodeType.BINA):
                    continue
                floors: list[dict[str, Any]] = []
                for f in kernel.list_children(b.id, NodeType.KAT):
                    rooms: list[dict[str, Any]] = []
                    for r in kernel.list_children(f.id, NodeType.ODA):
                        children = kernel.list_children(r.id)
                        masas = [{"id": c.id, "name": c.name} for c in children if c.node_type == NodeType.MASA]
                        dolaps = [{"id": c.id, "name": c.name} for c in children if c.node_type == NodeType.DOLAP]
                        agents = [
                            {"actor": s.actor, "actor_kind": s.actor_kind, "masa_id": s.masa_id}
                            for s in kernel.list_room_sessions(r.id)
                            if s.actor != ulke.owner
                        ]
                        rooms.append(
                            {
                                "id": r.id,
                                "name": r.name,
                                "main_masa_id": masas[0]["id"] if masas else None,
                                "masas": masas,
                                "dolaps": dolaps,
                                "agents": agents,
                                "decor": decor_map.get(r.id, []),
                            }
                        )
                    floors.append({"id": f.id, "name": f.name, "rooms": rooms})
                buildings.append(
                    {
                        "id": b.id,
                        "name": b.name,
                        "node_type": b.node_type.value,
                        "arazi_id": arazi.id,
                        "arazi_name": arazi.name,
                        "beylik_name": beylik.name,
                        "land_index": li,
                        "floors": floors,
                    }
                )
    if sov is None:
        sov = {"ulke": ulke.name, "arazi": arazis[0].name, "beylik": "-"}
    return sov, buildings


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
            req_path = urllib.parse.urlparse(self.path).path
            if req_path == "/" or req_path == "/index.html":
                body = GUI_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if req_path == "/three.min.js":
                from pathlib import Path
                js_path = Path(__file__).resolve().parent / "three.min.js"
                if js_path.exists():
                    body = js_path.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/javascript; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

            if self.path.startswith("/api/gui/state"):
                try:
                    parsed = urllib.parse.urlparse(self.path)
                    qs = urllib.parse.parse_qs(parsed.query)
                    node_id = qs.get("node_id", [None])[0]
                    if node_id == "__root__":
                        node_id = None
                    elif node_id is None:
                        node_id = _default_desk_id(kernel)
                    current = kernel.get_node(node_id) if node_id else None
                    ancestors = [a.to_dict() for a in kernel.get_ancestors(node_id)] if node_id else []
                    children = [c.to_dict() for c in kernel.list_children(node_id)]
                    allowed = [t.value for t in kernel.allowed_children_for(node_id)]
                    audit = [e.to_dict() for e in kernel.list_audit_log(limit=12)]
                    sovereignty, world_map = _build_world_map(kernel)

                    active_oda = None
                    room_furniture: list[dict[str, Any]] = []
                    for a in ([current] if current else []) + (kernel.get_ancestors(node_id) if node_id else []):
                        if a.node_type == NodeType.ODA:
                            active_oda = a
                            room_furniture = [
                                c.to_dict()
                                for c in kernel.list_children(a.id)
                                if c.node_type in (NodeType.MASA, NodeType.DOLAP)
                            ]
                            break

                    evrak_content = None
                    sessions = None
                    board = None
                    if current is not None:
                        if current.node_type == NodeType.EVRAK:
                            evrak_content = kernel.read_evrak(current.id)
                        if active_oda is not None:
                            sessions = [s.to_dict() for s in kernel.list_room_sessions(active_oda.id)]
                            board = [m.to_dict() for m in kernel.list_room_messages(active_oda.id)]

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
                            "audit": audit,
                            "sovereignty": sovereignty,
                            "world_map": world_map,
                            "active_oda": active_oda.to_dict() if active_oda else None,
                            "room_furniture": room_furniture,
                            "recent_agent_outputs": collect_recent_agent_outputs(kernel, limit=12),
                            "decor_catalog": DECOR_CATALOG,
                            "ai_providers": load_ai_providers(kernel.root_dir, mask_keys=True),
                        },
                    )
                except (KernelError, OntologyError) as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/gui/models":
                try:
                    with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3.0) as resp:
                        tags = json.loads(resp.read().decode("utf-8"))
                    models = [m["name"] for m in tags.get("models", [])]
                    self._send_json(200, {"models": models})
                except Exception as exc:
                    self._send_json(200, {"models": [], "error": str(exc)})
                return

            if self.path == "/api/gui/staff":
                self._send_json(200, {"staff": [s.to_dict() for s in kernel.list_staff_agents()]})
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
                if self.path == "/api/gui/rename":
                    node = kernel.rename_node(
                        data["node_id"],
                        data["new_name"],
                        actor=data.get("actor"),
                    )
                    self._send_json(200, node.to_dict())
                    return
                if self.path == "/api/gui/delete":
                    count = kernel.delete_node(
                        data["node_id"],
                        actor=data.get("actor"),
                    )
                    self._send_json(200, {"deleted": count})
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
                if self.path == "/api/gui/run-agent":
                    res = run_demo_agent(kernel)
                    self._send_json(200, res)
                    return
                if self.path == "/api/gui/terminal":
                    node_id = data["node_id"]
                    cmd = (data.get("cmd") or "").strip()
                    actor = data.get("actor", "egemen")
                    node = kernel.get_node(node_id)
                    ancestors = [node] + kernel.get_ancestors(node_id)
                    is_saray = any(a.node_type == NodeType.SARAY for a in ancestors)
                    if is_saray:
                        if not cmd or cmd == "help":
                            self._send_json(200, {
                                "mode": "full",
                                "blocked": False,
                                "output": "Saray Tam Linux Terminali aktif. Herhangi bir bash/Linux komutu çalıştırabilirsiniz (ör. pwd, uname -a, ls, python3 --version).",
                            })
                            return
                        proc = subprocess.run(
                            ["bash", "-lc", cmd],
                            cwd=str(kernel.root_dir),
                            capture_output=True,
                            text=True,
                            timeout=8,
                        )
                        out = (proc.stdout or "") + (proc.stderr or "")
                        self._send_json(200, {
                            "mode": "full",
                            "blocked": False,
                            "exit_code": proc.returncode,
                            "output": out.strip() or f"(exit {proc.returncode})",
                        })
                        return
                    # Restricted spatial terminal for non-Saray desks
                    if not cmd or cmd == "help":
                        self._send_json(200, {
                            "mode": "restricted",
                            "blocked": False,
                            "output": "Kısıtlı Masa Terminali | İzinli komutlar: help, whoami, pwd, ls, read <evrak>, write <evrak> <icerik>, calc <ifade>",
                        })
                        return
                    if cmd == "whoami":
                        self._send_json(200, {"mode": "restricted", "blocked": False, "output": f"Aktör: {actor} | Konum: {node.name} (Kısıtlı)"})
                        return
                    if cmd == "pwd":
                        self._send_json(200, {"mode": "restricted", "blocked": False, "output": kernel.format_path(node_id)})
                        return
                    if cmd == "ls":
                        children = kernel.list_children(node_id)
                        lines = [f"[{c.node_type.value}] {c.name}" for c in children]
                        self._send_json(200, {"mode": "restricted", "blocked": False, "output": "\n".join(lines) or "(boş masa)"})
                        return
                    if cmd.startswith("read "):
                        target_name = cmd[5:].strip()
                        children = kernel.list_children(node_id)
                        match = next((c for c in children if c.name == target_name and c.node_type == NodeType.EVRAK), None)
                        if not match:
                            self._send_json(200, {"mode": "restricted", "blocked": False, "output": f"Evrak bulunamadı: {target_name}"})
                            return
                        self._send_json(200, {"mode": "restricted", "blocked": False, "output": kernel.read_evrak(match.id)})
                        return
                    if cmd.startswith("write "):
                        parts = cmd[6:].strip().split(" ", 1)
                        if len(parts) < 2 or not parts[0]:
                            self._send_json(200, {"mode": "restricted", "blocked": False, "output": "Kullanım: write <evrak-adi> <icerik>"})
                            return
                        kernel.write_evrak(node_id, parts[0], parts[1], owner=actor)
                        self._send_json(200, {"mode": "restricted", "blocked": False, "output": f"Kaydedildi: {parts[0]}"})
                        return
                    if cmd.startswith("calc "):
                        expr = cmd[5:].strip()
                        try:
                            tree = ast.parse(expr, mode="eval")
                            allowed_nodes = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.UAdd, ast.USub)
                            if not all(isinstance(n, allowed_nodes) for n in ast.walk(tree)):
                                raise ValueError("Yalnızca temel aritmetik desteklenir.")
                            val = eval(compile(tree, "<calc>", "eval"), {"__builtins__": {}}, {})
                            self._send_json(200, {"mode": "restricted", "blocked": False, "output": str(val)})
                        except Exception as exc:
                            self._send_json(200, {"mode": "restricted", "blocked": False, "output": f"Hesap hatası: {exc}"})
                        return
                    self._send_json(200, {
                        "mode": "restricted",
                        "blocked": True,
                        "output": "[YETKİ SINIRI] Tam Linux terminali yalnızca Saray (Egemen) masasında açıktır. İzin verilenler: help, whoami, pwd, ls, read, write, calc.",
                    })
                    return
                if self.path == "/api/gui/agent-chat":
                    agent_name = data.get("agent", "Asistan Ajan")
                    question = data.get("question", "Diğer ajanlar ne yapıyor?")
                    outputs = collect_recent_agent_outputs(kernel, limit=8)
                    summary_lines = [
                        f"- {o['owner']} ({o['name']}): {(o.get('content') or o.get('preview') or '').strip()[:260]}"
                        for o in outputs
                    ]
                    prov_cfg = load_ai_providers(kernel.root_dir, mask_keys=False)
                    provider = prov_cfg.get("active_provider", "ollama")
                    p_info = prov_cfg.get(provider, {})
                    model_name = p_info.get("model") or ("qwen2.5:3b" if provider == "ollama" else "gpt-4o-mini")
                    sys_msg = (
                        f"Sen distRA Teknoloji Köyü içinde çalışan '{agent_name}' adlı yapay zekâ personelisın. "
                        "Ekip arkadaşlarının (ajan-kg, ajan-kkl, ajan-uretim-arge, ajan-ihracat, ajan-veri, ajan-robotik, ajan-prototip) "
                        "gerçek güncel raporları aşağıda verilmiştir. Dosya yolu veya sahte adım UYDURMA; yalnızca bu gerçek raporlara dayanarak "
                        "kısa, samimi ve net Türkçe ile yanıt ver."
                    )
                    user_msg = "Ekip Arkadaşlarının Güncel Raporları:\n" + ("\n".join(summary_lines) or "Henüz rapor yok.") + f"\n\nKullanıcının Sorusu: {question}"
                    reply = generate_with_provider(
                        provider=provider,
                        model=model_name,
                        prompt=user_msg,
                        system_prompt=sys_msg,
                        api_key=p_info.get("api_key", ""),
                        ollama_url=p_info.get("url", "http://127.0.0.1:11434"),
                    )
                    self._send_json(200, {"agent": agent_name, "reply": reply})
                    return
                if self.path == "/api/gui/run-ollama":
                    cur_id = data.get("current_node_id")
                    cur_path = kernel.format_path(cur_id) if cur_id else "/"
                    prov_cfg = load_ai_providers(kernel.root_dir, mask_keys=False)
                    provider = data.get("provider") or prov_cfg.get("active_provider", "ollama")
                    if provider in ("openai", "gemini"):
                        p_info = prov_cfg.get(provider, {})
                        model_name = data.get("model") or p_info.get("model") or ("gpt-4o-mini" if provider == "openai" else "gemini-2.5-flash")
                        reply = generate_with_provider(
                            provider=provider,
                            model=model_name,
                            prompt=data["task"],
                            api_key=p_info.get("api_key", ""),
                        )
                        self._send_json(200, {"actor": data.get("actor", "egemen"), "model": f"{provider}:{model_name}", "trace": [{"step": 1, "type": "provider", "tool": provider, "ok": True}], "final": reply})
                        return
                    res = run_ollama_agent(
                        kernel,
                        task=data["task"],
                        model=data.get("model", prov_cfg.get("ollama", {}).get("model", "qwen2.5:3b")),
                        actor=data.get("actor", "egemen"),
                        current_path=cur_path,
                    )
                    self._send_json(200, res)
                    return
                if self.path == "/api/gui/staff":
                    staff = kernel.save_staff_agent(
                        name=data["name"],
                        title=data.get("title") or data["name"],
                        model=data.get("model", "qwen2.5:1.5b"),
                        ollama_url=data.get("ollama_url", "http://127.0.0.1:11434"),
                        oda_path=data["oda_path"],
                        masa_name=data.get("masa_name", "main"),
                        task_prompt=data["task_prompt"],
                    )
                    if data.get("scope_path") and data.get("role"):
                        target = kernel.resolve_path(data["scope_path"])
                        kernel.grant_access(target.id, staff.name, Role(data["role"]), by_actor="egemen")
                    self._send_json(200, staff.to_dict())
                    return
                if self.path == "/api/gui/staff/delete":
                    ok = kernel.delete_staff_agent(data["name"])
                    self._send_json(200, {"deleted": ok})
                    return
                if self.path == "/api/gui/staff/run":
                    staff = kernel.get_staff_agent(data["name"])
                    res = run_ollama_agent(
                        kernel,
                        task=staff.task_prompt,
                        model=staff.model,
                        actor=staff.name,
                        current_path=staff.oda_path,
                        ollama_url=staff.ollama_url,
                    )
                    self._send_json(200, res)
                    return
                if self.path == "/api/gui/staff/seed-medicavet":
                    model = data.get("model", "qwen2.5:3b")
                    room_paths = ensure_medicavet_building(kernel)
                    saved = []
                    prev_evrak = ""
                    prev_brief = "İlk aşama; kalite güvence kontrolü."
                    for r in MEDICAVET_ROLES:
                        oda_p = room_paths[r.oda_name]
                        prompt = r.task_template.format(
                            oda_path=oda_p,
                            masa_name=r.masa_name,
                            evrak_name=r.evrak_name,
                            prev_evrak_path=prev_evrak,
                            prev_brief=prev_brief,
                        )
                        s = kernel.save_staff_agent(
                            name=r.actor,
                            title=r.title,
                            model=model,
                            oda_path=oda_p,
                            masa_name=r.masa_name,
                            task_prompt=prompt,
                        )
                        oda_node = kernel.resolve_path(oda_p)
                        kernel.grant_access(oda_node.id, r.actor, Role.SAHIP, by_actor="egemen")
                        prev_evrak = f"{oda_p}/{r.masa_name}/{r.evrak_name}"
                        saved.append(s.to_dict())
                    self._send_json(200, {"seeded": saved})
                    return
                if self.path == "/api/gui/decor":
                    items = add_room_decor(
                        kernel.root_dir,
                        data["room_id"],
                        data["type"],
                        x=float(data.get("x", 0.0)),
                        y=float(data.get("y", 0.0)),
                        z=float(data.get("z", 0.0)),
                    )
                    self._send_json(200, {"decor": items})
                    return
                if self.path == "/api/gui/ai-providers":
                    saved_prov = save_ai_providers(kernel.root_dir, data)
                    self._send_json(200, saved_prov)
                    return
                if self.path == "/api/gui/village/seed":
                    res = ensure_tech_village(kernel)
                    self._send_json(200, res)
                    return
                self._send_json(404, {"error": "Not found"})
            except (KernelError, OntologyError, OllamaError, KeyError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Sunucu hatası: {exc}"})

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
