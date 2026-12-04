---
name: drawio-diagrams
description: >-
  Build clean, human-editable draw.io (.drawio) architecture, DFD, UML sequence,
  workflow, and presentation diagrams with manual flow-based layout, zero-crossing
  orthogonal routing, real font-metric sizing, and native draw.io CLI export
  (including a built-in macOS Launch Services crash fix). Always emits native
  uncompressed Electron XML with random 20-char cell and diagram IDs by default
  so files open and edit cleanly in desktop draw.io and Confluence macros, with
  --export-only support to preserve manual edits. Use when creating or updating
  draw.io / diagrams.net technical diagrams, system architectures, data flows,
  or slide visuals (also triggers on Russian requests: диаграмма, схема
  архитектуры, схема потоков в draw.io). Do not use for physical L1/L2 site
  network port maps, rack/RJ45 panels, or Wi-Fi site plans, or when the user
  asks only for inline text Mermaid/PlantUML.
license: MIT
compatibility: >-
  Python 3.10+ (standard library only; Pillow optional for exact TTF font metrics).
  Draw.io Desktop is required only for rendering PNG, SVG, PDF, or re-saving XML.
metadata:
  author: websanya
  version: "1.0.0"
---

# Draw.io Diagrams

Create publication-grade, human-editable draw.io diagrams where layout, routing,
typography, and export are deterministic and verified visually.

Throughout this guide, **`<SKILL_DIR>`** refers to the directory containing this
`SKILL.md` file (for example `~/.agents/skills/drawio-diagrams`,
`~/.claude/skills/drawio-diagrams`, or `~/.codex/skills/drawio-diagrams`). Always
resolve `scripts/` relative to `<SKILL_DIR>`, not the user's project working directory.

## Core Invariants

1. **Native editable XML by default:** Always emit uncompressed UTF-8 XML
   (`compressed="false"`), `host="Electron"`, a random 20-char `diagram id`, and
   random 20-char cell prefixes (`<rand20>-<n>`) rather than sequential `node1`/`e1`.
   Files must open cleanly in desktop draw.io and Confluence draw.io macros as if
   drawn by hand. Keep the `.drawio` source next to every export.
2. **Manual layout over auto-layout:** Position nodes along the natural flow of
   signal, data, or process with explicit routing corridors. Never rely on automatic
   graph layout for final diagrams.
3. **Zero-crossing orthogonal routing:** Use `edgeStyle=orthogonalEdgeStyle;rounded=1`,
   explicit port anchors (`exitX/exitY/entryX/entryY`, `exitPerimeter=0;entryPerimeter=0`),
   and explicit `<Array as="points">` waypoints. Order parallel turns so edges never
   cross. Read [references/xml-and-routing.md](references/xml-and-routing.md) for turn
   ordering, bus bars, and direction conventions.
4. **Strict 4-layer z-order:** Emit cells in exact order:
   `background & zones → edges → nodes → labels & zone titles`.
   Edge labels sit near straight segments with opaque white fill
   (`labelBackgroundColor=#FFFFFF`); zone titles render last on zone-colored fill
   above all edges.
5. **Preserve manual edits (`--export-only`):** Every generator script must support
   `--build-only` and `--export-only`. After a human edits the `.drawio` file in
   desktop draw.io, re-export PNG/SVG/PDF with `--export-only` without overwriting XML.
6. **Native draw.io export only:** Always render through `<SKILL_DIR>/scripts/drawio_export.py`
   (which launches macOS `draw.io.app` via Launch Services with real exit-status
   tracking to avoid `electron/electron#52815`, wraps headless Linux in `xvfb-run`,
   and auto-detects Windows `draw.io.exe`). Never substitute `rsvg-convert` or
   third-party SVG rasterizers.
7. **Zero secrets in shared diagrams:** Never place passwords, API tokens, private
   keys, or sensitive credentials into shared `.drawio` files or rendered images.

## Workflow

### Step 1: Select a Preset and Canvas

Default preset when none is specified: **`pastel-technical`** (Arial, 5 pastel
semantic roles, `800px` vertical guide or wide landscape map, `shadow=0`).

For alternative presets (`architecture-classic` for DFD/UML/wiki, `slide-clean` for
presentations) or custom local overrides (`~/.config/drawio-diagrams/presets.json`
or `--presets-file`), read [references/presets.md](references/presets.md).

### Step 2: Design Flow, Corridors, and Split Strategy

- Lay out nodes left-to-right or top-to-bottom along the primary flow.
- Keep consistent grid increments (`4px` or `10px`), equal padding inside sibling
  cards, and aligned baselines across columns/rows.
- For tall UML sequence diagrams, split by scenario/event into separate pages or
  files instead of one giant sheet with empty lifelines; widen actor gaps to fit the
  widest message label (compose actors, lifelines, `alt`/`else` frames, and notes
  from `box()`, `edge()`, `zone()`, and `text()`).
- Keep one color = one meaning across every page in a set, reinforce link types with
  text or dash patterns for grayscale readability, and include a compact legend when
  multiple line/node categories appear.

### Step 3: Build with `<SKILL_DIR>/scripts/drawio_kit.py`

