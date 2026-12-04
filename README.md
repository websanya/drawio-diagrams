# drawio-diagrams

[![CI](https://github.com/websanya/drawio-diagrams/actions/workflows/ci.yml/badge.svg)](https://github.com/websanya/drawio-diagrams/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/drawio-diagrams)](https://github.com/websanya/drawio-diagrams/releases/latest)

**Craft-first, human-editable draw.io diagrams for AI coding agents** — zero crossing spaghetti, native Electron XML with random IDs by default, safe `--export-only` re-renders, and a built-in macOS Launch Services crash fix.

Works across **Antigravity, Claude Code, Codex, Cursor, Gemini CLI**, and any agent implementing the [Agent Skills](https://agentskills.io) standard.

---

## Install

```bash
npx skills add websanya/drawio-diagrams -g
```

Or install as a Claude Code plugin:

```bash
/plugin marketplace add websanya/drawio-diagrams
/plugin install drawio-diagrams@websanya-drawio-diagrams
```

> **Dependencies:** Python 3.10+ (standard library only; Pillow is optional for exact TTF font metrics). **Draw.io Desktop** is only required when rendering PNG, SVG, PDF, or re-saving XML — generating and validating `.drawio` files works without it.

---

## Showcase

Every image below was built with [`scripts/drawio_kit.py`](skills/drawio-diagrams/scripts/drawio_kit.py), linted with [`scripts/validate_drawio.py`](skills/drawio-diagrams/scripts/validate_drawio.py), and exported through native Draw.io Desktop via [`scripts/drawio_export.py`](skills/drawio-diagrams/scripts/drawio_export.py). Open any `.drawio` source directly in Draw.io Desktop to inspect the clean XML.

### 1. Technical Guide — `pastel-technical` (Default)

[Source: `examples/event-pipeline.drawio`](examples/event-pipeline.drawio)

![Order Event Pipeline](examples/event-pipeline.png)

### 2. Architecture DFD — `architecture-classic`

Dashed trust zones with zone titles painted above edges, `cylinder3` stores, vertical Kafka bus bar with direct horizontal taps, explicit routing corridors, clear read/write arrow semantics, and a compact legend.

[Source: `examples/architecture-dfd.drawio`](examples/architecture-dfd.drawio)

![Service Data Flows DFD](examples/architecture-dfd.png)

### 3. Conference Slide Visual — `slide-clean`

`1120×440` canvas rendered at `@3x` with embedded draw.io metadata (`--embed-diagram`), leaving slide titles and deck chrome inside PPTX/Keynote.

[Source: `examples/slide-workflow.drawio`](examples/slide-workflow.drawio)

![Delivery Loop Slide Visual](examples/slide-workflow.png)

---

## Why This Skill Exists

Most diagram generators dump nodes into an auto-layout graph engine, produce tangled crossings, and emit synthetic XML (`id="node1"`) that breaks or looks unnatural when edited by hand.

`drawio-diagrams` takes the opposite approach:

1. **Manual flow-based layout & zero crossings:** Nodes follow the real flow of data or control with explicit routing corridors, pinned ports (`exitX/exitY/entryX/entryY`), ordered parallel turns, and elongated bus bars for brokers.
2. **Native Electron XML by default:** Always writes uncompressed UTF-8 XML (`compressed="false"`), `host="Electron"`, and random 20-character diagram and cell ID prefixes (`<rand20>-<n>`) so files open and edit identically in Draw.io Desktop and Confluence draw.io macros.
3. **Human-in-the-loop `--export-only`:** Project scripts wired with `run_build_cli(...)` support `--build-only`, `--export-only`, and `--pages`. Tweak a label or bend in Draw.io Desktop, then re-export PNG/SVG/PDF with `--export-only` without overwriting your edits.
4. **Crash-proof cross-platform CLI export:** On macOS, calling `/Applications/draw.io.app/Contents/MacOS/draw.io --export` directly can crash Electron on app registration ([electron/electron#52815](https://github.com/electron/electron/issues/52815)). `drawio_export.py` launches draw.io through macOS Launch Services (`open -a`) with `kqueue` `NOTE_EXITSTATUS` exit-code tracking, wraps headless Linux runs in `xvfb-run -a`, auto-detects Windows `draw.io.exe`, and replaces target files atomically.
5. **Deterministic validation + visual review:** `validate_drawio.py` catches duplicate IDs, dangling edges, invalid geometry, out-of-bounds cells, overlapping cards, text overflow, external non-data-URI images, and accidental secret leaks before export — followed by mandatory visual inspection of every rendered PNG.

---

## Included Scripts (Stdlib-Only)

| Script | Purpose |
|---|---|
| [`skills/drawio-diagrams/scripts/drawio_kit.py`](skills/drawio-diagrams/scripts/drawio_kit.py) | Native XML builder, 4-layer z-order (`zones → edges → nodes → labels`), 3 built-in presets, Pillow + stdlib text measurement, `run_build_cli` (`--build-only` / `--export-only` / `--pages`) |
| [`skills/drawio-diagrams/scripts/validate_drawio.py`](skills/drawio-diagrams/scripts/validate_drawio.py) | Static XML, ID, edge, bounds, overlap, HTML text-fit, and secret linter (`--strict-warnings`, `--check-no-yo`, `--json`) |
| [`skills/drawio-diagrams/scripts/drawio_export.py`](skills/drawio-diagrams/scripts/drawio_export.py) | Cross-platform native draw.io exporter (macOS Launch Services + `kqueue`, headless Linux `xvfb-run`, Windows auto-detect, atomic PNG/SVG/PDF/XML) |

### Platform Notes (Export)

- **macOS:** Install Draw.io Desktop (`brew install --cask drawio`) or set `DRAWIO_APP=/path/to/draw.io.app`.
- **Linux (headless / CI):** Install `drawio` and `xvfb` (`xvfb-run` is applied automatically when `DISPLAY` / `WAYLAND_DISPLAY` are unset, including for `DRAWIO_BIN`).
- **Windows:** `drawio_export.py` checks `PATH` and standard `Program Files\draw.io\draw.io.exe` / `%LOCALAPPDATA%\Programs\draw.io\draw.io.exe`, or set `DRAWIO_BIN`.

### Custom Local Presets

Keep private or brand palettes out of git in `~/.config/drawio-diagrams/presets.json` or pass `--presets-file /path/to/presets.json`. Partial overrides deep-merge onto built-in presets without clobbering sibling roles. Set `DRAWIO_IGNORE_USER_PRESETS=1` for hermetic builds. See [`references/presets.md`](skills/drawio-diagrams/references/presets.md).

---

## Development & Verification

```bash
# Run unit tests (stdlib-only and with Pillow if installed)
python3 -m unittest discover -s tests -v

# Validate showcase diagrams (matches CI)
python3 skills/drawio-diagrams/scripts/validate_drawio.py --strict-warnings --check-no-yo examples/*.drawio

# Rebuild and re-export examples (requires Draw.io Desktop)
python3 examples/build_examples.py

# Re-export only (preserves manual edits in examples/*.drawio)
python3 examples/build_examples.py --export-only
```

## Changelog & License

- Release history: [CHANGELOG.md](CHANGELOG.md)
- License: [MIT](LICENSE)
