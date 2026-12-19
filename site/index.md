# drawio-diagrams (EN)

drawio-diagrams gives AI coding agents manual flow layout, modular C4 / UML sequence / ER (SQL DDL) builders, geometric routing checks, uncompressed Electron XML with deterministic or random 20-character IDs, --export-only edit preservation, and a macOS Launch Services export wrapper. Works across Antigravity, Claude Code, Codex, Cursor, and Gemini CLI.

## Standard-library scripts and notation modules

Every script and notation module runs offline with Python 3.10+ and zero network requests. Pillow is optional for exact TTF font metrics, and Draw.io Desktop is only needed when exporting PNG, SVG, or PDF.

### `drawio_kit.py + notations/*` (Builder + Notations)

Writes uncompressed UTF-8 XML with compressed="false" and host="Electron" across four z-order layers. Ships five presets, deterministic id_seed / --preserve-ids, fan_out() / corridor_route() helpers, modular C4Diagram / SequenceDiagram / ERDiagram builders, and ddl_to_drawio.py for PostgreSQL/SQL DDL.

### `validate_drawio.py` (Validator)

Checks XML structure, duplicate IDs, dangling edges, edge crossings (EDGE_CROSSING), edge-through-node (EDGE_THROUGH_NODE), z-order (Z_ORDER_VIOLATION), bounds, overlaps, HTML text fit, external image URLs, secrets, and --notation c4|sequence|er. Supports --strict-warnings, --check-no-yo, --no-routing-checks, and --json.

### `drawio_export.py` (Exporter)

Exports PNG, SVG, PDF, and XML through Draw.io Desktop. Uses Launch Services (open -a) plus kqueue NOTE_EXITSTATUS on macOS to avoid electron/electron#52815, wraps headless Linux in xvfb-run, verifies PNG/SVG/PDF/XML structure before transactional replacement, and detects draw.io.exe on Windows.

## Install for your coding agent

Install directly from GitHub via skills.sh, pull the audited copy bundled in Agentic Awesome Skills (v22.2.0+), or add it as a Claude Code marketplace plugin.

### skills.sh (CLI)

```bash
npx skills add websanya/drawio-diagrams -g
```

Installs globally for Antigravity, Claude Code, Codex, Cursor, Gemini CLI, and other Agent Skills tools.

### Agentic Awesome Skills

```bash
npx agentic-awesome-skills --claude --skills drawio-diagrams
# Replace --claude with --antigravity, --codex, --cursor, or --gemini
```

Bundled in sickn33/agentic-awesome-skills (v22.2.0+) and indexed on aaskills.tech after manual script review.

### Claude Code plugin

```bash
/plugin marketplace add websanya/drawio-diagrams
/plugin install drawio-diagrams@websanya-drawio-diagrams
```

Packages the skill, license, and 1024x1024 icon in .claude-plugin/ for native Claude Code installation.

## Rendered diagram examples

Each example below comes from examples/build_examples.py, passes validate_drawio.py with --strict-warnings, and opens cleanly in Draw.io Desktop and Confluence macros.

- [examples/c4-containers.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/c4-containers.drawio) (C4 Level 2 container diagram (C4Diagram) with RabbitMQ broker, Payment PSP webhooks, PostgreSQL cylinder, and full C4 Legend.)
- [examples/commerce-er.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/commerce-er.drawio) (ER / Crow's Foot schema generated from SQL DDL (ddl_to_drawio.py + ERDiagram) with aligned columns and ER Legend in editorial-dark.)
- [examples/order-sequence.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/order-sequence.drawio) (UML sequence diagram (SequenceDiagram) with per-branch alt/else activation bars, idempotency check, timeout retry note, and uniform columns.)
- [examples/editorial-dark.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/editorial-dark.drawio) (Dark editorial preset (editorial-dark) showing transactional outbox and OTLP telemetry corridors.)
- [examples/editorial-light.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/editorial-light.drawio) (Warm paper editorial preset (editorial-light) switched from the same builder in one preset argument.)
- [examples/event-pipeline.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/event-pipeline.drawio) (Technical guide preset (pastel-technical) with WCAG 1.4.11 contrast, transactional outbox, and OTLP corridors.)
- [examples/slide-workflow.drawio](https://github.com/websanya/drawio-diagrams/blob/main/examples/slide-workflow.drawio) (Presentation preset (slide-clean) rendered on an 1120x380 canvas at 3x with --embed-diagram.)

## Day-to-day build, validation, and re-export

Project scripts built on run_build_cli keep your manual Draw.io Desktop adjustments safe. Edit a label or bend a connector in the desktop app, then run --export-only to refresh images.

```bash
# Validate example diagrams with the same strict flags as CI
python3 skills/drawio-diagrams/scripts/validate_drawio.py \
  --strict-warnings --check-no-yo examples/*.drawio

# Build XML and render PNG outputs
python3 examples/build_examples.py

# Re-export PNG/SVG/PDF after manual edits without overwriting .drawio XML
python3 examples/build_examples.py --export-only
```

## Cross-platform export behavior

| Platform | Draw.io binary resolution | Headless or OS handling |
|---|---|---|
| macOS | brew install --cask drawio or DRAWIO_APP=/path/to/draw.io.app | Launches via /usr/bin/open -a -g -n -W with a per-run UUID token and kqueue NOTE_EXITSTATUS to avoid electron/electron#52815. |
| Linux (desktop or CI) | drawio in PATH or DRAWIO_BIN=/path/to/drawio | Prepends xvfb-run -a automatically whenever DISPLAY and WAYLAND_DISPLAY are unset. Verified in GitHub Actions Export Smoke. |
| Windows | PATH, Program Files\draw.io\draw.io.exe, %LOCALAPPDATA%\Programs\draw.io\draw.io.exe, or DRAWIO_BIN | Invokes draw.io.exe directly with shell=False and replaces output files atomically through temporary siblings. |

## Explicit non-goals

- Not for physical L1/L2 rack layouts, RJ45 patch panels, or Wi-Fi floor plans.
- Not for requests that explicitly ask for inline Mermaid or PlantUML text diagrams.
- Zero telemetry, zero network requests, and zero external image embeds (validate_drawio.py blocks non-data-URI images and secret patterns before export).

## Frequently asked questions

### Why does drawio_export.py use open -a and kqueue on macOS?

Calling /Applications/draw.io.app/Contents/MacOS/draw.io --export directly on macOS triggers Electron Launch Services crash electron/electron#52815. Launching through /usr/bin/open -a with a unique --drawio-launch=<uuid> argument and tracking that single PID via kqueue avoids the crash without touching interactive Draw.io windows.

### How does --export-only protect manual edits made in Draw.io Desktop?

Project build scripts wired with run_build_cli skip XML generation when --export-only is passed. drawio_export.py reads the existing .drawio file straight from disk and writes fresh PNG, SVG, or PDF files via atomic temporary replacement.

### Are Pillow and Draw.io Desktop required?

No for XML authoring and validation. drawio_kit.py and validate_drawio.py run on Python 3.10+ standard library modules alone. Install Pillow if you want exact TTF glyph measurement instead of built-in width estimates, and install Draw.io Desktop when you need raster or vector exports.

### How do I keep company brand colors out of git?

Save partial palette overrides in ~/.config/drawio-diagrams/presets.json or pass --presets-file. Overrides deep-merge onto built-in presets without wiping sibling roles, and DRAWIO_IGNORE_USER_PRESETS=1 disables user presets in reproducible CI builds.
