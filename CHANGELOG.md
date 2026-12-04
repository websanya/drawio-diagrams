# Changelog

All notable changes to `drawio-diagrams` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-04

First stable release of the `drawio-diagrams` Agent Skill, verified across Python 3.10–3.13 (stdlib-only and with Pillow) and live macOS Draw.io Desktop CLI exports (`PNG`, `SVG`, `PDF`, `XML`).

### Highlights

- **Cross-agent Agent Skill package (`skills/drawio-diagrams/`):**
  - Spec-compliant `SKILL.md` (verified with `skills-ref`), progressive-disclosure references (`references/presets.md`, `references/xml-and-routing.md`, `references/checklist.md`), Codex metadata (`agents/openai.yaml`), Claude Code plugin/marketplace manifests (`.claude-plugin/`), and trigger + behavioral evals (`evals/evals.json`).
  - Portable `<SKILL_DIR>` path resolution for global installs (`npx skills add websanya/drawio-diagrams -g` and `/plugin install`) and complete `run_build_cli` scaffolding.
- **Native editable XML builder (`scripts/drawio_kit.py`, stdlib-only):**
  - Always emits uncompressed UTF-8 native Electron XML (`host="Electron"`, `compressed="false"`) with random 20-character diagram IDs and cell ID prefixes (`<rand20>-<n>`) for seamless desktop draw.io and Confluence editing.
  - Strict 4-layer z-order (`zones → legend frames → edges → nodes → labels & zone titles`), 3 sanitized built-in presets (`pastel-technical`, `architecture-classic`, `slide-clean`), deep-merged local/project overrides (`~/.config/drawio-diagrams/presets.json` or `--presets-file`), Pillow TTF metrics with calibrated stdlib + Cyrillic + `Montserrat → Arial` fallback scaling, and `run_build_cli` with `--build-only`, `--export-only`, `--pages`, `--embed-diagram`/`--no-embed-diagram`, and `--check-no-yo`.
- **Static XML, geometry, typography & secret linter (`scripts/validate_drawio.py`):**
  - Validates XML structure, native IDs, edge endpoints, numeric geometry, canvas bounds, sibling node overlaps (ignoring `relative="1"` child ports and `container=1`/`swimlane=1` frames), HTML `<font>`/`<b>`/`<i>` text fit with additive mxGraph padding, embedded data-URI images (including broken `;base64,` detection), Russian `ё`/`Ё` typography (`--check-no-yo`), and accidental secret leaks without false positives on auth architecture labels.
- **Crash-proof cross-platform native CLI exporter (`scripts/drawio_export.py`):**
  - macOS Launch Services (`open -a ... -W`) wrapper with `kqueue` `NOTE_EXITSTATUS` tracking and timed-out process cleanup to avoid `electron/electron#52815`.
  - Automatic headless Linux `xvfb-run -a` wrapping (including `DRAWIO_BIN`), standard Windows `draw.io.exe` auto-detection, unified `--embed-diagram` across PNG/SVG/PDF, `--crop` for PDF, single-shot multi-page XML export, and atomic file replacement via temporary sibling files.
- **Showcase examples & CI:**
  - Three reproducible, visually verified showcase diagrams in `examples/` (`event-pipeline`, `architecture-dfd`, `slide-workflow`) with both `.drawio` sources and rendered `.png` previews.
  - 25 unit tests (`tests/`) and GitHub Actions CI matrix across Python `3.10`, `3.12` (stdlib + Pillow + `ruff` + `skills-ref` + metadata validation), and `3.13`.
