# Changelog

All notable changes to `drawio-diagrams` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-12-19

### Added
- Deterministic native 20-character IDs via `deterministic_id(seed)` and `DiagramPage(..., id_seed=...)`, plus `DiagramBook.preserve_ids_from(path)` and `--preserve-ids` in `run_build_cli(...)` so rebuilding a diagram keeps `git diff` minimal without introducing hand-coded IDs.
- Routing and sizing helpers in `drawio_kit.py`: `auto_size_box()`, `DiagramPage.corridor_route()`, and constraint-graph sorted `DiagramPage.fan_out()` for crossing-free 1-to-N branching across all four directions (`right`, `left`, `down`, `up`).
- Geometric routing linter and notation checks in `validate_drawio.py`: detects `EDGE_CROSSING`, `EDGE_THROUGH_NODE`, and `Z_ORDER_VIOLATION` warnings (suppressible via `--no-routing-checks`, and `Z_ORDER_VIOLATION` is automatically relaxed under `run_build_cli --export-only` for hand-edited Draw.io Desktop files), plus `--notation c4|sequence|er` checks (`C4_UNLABELED_RELATIONSHIP`, `SEQ_UNLABELED_MESSAGE`, `SEQ_NON_MONOTONIC_Y`, `ER_MISSING_CARDINALITY`).
- Modular stdlib notation builders under `skills/drawio-diagrams/scripts/notations/` (lazily re-exported from `drawio_kit.py`):
  - `C4Diagram` (`notations/c4.py`) for C4 Context, Container, and Component views across all five built-in presets.
  - `SequenceDiagram` (`notations/sequence.py`) with automatic actor spacing, activation bars, self-calls, side notes, `alt`/`opt`/`loop`/`par` combined fragments with `else` dividers, and automatic multi-page pagination.
  - `ERDiagram`, `ERTable`, `ERColumn` (`notations/er.py`) with PK/FK/UQ badges, native draw.io Crow's Foot cardinality arrows (`ERmandOne`, `ERzeroToOne`, `ERoneToMany`, `ERzeroToMany`, `ERmany`, `ERone`), multi-schema table keys, and self-referencing loops.
- Standard-library PostgreSQL/SQL DDL converter `skills/drawio-diagrams/scripts/ddl_to_drawio.py` parsing `CREATE TABLE`, inline and table-level constraints, `ALTER TABLE ... ADD CONSTRAINT ... PRIMARY KEY / UNIQUE / FOREIGN KEY`, multi-word SQL types, and multi-schema schemas into editable `.drawio` ER diagrams.
- Lazy notation reference guides (`references/notations/c4.md`, `references/notations/sequence.md`, `references/notations/er.md`), built-in vector stencil catalog (`references/shapes-catalog.md`), and three new rendered examples (`examples/c4-containers`, `examples/order-sequence`, `examples/commerce-er`).
- CI guardrails in `.github/workflows/ci.yml` enforcing a `SKILL.md` word budget (<= 1800 words), description length (<= 1024 chars), relative link integrity, and strict `--notation` checks on notation examples.

### Changed
- Added Crow's Foot ER arrowheads to `_OPEN_ARROWS` in `drawio_kit.py` so `startFill=0` and `endFill=0` apply automatically on ER edges.
- Updated `SKILL.md` with a compact lazy routing table for notations and stencils while keeping context size under 1,600 words, and fixed the preset count note in `references/presets.md` (five built-in presets).

## [1.1.1] - 2026-12-17

### Changed
- Added breathing room around inline edge labels (`label_padding=(5, 8)` in `DiagramPage.edge()`; pass `label_padding=None` or `(0, 0)` for raw unwrapped text) and standalone `edge_label()` backdrops (`pad_y=4`, `pad_x=9`, increasing default height/width by 6 px) so arrow shafts do not collide with label glyphs.
- Lightened `editorial-light` canvas background to warm ivory `#F8F4EC` (`#FFFFFF` `slate` and legend panels, softened card strokes `#4D729E`/`#338075`/`#B5584F`/`#A66E1E`/`#8C7D68`) and balanced `editorial-dark` card stroke luminance (`#6B8FC7`/`#3FA8A0`/`#C86A86`/`#C9A14A`) so borders stay cohesive while keeping WCAG >= 4.5:1 text and >= 3:1 non-text contrast.
- Rebuilt example diagrams, WebP site assets, and updated live Draw.io Desktop smoke checks to match the refined `editorial-light` and `editorial-dark` palettes.

## [1.1.0] - 2026-12-17

### Added
- Built-in paired `editorial-light` (warm archival paper `#F4EDE0`) and `editorial-dark` (deep plum `#141122`) presets in `drawio_kit.py`, inspired by NeoRetro themes, with 1-to-1 `roles` and `edges` key parity with `pastel-technical` and WCAG-verified text (>= 4.5:1) and stroke (>= 3:1) contrast.
- Public `verify_exported_artifact(path, fmt, *, embed_diagram=False, uncompressed=False)` helper in `drawio_export.py` using Python standard library modules only: verifies PNG signatures, chunk CRCs, IHDR/IDAT/IEND framing, and bounded `tEXt`/`zTXt`/`iTXt` embedded XML; SVG root, positive dimensions, and `content` attribute; PDF `%PDF-`, `startxref`, and `%%EOF`; and XML `<mxfile>` / `<mxGraphModel>` structure (including plaintext `<root>` checks when `uncompressed=True`). Embedded diagram payloads inside PDF files are not parsed without third-party libraries.
- Paired `examples/editorial-light.drawio` and `examples/editorial-dark.drawio` examples (plus rendered PNGs) in `examples/build_examples.py` and live Draw.io Desktop export smoke tests covering both editorial presets.
- Optional `label_bg` parameter on `DiagramPage.edge()` and `adaptive_colors` preset support emitting `adaptiveColors="none"` on `<mxGraphModel>`.

