# Pre-Delivery Visual & Semantic Checklist

Run `python3 "<SKILL_DIR>/scripts/validate_drawio.py" --strict-warnings <file.drawio>`
first, export via `<SKILL_DIR>/scripts/drawio_export.py`, then inspect **every rendered
PNG/PDF visually** against this checklist before handing off.

## 1. Structural & Native Compatibility
- [ ] `validate_drawio.py` exits `0` with zero errors.
- [ ] File is uncompressed UTF-8 XML (`compressed="false"`), `host="Electron"`, with
      random 20-char diagram and cell ID prefixes.
- [ ] Editable `.drawio` is saved beside exported PNG/SVG/PDF.
- [ ] Generator script supports `--export-only` so future manual edits in desktop
      draw.io are never overwritten.
- [ ] Embedded images (if any) are data URIs; zero broken external paths.

## 2. Routing & Geometry
- [ ] Zero unintended edge crossings; parallel branches step cleanly in corridors.
- [ ] All connectors are orthogonal (`rounded=1`) with pinned exit/entry ports.
- [ ] Arrowheads match real data/control flow direction (writes, read-only pulls,
      bidirectional exchanges, dashed returns/replies).
- [ ] Sibling cards share consistent width/height rhythm, padding, and alignment.
- [ ] Canvas margins feel balanced on all four sides; nothing touches the frame edge.

## 3. Typography & Legibility
- [ ] Zero clipped, truncated, or overflowing text inside any box, cylinder, or tab.
- [ ] Zero labels colliding with lines or borders; edge labels sit on clean straight
      segments with white backing; zone titles sit above all edges on zone fill.
- [ ] Hierarchy is clear at actual viewing scale (page title > card title > body >
      edge label).
- [ ] For Russian diagrams: zero `ё`/`Ё` characters (only `е`/`Е`), natural Russian
      phrasing without AI filler or raw jargon where humans read it.

## 4. Cleanliness & Security
- [ ] One color = one meaning across all pages; legend present when multiple line or
      node categories appear; readable in grayscale.
- [ ] No decorative emojis, fake status badges, gradients, drop shadows (`shadow=0`),
      obvious captions, or "Updated / changelog" banners.
- [ ] Zero passwords, tokens, private keys, or internal secrets in `.drawio` or exports.
- [ ] Parent docs (Markdown / PDF / PPTX) updated and rebuilt if embedded diagrams
      changed.
