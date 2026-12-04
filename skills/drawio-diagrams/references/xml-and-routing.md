# Native XML, Orthogonal Routing, and Layering Rules

## 1. Native Desktop-Compatible XML

To ensure generated `.drawio` files open identically in Desktop draw.io, web
diagrams.net, and Confluence draw.io macros without synthetic generator artifacts:

- Root element: `<mxfile host="Electron" compressed="false">`
- Diagram ID: random 20-character URL-safe string (`[A-Za-z0-9_-]{20}`), not `"page-1"`.
- Cell IDs: one random 20-character prefix per diagram (`<prefix>-1`, `<prefix>-2`, ...)
  matching desktop draw.io's native ID pattern (`0` and `1` remain standard root/layer
  cells).
- Uncompressed plain XML (`compressed="false"`): keeps git diffs readable, allows
  `validate_drawio.py` to inspect geometry, and avoids base64/deflate corruption.
- For Confluence uploads where native macro metadata matters, run a final pass through
  `python3 "<SKILL_DIR>/scripts/drawio_export.py" --formats xml --uncompressed --output published.drawio <input.drawio>`
  so draw.io itself writes the canonical XML header.

## 2. Strict 4-Layer Z-Order

In draw.io XML, later `<mxCell>` elements paint on top of earlier ones. Always append
cells in this exact order:

1. **Background & zones:** Optional full-canvas background rect, then dashed zone
   containers (with empty `value=""` so lines crossing the top edge never strike
   through the zone title).
2. **Edges (connectors):** All arrows and lifelines.
3. **Nodes:** Boxes, cylinders, bus bars, alt-frame headers.
4. **Labels & zone titles:** Standalone edge labels (opaque white fill) and zone
   titles (opaque fill matching the zone's `fillColor`, centered at `y + 6`).

## 3. Orthogonal Routing Without Crossings

- Style baseline:
  `edgeStyle=orthogonalEdgeStyle;rounded=1;arcSize=12;html=1;endArrow=block;endFill=1;strokeWidth=2;labelBackgroundColor=#FFFFFF;`
- Always pin ports explicitly when multiple edges leave or enter a box:
  `exitX=...;exitY=...;exitPerimeter=0;entryX=...;entryY=...;entryPerimeter=0;`
- Supply explicit intermediate waypoints `<Array as="points">` whenever a route turns
  in a corridor between zones or loops around nodes. Never leave complex multi-bend
  routes to draw.io's automatic router.

### Parallel Fan-Out Turn Ordering (Zero Crossings)

When one box connects to multiple stacked targets on the right (top-to-bottom:
`T1`, `T2`, `T3`) via a shared vertical corridor between `x_left` and `x_right`:

- Space exit ports vertically in the same order as targets (`y1 < y2 < y3`).
- Give the **lowest/nearest-turn** branch the **leftmost** turn `x` coordinate and
  step right as targets move upward (or reverse consistently when branching upward):
  ```text
  Source ─(y1)───────────────────────┐──▶ T1 (top)
         ─(y2)─────────────────┐     │
         ─(y3)───────────┐     └────────▶ T2 (mid)
                         └──────────────▶ T3 (bottom)
  ```
- Keep at least `10–14px` spacing between parallel vertical or horizontal segments.

### Bus Bars for Brokers & Shared Backbones

For Kafka, event buses, or shared gateways connected to 4+ systems:
- Draw the broker as an elongated vertical (or horizontal) rectangle (`comp` role).
- Connect each downstream/upstream system with a short, straight horizontal (or
  vertical) edge directly to the matching `y` center (`CY(target)`) on the bus.
- Never route 6 overlapping diagonal or stepped lines into a tiny square box.

## 4. Arrow Direction & Line-Style Semantics

Be explicit and consistent across the entire diagram:

- **Write / action call (`POST`, publish, command):** Arrow points from caller to
  target (`source → target`).
- **Read-only fetch (`GET`, `OData`, pull):** Arrow points from **data source to
  consumer** (direction of data flow) on DFDs; clarify in the legend ("Arrow shows
  where data is written or an action is invoked; for read-only calls, data flows from
  source to consumer").
- **Bidirectional exchange (DB read/write, request/response sync):** Use
  `startArrow=block;startFill=1;endArrow=block;endFill=1`.
- **Dashed line (`dashed=1;dashPattern=6 4`):** Use for loop-back return paths,
  sequence replies (`endArrow=open`), object-store/secondary APIs, or unconfirmed
  hypotheses. Never mix dashed and solid randomly.
- **Decision / branching:** Use an explicit fork from a shared decision/goal node
  rather than daisy-chaining alternatives.

## 5. Sequence Diagrams That Stay Readable

- Split long flows (> 15–20 steps or > 6–8 unrelated phases) into separate pages or
  files per scenario so top actors do not float over empty vertical whitespace.
- Compute actor column spacing dynamically from the widest message label spanning
  each interval `[a, b]` plus `30px` horizontal margin.
- Render `alt` / `else` frames behind arrows (`fillColor=none`) with a compact header
  tab (`alt: <condition>`), and put backend processing rules in right-hand note boxes
  anchored next to the relevant lifeline.

## 6. Text Wrapping and Sizing

- Estimate every line's width against the real TTF font (Pillow `ImageFont.truetype`
  when available; `drawio_kit.measure_text()` fallback otherwise).
- Leave at least `2 × spacing + 8px` horizontal slack inside boxes and `line_height`
  `1.2–1.25` vertically.
- For Cyrillic text, add 15–20% slack when relying on heuristic sizing because bold
  Cyrillic letters (`Ш`, `Щ`, `Ж`, `Ю`, `Д`, `Ф`) are wider than Latin averages.
- Prefer explicit `<br>` line breaks over unpredictable auto-wrapping so headings
  and edge labels break at natural phrase boundaries.
