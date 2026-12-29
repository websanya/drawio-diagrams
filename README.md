# drawio-diagrams

[![CI](https://github.com/websanya/drawio-diagrams/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/websanya/drawio-diagrams/actions/workflows/ci.yml)
[![Export Smoke](https://github.com/websanya/drawio-diagrams/actions/workflows/export-smoke.yml/badge.svg?branch=main)](https://github.com/websanya/drawio-diagrams/actions/workflows/export-smoke.yml)
[![Release](https://img.shields.io/github/v/release/websanya/drawio-diagrams)](https://github.com/websanya/drawio-diagrams/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

`drawio-diagrams` builds editable `.drawio` diagrams for AI coding agents with non-crossing orthogonal routing, modular C4 / UML sequence / ER (Crow's Foot & SQL DDL) builders, and geometric routing checks. It writes uncompressed Electron XML with native 20-character IDs (random or deterministic via `id_seed` / `--preserve-ids`), supports `--export-only` to keep manual edits, and avoids the macOS Launch Services crash.

It works across Antigravity, Claude Code, Codex, Cursor, Gemini CLI, and any agent that implements the [Agent Skills](https://agentskills.io) standard. Included in [Agentic Awesome Skills](https://github.com/sickn33/agentic-awesome-skills) (`v22.2.0+`, [aaskills.tech](https://aaskills.tech/)).

Project page: [English](https://websanya.github.io/drawio-diagrams/) | [Русский](https://websanya.github.io/drawio-diagrams/ru/) | [llms.txt](https://websanya.github.io/drawio-diagrams/llms.txt)

---

## Install

Install directly from this repository via `skills.sh`:

```bash
npx skills add websanya/drawio-diagrams -g
```

Install the audited copy bundled in [Agentic Awesome Skills](https://github.com/sickn33/agentic-awesome-skills):

```bash
npx agentic-awesome-skills --claude --skills drawio-diagrams
# Replace --claude with --antigravity, --codex, --cursor, or --gemini
```

Install it as a Claude Code plugin:

```bash
/plugin marketplace add websanya/drawio-diagrams
/plugin install drawio-diagrams@websanya-drawio-diagrams
```

> **Dependencies.** Python 3.10 or newer with standard library modules only, plus optional Pillow for exact TTF font metrics. Generating and validating `.drawio` files needs no external app; you need Draw.io Desktop only to render PNG, SVG, or PDF files or to re-save XML.

---

## Example prompts

Invoke the skill automatically from a matching request, or call it with `/drawio-diagrams` in Claude Code or `$drawio-diagrams` in Codex:

- "Build a `.drawio` C4 Level 2 container diagram for our storefront with customer, web app, Go API, PostgreSQL, and external payment PSP."
- "Convert this PostgreSQL `CREATE TABLE` DDL into an editable `.drawio` ER diagram with Crow's Foot cardinality in `editorial-dark`."
- "Create a UML sequence diagram in `.drawio` for our checkout payment flow with an `alt`/`else` retry branch and export PNG."
- "I adjusted labels in `slides.drawio` inside Draw.io Desktop. Re-export every page at 3x PNG without overwriting my XML edits."
- "Нарисуй в draw.io схему потоков данных или C4-схему для сервиса авторизации и биллинга без пересечений и выгрузи PNG."

---

## Examples

The scripts built every diagram below with [`scripts/drawio_kit.py`](skills/drawio-diagrams/scripts/drawio_kit.py), checked it with [`scripts/validate_drawio.py`](skills/drawio-diagrams/scripts/validate_drawio.py), and exported it through Draw.io Desktop using [`scripts/drawio_export.py`](skills/drawio-diagrams/scripts/drawio_export.py). Open any `.drawio` file in Draw.io Desktop to inspect its uncompressed XML.

### 1. Technical guide using the default `pastel-technical` preset

[Source file `examples/event-pipeline.drawio`](examples/event-pipeline.drawio)

![Order event pipeline](examples/event-pipeline.png)

[Support drawio-diagrams on Boosty](https://boosty.to/websanya)

### 2. Architecture DFD using `architecture-classic`

This diagram includes dashed trust zones with titles painted above edges, `cylinder3` stores, a vertical Kafka bus bar with horizontal taps, explicit routing corridors, read and write arrow rules, and a legend.

[Source file `examples/architecture-dfd.drawio`](examples/architecture-dfd.drawio)

![Service data flows](examples/architecture-dfd.png)

### 3. Conference slide diagram using `slide-clean`

The script renders an 1120 by 440 px canvas at 3x scale with `--embed-diagram`, while slide titles and deck chrome stay in PowerPoint or Keynote.

[Source file `examples/slide-workflow.drawio`](examples/slide-workflow.drawio)

![Delivery loop slide diagram](examples/slide-workflow.png)

### 4. Paired light and dark themes using `editorial-light` and `editorial-dark`

Both presets mirror every role and edge key in `pastel-technical`, so the same builder switches between warm paper light mode and deep plum dark mode by changing one `preset` argument.

Source files: [`examples/editorial-light.drawio`](examples/editorial-light.drawio) | [`examples/editorial-dark.drawio`](examples/editorial-dark.drawio)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/editorial-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="examples/editorial-light.png">
  <img alt="Order event pipeline in editorial light and dark themes" src="examples/editorial-light.png">
</picture>

### 5. C4 Level 2 container diagram (`C4Diagram` in `editorial-light`)

Built with [`scripts/notations/c4.py`](skills/drawio-diagrams/scripts/notations/c4.py) and checked with `validate_drawio.py --strict-warnings --notation c4`.

[Source file `examples/c4-containers.drawio`](examples/c4-containers.drawio)

![Storefront C4 Level 2 container diagram](examples/c4-containers.png)

### 6. UML sequence diagram (`SequenceDiagram` in `pastel-technical`)

Built with [`scripts/notations/sequence.py`](skills/drawio-diagrams/scripts/notations/sequence.py) using deterministic actor spacing, activation bars, `alt`/`else` fragments, and side notes. Checked with `--notation sequence`.

[Source file `examples/order-sequence.drawio`](examples/order-sequence.drawio)

![Checkout payment UML sequence diagram](examples/order-sequence.png)

### 7. ER / Crow's Foot schema from PostgreSQL DDL (`ERDiagram` + `ddl_to_drawio.py` in `editorial-dark`)

Generated directly from SQL `CREATE TABLE` statements with PK/FK/UQ badges and native draw.io Crow's Foot cardinality arrows (`ERmandOne`, `ERzeroToMany`, `ERzeroToOne`). Checked with `--notation er`.

[Source file `examples/commerce-er.drawio`](examples/commerce-er.drawio)

![Commerce relational ER diagram in editorial dark theme](examples/commerce-er.png)

---

## Why this skill exists

Most diagram generators pass nodes to an automatic layout engine and write synthetic XML such as `id="node1"`, which causes crossing connectors and shifts layout during manual edits.

`drawio-diagrams` prepares diagrams for manual editing:

1. **Manual layout and non-crossing routing.** Nodes follow data or control flow with explicit corridors, pinned ports via `exitX`, `exitY`, `entryX`, and `entryY`, ordered parallel turns, and elongated bus bars for brokers.
2. **Native Electron XML.** The builder writes uncompressed UTF-8 XML with `compressed="false"`, `host="Electron"`, a native 20-character diagram ID, and `<id20>-<n>` cell IDs (random by default, or stable across rebuilds with `id_seed` or `--preserve-ids`) so files open for editing in Draw.io Desktop and Confluence macros.
3. **Manual edits preserved with `--export-only`.** Project scripts that call `run_build_cli(...)` support `--build-only`, `--export-only`, and `--pages`. After you edit a label or connector in Draw.io Desktop, run `--export-only` to render PNG, SVG, or PDF without overwriting the XML.
4. **Cross-platform CLI export.** Calling `/Applications/draw.io.app/Contents/MacOS/draw.io --export` crashes Electron during app registration in [electron/electron#52815](https://github.com/electron/electron/issues/52815). `drawio_export.py` launches Draw.io Desktop through `open -a` with `kqueue` `NOTE_EXITSTATUS` exit-code tracking. It wraps headless Linux runs in `xvfb-run -a`, locates `draw.io.exe` on Windows, and replaces target files through temporary files.
5. **Static checks and visual review.** Before export, `validate_drawio.py` catches duplicate IDs, dangling edges, invalid geometry, out-of-bounds cells, overlapping cards, text overflow, external images, and credential patterns. You then inspect each rendered PNG visually.

---

## Included standard-library scripts

| Script | Purpose |
|---|---|
| [`skills/drawio-diagrams/scripts/drawio_kit.py`](skills/drawio-diagrams/scripts/drawio_kit.py) | Builds native XML in four z-order layers, includes five presets, deterministic `id_seed` / `--preserve-ids`, `fan_out()` / `corridor_route()` / `auto_size_box()`, Pillow or stdlib text metrics, and `run_build_cli` (`--build-only`, `--export-only`, `--pages`, `--notation`, `--no-routing-checks`). |
| [`skills/drawio-diagrams/scripts/notations/`](skills/drawio-diagrams/scripts/notations/__init__.py) | Lazy modular builders on top of `drawio_kit.py`: `C4Diagram` (`c4.py`), `SequenceDiagram` (`sequence.py`), and `ERDiagram` (`er.py`). |
| [`skills/drawio-diagrams/scripts/ddl_to_drawio.py`](skills/drawio-diagrams/scripts/ddl_to_drawio.py) | Parses PostgreSQL/SQL `CREATE TABLE` and `ALTER TABLE` constraints (PK, UNIQUE, FK, multi-schema) into editable Crow's Foot `.drawio` ER diagrams. |
| [`skills/drawio-diagrams/scripts/validate_drawio.py`](skills/drawio-diagrams/scripts/validate_drawio.py) | Checks XML structure, native IDs, edge crossings (`EDGE_CROSSING`), edge-through-node (`EDGE_THROUGH_NODE`), z-order (`Z_ORDER_VIOLATION`), bounds, overlaps, HTML text fit, secrets, and `--notation c4|sequence|er`. |
| [`skills/drawio-diagrams/scripts/drawio_export.py`](skills/drawio-diagrams/scripts/drawio_export.py) | Exports PNG, SVG, PDF, and XML through Draw.io Desktop using Launch Services and `kqueue` on macOS, `xvfb-run` on headless Linux, and auto-detected paths on Windows, with stdlib artifact verification before transactional replacement. |

### Platform export notes

- **macOS.** Install Draw.io Desktop with `brew install --cask drawio` or set `DRAWIO_APP=/path/to/draw.io.app`.
- **Linux in headless or CI environments.** Install `drawio` and `xvfb`; `drawio_export.py` prepends `xvfb-run` whenever `DISPLAY` and `WAYLAND_DISPLAY` are unset, even with `DRAWIO_BIN`.
- **Windows.** `drawio_export.py` checks `PATH`, `Program Files\draw.io\draw.io.exe`, and `%LOCALAPPDATA%\Programs\draw.io\draw.io.exe`, or reads `DRAWIO_BIN`.

### Custom local presets

Keep private or brand palettes out of git in `~/.config/drawio-diagrams/presets.json` or pass `--presets-file /path/to/presets.json`. Partial overrides deep-merge onto built-in presets without overwriting sibling roles. Set `DRAWIO_IGNORE_USER_PRESETS=1` for isolated builds that ignore local user presets. See [`references/presets.md`](skills/drawio-diagrams/references/presets.md).

---

## Data handling and security

- **Local execution only.** All included scripts and notation modules run offline with Python standard library modules and optional local Pillow. They make no network requests, send no telemetry, and upload no user data.
- **Scoped file reads and writes.** Scripts write only to paths you pass on the command line and temporary sibling files during atomic export replacement. Optional home-directory reads are limited to local TTF font files for text measurement and `~/.config/drawio-diagrams/presets.json`, which `DRAWIO_IGNORE_USER_PRESETS=1` disables.
- **Process handling on macOS.** To avoid `electron/electron#52815`, `drawio_export.py` launches `/usr/bin/open -a <draw.io.app> -g -n -W` with a per-run `--drawio-launch=<uuid>` token and `shell=False`. It queries `pgrep -u <uid>` and `ps -p <pid>` only for that exact `draw.io.app` path and token so `kqueue` can read the exit status. `os.kill` runs only on export timeout and only for that single launch token, leaving interactive Draw.io Desktop windows untouched.
- **Pre-export safety checks.** `validate_drawio.py` flags credential patterns (`SECRET_DETECTED`) and external non-data-URI image links (`EXTERNAL_IMAGE`) before rendering.

---

## Development and verification

```bash
# Run unit tests with standard library modules and with Pillow if installed
python3 -m unittest discover -s tests -v

# Validate example diagrams using the same flags as CI
python3 skills/drawio-diagrams/scripts/validate_drawio.py --strict-warnings --check-no-yo examples/*.drawio

# Rebuild and re-export examples using Draw.io Desktop
python3 examples/build_examples.py

# Re-export only to keep manual edits in examples/*.drawio
python3 examples/build_examples.py --export-only
```

## Changelog and license

- Release history: [CHANGELOG.md](CHANGELOG.md)
- License: [MIT](LICENSE)