### Changed
- Made `DiagramPage` primitives (`text()`, `edge_label()`, `edge()`, `legend()`, `card()`, and `box()` fallback) inherit theme colors and background from the active preset while preserving backwards compatibility for existing presets and explicit `edge_label(bg=None)` transparency.
- Changed `DiagramPage(explicit_bg_rect=...)` default from `False` to `None` so presets can opt in (`editorial-light` and `editorial-dark` enable a non-interactive `pointerEvents=0;deletable=0;editable=0` background rectangle by default).
- Made multi-file `export_drawio()` runs transactional: all sibling temp files are exported and structurally verified before committing `os.replace`, so a broken artifact or dropped `--embed-diagram` payload never overwrites previously valid outputs.

## [1.0.1] - 2026-12-04

### Added
- Square 1024 by 1024 px plugin icon in `.claude-plugin/icon.png` and marketplace `metadata.description` in `.claude-plugin/marketplace.json` so `claude plugin validate` passes with zero warnings.
- `## Use this skill when` and `## Limitations` sections plus `metadata.repository` in `skills/drawio-diagrams/SKILL.md`.
- Bundled `skills/drawio-diagrams/LICENSE` so standalone skill installs preserve the MIT license notice.
- `## Example prompts` and `## Data handling and security` sections in `README.md` documenting offline execution, local file access, and macOS Launch Services process scoping.
- CI checks in `.github/workflows/ci.yml` for version parity across all five metadata files, `.claude-plugin/icon.png` PNG dimensions and size, and `skills/drawio-diagrams/LICENSE` parity.

### Changed
- Rewrote prose across `README.md`, `CHANGELOG.md`, `SKILL.md`, `references/`, script docstrings, and `examples/build_examples.py` to remove filler, em dashes, and marketing adjectives, and rebuilt all three example `.drawio` and `.png` files.
- Constructed test credential fixtures in `tests/test_validate_drawio.py` by string concatenation to avoid false hits in repository secret scanners.

## [1.0.0] - 2026-12-04

This is the first stable release of the `drawio-diagrams` Agent Skill. Tests pass across Python 3.10 to 3.13 with standard library modules and with Pillow, and macOS Draw.io Desktop exports produce PNG, SVG, PDF, and XML outputs.

### Highlights

- **Agent Skill package in `skills/drawio-diagrams/`.**
  - Includes a `SKILL.md` validated by `skills-ref`, reference guides in `references/presets.md`, `references/xml-and-routing.md`, and `references/checklist.md`, Codex metadata in `agents/openai.yaml`, Claude Code manifests in `.claude-plugin/`, and trigger and behavioral evals in `evals/evals.json`.
  - Resolves scripts relative to `<SKILL_DIR>` for global installs via `npx skills add websanya/drawio-diagrams -g` or `/plugin install`, and provides the `run_build_cli` helper.
- **Standard-library XML builder in `scripts/drawio_kit.py`.**
  - Writes uncompressed UTF-8 native Electron XML with `host="Electron"`, `compressed="false"`, and random 20-character diagram and cell ID prefixes for Draw.io Desktop and Confluence editing.
  - Orders cells in four layers from zones to legend frames, edges, nodes, and labels. Includes the `pastel-technical`, `architecture-classic`, and `slide-clean` presets, deep-merged local overrides, Pillow TTF metrics with Cyrillic and Montserrat fallback scaling, and `run_build_cli` flags including `--build-only`, `--export-only`, `--pages`, `--embed-diagram`, `--no-embed-diagram`, and `--check-no-yo`.
- **Static diagram linter in `scripts/validate_drawio.py`.**
  - Checks XML structure, native IDs, edge endpoints, numeric geometry, canvas bounds, sibling node overlaps excluding `relative="1"` ports and containers, HTML text fit with additive mxGraph padding, embedded data-URI images including broken `;base64,` prefixes, Russian `--check-no-yo` rules, and secret patterns without flagging auth architecture labels.
- **Cross-platform CLI exporter in `scripts/drawio_export.py`.**
  - Wraps macOS Launch Services via `open -a ... -W` with `kqueue` `NOTE_EXITSTATUS` tracking and timed-out process cleanup to avoid `electron/electron#52815`.
  - Wraps headless Linux runs including `DRAWIO_BIN` in `xvfb-run -a`, locates `draw.io.exe` on Windows, supports `--embed-diagram` on PNG, SVG, and PDF, supports `--crop` on PDF, exports multi-page XML in one call, and replaces output files through temporary sibling files.
- **Examples and CI.**
  - Adds three reproducible example diagrams in `examples/` (`event-pipeline`, `architecture-dfd`, and `slide-workflow`) with `.drawio` sources and rendered `.png` files.
  - Adds 25 unit tests in `tests/` and a GitHub Actions matrix across Python `3.10`, `3.12`, and `3.13`, running standard-library tests, Pillow tests, `ruff`, `skills-ref`, and metadata checks.
