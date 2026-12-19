# Changelog

All notable changes to `drawio-diagrams` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.2] - 2026-12-19

### Fixed
- **WCAG 1.4.11 non-text contrast across all built-in presets (`drawio_kit.py`):** darkened card, zone, legend, and loop strokes in `pastel-technical`, `architecture-classic`, and `slide-clean` so every built-in preset meets >= 3.0:1 non-text contrast (and upgraded `pastel-technical` amber accents to AAA `#854D0E`).
- **Dark-theme XML fallback and tinted-zone edge backdrops (`drawio_kit.py`):** emitted explicit `fontColor` on HTML `card()` styles so dark themes never fall back to `#000000`, and made `edge()` / `edge_label()` automatically inherit the fill color of the innermost tinted `zone()` behind the label to prevent light/white backdrop patches.
- **Notation builders (`notations/{c4,sequence,er}.py`):**
  - `C4Diagram`: rendered `database=True` cylinders with unified bold-accent HTML card typography and lid clearance, and added optional `elements=[...]` color swatches to `C4Diagram.legend()`.
  - `SequenceDiagram`: implemented mutually exclusive activation-bar lifecycles across `alt`/`else` branches (closing and restoring entry-active bars per operand so bars never leak across branches), high-contrast activation bars and frame borders, framed UML `[guard]` badges on `else` dividers, classic dog-ear note shapes (`shape=note`), and equalized column rhythm.
  - `ERDiagram`: added `FK/UQ` combined badges, aligned 3-column borderless HTML tables inside entity boxes, `ERDiagram.legend()` + `build_from_tables(..., include_legend=True)`, and tighter default `label_padding=(2, 5)` + `gap_x=140` so labels never clip Crow's Foot rings.
- **Validator contrast & layout guardrails (`validate_drawio.py`):** added `DARK_FALLBACK_FONT_COLOR` warning for dark vertices with low-contrast style `fontColor`, `LABEL_ON_ZONE_BORDER` warning for edge labels overlapping dashed zone borders, and opt-in `--check-contrast` (`check_contrast=True`) checking WCAG 1.4.11 (`>= 3.0:1`) non-text stroke contrast against enclosing zone fills or page background (`LOW_NONTEXT_CONTRAST`).
- **Architectural and visual overhaul of all 8 examples (`examples/build_examples.py`):**
  - `c4-containers`: added `Message Broker [Container: RabbitMQ]`, bidirectional `Payment PSP` webhooks, full element+edge C4 Legend, and generous edge label spacing.
  - `order-sequence`: ordered `Orders DB` before `Payment PSP`, added `UPSERT` idempotency check, split `[authorized]` (`201`), `[declined]` (`402`), and `[PSP timeout]` (self-call `timeout after 5s` -> `202 Accepted (Retry-After)` with dog-ear note), and added DB activation + `committed` replies.
  - `commerce-er`: updated DDL to realistic e-commerce (`payments` `1:0..*` with `idempotency_key`, `status`, `currency`; `order_items.unit_price_cents`) with `ER Legend` filling the bottom-right grid slot.
  - `architecture-dfd`: fixed `Audit Archive` flow direction (`Kafka Bus -> Audit Archive`), separated `Internal platform` and `External systems` trust zones, made `OTP verify / claims` bidirectional, and removed zone-border label overlaps.
  - `event-pipeline` / `editorial-light` / `editorial-dark`: replaced dual-write with transactional outbox (`PostgreSQL + outbox` -> `Event broker & workers`) and routed OTLP telemetry from `API gateway` and `Ingestion service` via clean outer corridors.
  - `slide-workflow`: numbered steps `1..5`, widened inter-card arrow shafts (`42px`), tightened vertical margins (`1120x380`), and clarified loop exit/repeat wording.
  - Enabled `--embed-diagram` on all 8 exported PNG examples and refreshed all `site/assets/*.webp` gallery previews.

## [1.2.1] - 2026-12-19

### Fixed
- Hardened `scripts/ddl_to_drawio.py` SQL DDL parsing against real-world PostgreSQL and MySQL edge cases: masked quoted literals (`'...'`, `E'...'`, `$$...$$`) before scanning `REFERENCES`, `PRIMARY KEY`, `NOT NULL`, `UNIQUE`, and parentheses so string defaults cannot create phantom keys or foreign keys; prevented composite `UNIQUE (a, b)` constraints from marking individual columns unique (fixing `0..1` vs `0..*` Crow's Foot cardinality on join and multi-tenant tables); added nested `/* /* */ */` block comments, `#` single-line comments, multi-clause `ALTER TABLE ... ADD ..., ADD ...`, `ALTER TABLE IF EXISTS`, schema-qualified types, quoted identifiers with spaces, and case-insensitive unquoted table lookup; stopped dropping columns named `key`, `index`, `primary`, or `unique` and stopped creating phantom tables from `CREATE TABLE ... AS SELECT`, `EXCLUDE USING`, or `LIKE`.
- Fixed `C4Diagram.rel(..., kind="dash")` and `SequenceDiagram.message(..., kind="dash")` silently overriding the preset's dashed line style with `dashed=False`.
- Fixed `SequenceDiagram` layout and code hygiene: removed duplicate `_render_items` definition, placed activation bars on the `nodes` layer above vertical dashed lifelines (with activation-bar awareness in `validate_drawio.py`), increased vertical clearance under `alt`/`else` frame badges and above multi-line first messages, and aligned self-call deactivation bar endings.
- Hardened `validate_drawio.py` routing and notation checks: replaced 9-point sampling in `_dist_rect_to_segment` with exact analytical segment-to-rectangle distance, restricted `is_lifeline` and legend sample detection to genuine unanchored lines so real edges inside solid zones or frames are not skipped, excluded page headers, zone titles, and framed badges from edge-label matching, and scoped the `EDGE_THROUGH_NODE` 3 px endpoint guard strictly to unattached ends.
- Fixed `ERDiagram._route()` multi-row spans (`|r1 - r2| >= 2`) routing through intermediate rows by adding an outer right-perimeter corridor, raised `KeyError` on unknown relation tables, and eliminated duplicate `startSize`/`endSize`/`strokeColor` style keys in `drawio_kit.py`.
- Synced stale `v1.1.x` wording in `site/llms.txt`, `README.md`, and `SKILL.md`, restored `examples/event-pipeline.drawio` in the site gallery (`site/index.md` and `site/ru/index.md`), and restored validator flag documentation in the EN/RU site cards.

## [1.2.0] - 2026-12-19

> **Upgrade note.** Geometric routing warnings (`EDGE_CROSSING`, `EDGE_THROUGH_NODE`, `Z_ORDER_VIOLATION`) are enabled by default in `validate_drawio.py`. Pipelines that run `--strict-warnings` on hand-edited legacy `.drawio` files can pass `--no-routing-checks`; `run_build_cli --export-only` automatically relaxes `Z_ORDER_VIOLATION` for Draw.io Desktop edits.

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
