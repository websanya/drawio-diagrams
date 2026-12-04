# drawio-diagrams

[![CI](https://github.com/websanya/drawio-diagrams/actions/workflows/ci.yml/badge.svg)](https://github.com/websanya/drawio-diagrams/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/drawio-diagrams)](https://github.com/websanya/drawio-diagrams/releases/latest)

`drawio-diagrams` builds editable `.drawio` diagrams for AI coding agents with non-crossing orthogonal routing. It writes uncompressed Electron XML with random 20-character IDs, supports `--export-only` to keep manual edits, and avoids the macOS Launch Services crash.

It works across Antigravity, Claude Code, Codex, Cursor, Gemini CLI, and any agent that implements the [Agent Skills](https://agentskills.io) standard.

---

## Install

```bash
npx skills add websanya/drawio-diagrams -g
```

Install it as a Claude Code plugin:

```bash
/plugin marketplace add websanya/drawio-diagrams
/plugin install drawio-diagrams@websanya-drawio-diagrams
```

> **Dependencies.** Python 3.10 or newer with standard library modules only, plus optional Pillow for exact TTF font metrics. Generating and validating `.drawio` files needs no external app; you need Draw.io Desktop only to render PNG, SVG, or PDF files or to re-save XML.

---

## Examples

The scripts built every diagram below with [`scripts/drawio_kit.py`](skills/drawio-diagrams/scripts/drawio_kit.py), checked it with [`scripts/validate_drawio.py`](skills/drawio-diagrams/scripts/validate_drawio.py), and exported it through Draw.io Desktop using [`scripts/drawio_export.py`](skills/drawio-diagrams/scripts/drawio_export.py). Open any `.drawio` file in Draw.io Desktop to inspect its uncompressed XML.

### 1. Technical guide using the default `pastel-technical` preset

[Source file `examples/event-pipeline.drawio`](examples/event-pipeline.drawio)

![Order event pipeline](examples/event-pipeline.png)

### 2. Architecture DFD using `architecture-classic`

This diagram includes dashed trust zones with titles painted above edges, `cylinder3` stores, a vertical Kafka bus bar with horizontal taps, explicit routing corridors, read and write arrow rules, and a legend.

[Source file `examples/architecture-dfd.drawio`](examples/architecture-dfd.drawio)

![Service data flows](examples/architecture-dfd.png)

### 3. Conference slide diagram using `slide-clean`

The script renders an 1120 by 440 px canvas at 3x scale with `--embed-diagram`, while slide titles and deck chrome stay in PowerPoint or Keynote.

[Source file `examples/slide-workflow.drawio`](examples/slide-workflow.drawio)

![Delivery loop slide diagram](examples/slide-workflow.png)

---

## Why this skill exists

Most diagram generators pass nodes to an automatic layout engine and write synthetic XML such as `id="node1"`, which causes crossing connectors and shifts layout during manual edits.

`drawio-diagrams` prepares diagrams for manual editing:

1. **Manual layout and non-crossing routing.** Nodes follow data or control flow with explicit corridors, pinned ports via `exitX`, `exitY`, `entryX`, and `entryY`, ordered parallel turns, and elongated bus bars for brokers.
2. **Native Electron XML.** The builder writes uncompressed UTF-8 XML with `compressed="false"`, `host="Electron"`, a random 20-character diagram ID, and `<rand20>-<n>` cell IDs so files open for editing in Draw.io Desktop and Confluence macros.
3. **Manual edits preserved with `--export-only`.** Project scripts that call `run_build_cli(...)` support `--build-only`, `--export-only`, and `--pages`. After you edit a label or connector in Draw.io Desktop, run `--export-only` to render PNG, SVG, or PDF without overwriting the XML.
4. **Cross-platform CLI export.** Calling `/Applications/draw.io.app/Contents/MacOS/draw.io --export` crashes Electron during app registration in [electron/electron#52815](https://github.com/electron/electron/issues/52815). `drawio_export.py` launches Draw.io Desktop through `open -a` with `kqueue` `NOTE_EXITSTATUS` exit-code tracking. It wraps headless Linux runs in `xvfb-run -a`, locates `draw.io.exe` on Windows, and replaces target files through temporary files.
5. **Static checks and visual review.** Before export, `validate_drawio.py` catches duplicate IDs, dangling edges, invalid geometry, out-of-bounds cells, overlapping cards, text overflow, external images, and credential patterns. You then inspect each rendered PNG visually.

---

## Included standard-library scripts

| Script | Purpose |
|---|---|
| [`skills/drawio-diagrams/scripts/drawio_kit.py`](skills/drawio-diagrams/scripts/drawio_kit.py) | Builds native XML in four z-order layers from zones to edges, nodes, and labels, includes three presets, measures text with Pillow or built-in widths, and provides `run_build_cli` with `--build-only`, `--export-only`, and `--pages`. |
| [`skills/drawio-diagrams/scripts/validate_drawio.py`](skills/drawio-diagrams/scripts/validate_drawio.py) | Checks XML structure, IDs, edges, bounds, overlaps, HTML text fit, and secrets; supports `--strict-warnings`, `--check-no-yo`, and `--json`. |
| [`skills/drawio-diagrams/scripts/drawio_export.py`](skills/drawio-diagrams/scripts/drawio_export.py) | Exports PNG, SVG, PDF, and XML through Draw.io Desktop using Launch Services and `kqueue` on macOS, `xvfb-run` on headless Linux, and auto-detected paths on Windows. |

### Platform export notes

- **macOS.** Install Draw.io Desktop with `brew install --cask drawio` or set `DRAWIO_APP=/path/to/draw.io.app`.
- **Linux in headless or CI environments.** Install `drawio` and `xvfb`; `drawio_export.py` prepends `xvfb-run` whenever `DISPLAY` and `WAYLAND_DISPLAY` are unset, even with `DRAWIO_BIN`.
- **Windows.** `drawio_export.py` checks `PATH`, `Program Files\draw.io\draw.io.exe`, and `%LOCALAPPDATA%\Programs\draw.io\draw.io.exe`, or reads `DRAWIO_BIN`.

### Custom local presets

Keep private or brand palettes out of git in `~/.config/drawio-diagrams/presets.json` or pass `--presets-file /path/to/presets.json`. Partial overrides deep-merge onto built-in presets without overwriting sibling roles. Set `DRAWIO_IGNORE_USER_PRESETS=1` for isolated builds that ignore local user presets. See [`references/presets.md`](skills/drawio-diagrams/references/presets.md).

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