Write a concise project build script that locates `<SKILL_DIR>/scripts` portably and
uses `run_build_cli(...)` (stdlib-only; automatically uses Pillow TTF metrics if
installed and falls back to calibrated built-in glyph widths otherwise).

Note that `run_build_cli` invokes `build_fn(presets_file: Path | None) -> DiagramBook`
with a single `Path | None` argument (from `--presets-file`):

```python
import os
import sys
from pathlib import Path

for candidate in (
    os.environ.get("DRAWIO_SKILL_SCRIPTS"),
    Path.home() / ".agents/skills/drawio-diagrams/scripts",
    Path.home() / ".claude/skills/drawio-diagrams/scripts",
    Path.home() / ".codex/skills/drawio-diagrams/scripts",
    Path.home() / ".cursor/skills/drawio-diagrams/scripts",
    Path.home() / ".gemini/config/skills/drawio-diagrams/scripts",
    Path.home() / ".gemini/antigravity/skills/drawio-diagrams/scripts",
):
    if candidate and (Path(candidate) / "drawio_kit.py").is_file():
        sys.path.insert(0, str(candidate))
        break

from drawio_kit import DiagramBook, DiagramPage, run_build_cli


def build(presets_file: Path | None) -> DiagramBook:
    book = DiagramBook()
    p = DiagramPage("Overview", preset="pastel-technical", width=800, height=640, presets_override=presets_file)
    # Use p.header(), p.card(), p.box(), p.bus(), p.zone(), p.edge(), p.text(), p.edge_label(), p.legend()
    book.add_page(p)
    return book


if __name__ == "__main__":
    raise SystemExit(run_build_cli(Path(__file__).with_suffix(".drawio"), build))
```

- `run_build_cli(...)` provides `--build-only`, `--export-only`, `--pages`,
  `--formats`, `--scale`, `--border`, `--theme`, `--embed-diagram` /
  `--no-embed-diagram`, `--check-no-yo`, `--strict-warnings`, and `--presets-file`.
- If a node embeds an icon/image, inline it as a draw.io data URI via
  `extra="shape=image;image=data:image/png,<base64_payload>;"` (omit `;base64`,
  because `;` separates draw.io style pairs) so `.drawio` stays self-contained.

### Step 4: Validate Before Export

Run the static XML, geometry, overlap, text-fit, and secret linter on every `.drawio`:

```bash
python3 "<SKILL_DIR>/scripts/validate_drawio.py" --strict-warnings path/to/diagram.drawio
# Add --check-no-yo for Russian/Cyrillic diagrams
```

Fix every reported error (duplicate IDs, dangling edges, clipped text, out-of-bounds
cells, overlapping sibling nodes, leaked secret patterns) until exit code is `0`.

### Step 5: Export with `<SKILL_DIR>/scripts/drawio_export.py`

Export using the native draw.io CLI wrapper (or directly via your project script's
`run_build_cli` / `--export-only`):

```bash
# Documentation: @2x PNG + embedded-diagram SVG for every page
python3 "<SKILL_DIR>/scripts/drawio_export.py" path/to/diagram.drawio \
  --out-dir path/to/diagrams --all-pages --formats png,svg --scale 2 --border 15 --embed-diagram

# Presentation slides: @3x PNG with embedded draw.io data, zero border
python3 "<SKILL_DIR>/scripts/drawio_export.py" path/to/slides.drawio \
  --out-dir path/to/slides-png --all-pages --formats png --scale 3 --border 0 --embed-diagram

# Confluence / external upload: re-save uncompressed XML through draw.io itself
python3 "<SKILL_DIR>/scripts/drawio_export.py" path/to/diagram.drawio \
  --output path/to/published.drawio --formats xml --uncompressed
```

To open a diagram interactively in desktop draw.io on macOS: `open -a draw.io <file>`.

### Step 6: Visually Inspect and Sync

1. **Always inspect every exported PNG/PDF visually** before reporting done. XML
   passing validation does not guarantee clean line wraps or balanced whitespace.
   Use [references/checklist.md](references/checklist.md).
2. **Design review for high-stakes deliverables:** For client architecture docs,
   conference decks, or printouts, run an independent visual review on the rendered
   PNGs.
3. **Keep artifacts in sync:** When facts, topology, or copy change in docs or code,
   update `.drawio`, re-export PNG/SVG, and rebuild any parent PDF/PPTX in the same
   task.

## Copy, Anti-Slop, and Russian/Cyrillic Rules

- Write short, factual labels without filler, decorative badges, emojis, gradients,
  or drop shadows (`shadow=0`). Never add captions explaining what the diagram
  already visibly shows, and never put "Updated / v2 changelog" banners on diagrams.
- Prefer reader-friendly terminology over raw internal identifiers when non-authors
  will read the diagram.
- **Russian / Cyrillic diagrams:**
  - Always use `е` / `Е` instead of `ё` / `Ё` across all titles, nodes, edge labels,
    and legends (unless the user explicitly requests `ё`).
  - Avoid excessive em-dashes; prefer concise noun phrases or a plain hyphen/colon.
  - Reserve +15–20% horizontal margin for wide Cyrillic glyphs (`Ш`, `Щ`, `Ж`, `Ю`,
    `М`) when estimating box widths.
