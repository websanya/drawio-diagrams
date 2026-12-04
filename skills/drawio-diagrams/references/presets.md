# Style Presets & Custom Overrides

Three sanitized, battle-tested presets are built into `<SKILL_DIR>/scripts/drawio_kit.py`.
Pick one per deliverable and keep one color = one meaning across all pages.

## 1. `pastel-technical` (Default)

Best for technical guides, observability docs, runbooks, system overviews, and
architecture explainers.

- **Font:** `Arial` (sans-serif fallback if unavailable on Linux).
- **Canvas:**
  - Vertical documentation page: `800px` wide (height fitted to content), white
    `#FFFFFF` background, `page=True`, `grid=True`, `grid_size=10`, `--border 15`.
  - Wide horizontal map: `1320px` wide (height fitted to content), `#FFFFFF`.
  - For standalone 16:9 dark-hero explainers (`1600×900`, e.g., `#F3F6FC` canvas with
    navy accent cards), define a custom override in `presets.json` below.
- **`card()` defaults:** `rounded=1;arcSize=12;absoluteArcSize=1;html=1;whiteSpace=wrap;overflow=hidden;strokeWidth=1.4;align=left;verticalAlign=middle;spacing=16;shadow=0;`
- **Typography defaults in `drawio_kit.py`:** `header()` eyebrow `12px` bold `#64748B`,
  page title `26px` bold `#12213A`, subtitle `15px` `#56657B`; `card()` title `19px`
  bold (accent), body `15px` `#12213A`; `edge()` / `edge_label()` `12px` (bump to
  `14–16px` on wide/slide canvases).
- **Semantic palette (`roles`):**

| Role | Fill | Stroke | Accent / Heading | Suggested meaning |
|---|---|---|---|---|
| `blue` | `#EFF6FF` | `#93B4ED` | `#1D4ED8` | Primary services, core apps, main flow |
| `teal` | `#ECFDF5` | `#82C7B4` | `#0F766E` | Healthy path, gateways, storage, verified state |
| `purple` | `#F5F3FF` | `#BAA5EC` | `#6D28D9` | Clients, UI surfaces, control plane |
| `amber` | `#FFFBEB` | `#E9C879` | `#A16207` | Alerts, queues, external boundaries, edge cases |
| `slate` | `#F1F5F9` | `#CBD5E1` | `#334155` | Neutral components, infra, notes |
| `zone` | `#F8FAFC` | `#CBD5E1` | `#334155` | Dashed grouping boundary (`dashed: true`) |

- **Edges (`edges`):** `flow` (`#64748B`), `blue` (`#2563EB`), `teal` (`#0F766E`),
  `purple` (`#7C3AED`), `amber` (`#B45309`), `dash` (`#64748B`, dashed `6 4`).
- **Recommended export:** `--formats png,svg --scale 2 --border 15 --embed-diagram`
  (SVG uses `--embed-svg-fonts false` by default).

---

## 2. `architecture-classic`

Best for client HLD/DFD, UML sequence diagrams, Confluence wiki attachments, and
formal system-integration specs.

- **Font:** `Arial`.
- **Canvas:** White `#FFFFFF`, `grid=False`, `shadow=0`. `DiagramPage` defaults to
  `page=True` for bounded canvas assertions (`check_bounds=True`); pass `page=False`
  if you want an unbounded free canvas.
- **Shapes:** `box()` rounded rectangles (`radius=8`, `absoluteArcSize=1`; pass
  `radius=6` for tighter corners), cylinders (`shape=cylinder3;boundedLbl=1;size=9`)
  for databases/object storage, dashed `zone()` containers (`dashed=1;dashPattern=4 4`),
  elongated `bus()` bars for message brokers.
- **Semantic palette (`roles`):**

| Role | Fill | Stroke | Font | Default size / shape | Meaning |
|---|---|---|---|---|---|
| `user` | `#91B601` | `#6E8A00` | `#1A1A1A` | `13px`, rect | End user, mobile/web client |
| `core` | `#1F4E78` | `#16395A` | `#FFFFFF` | `14px` bold, rect | Primary backend / core system |
| `comp` | `#2F5F8C` | `#1F4E78` | `#FFFFFF` | `13px`, rect | Internal service, broker/bus |
| `db` | `#2F5F8C` | `#1F4E78` | `#FFFFFF` | `13px`, `cylinder` | Database, keystore, object storage |
| `ext` | `#F2F2F2` | `#7F7F7F` | `#262626` | `13px`, rect | External / third-party system |
| `note` | `#FFFFFF` | `#1F4E78` | `#1F4E78` | `12px`, left-aligned | Processing rule, guard, step note |
| `highlight` | `#D9E7F3` | `#1F4E78` | `#1F4E78` | `13px`, rect | Alt-frame tab, callout tag |
| `zone` | `#F7F9FB` | `#8EA9C1` | `#1F4E78` | `14px`, dashed | Service boundary |
| `zone-green` | `#F6FAEC` | `#91B601` | `#4D6100` | `14px`, dashed | Client device / trust boundary |
| `zone-grey` | `#FAFAFA` | `#A6A6A6` | `#404040` | `14px`, dashed | Corporate / external / internet zone |

- **Edges (`edges`):** `flow` (`#4F6272`, solid), `dash` (`#4F6272`, `6 4` dashed for
  replies / object-store / optional paths), `accent` (`#6E8A00`, solid for event bus / Kafka).
- **Recommended export:** `--formats png --scale 2 --border 10` (plus
  `--formats xml --uncompressed --output published.drawio` for Confluence uploads).

---

## 3. `slide-clean`

Best for conference talks and slide-embedded diagrams (PPTX / Keynote / Google Slides).

- **Font:** `Montserrat` (falls back to `Arial` with calibrated `1.08×` width scaling
  if `Montserrat` TTF is not installed locally).
- **Canvas:** `1120×440` (fits inside a 16:9 slide body while leaving slide title,
  slide number, and conference chrome inside the deck itself), `grid=True`, `grid_size=4`,
  `explicit_bg_rect=True` (`#FFFFFF`).
- **Typography:** Large stage-readable sizes (`20–24px` default in roles; pass explicit
  `stroke_width=2.0` on `box()` and `stroke_width=2.5` on `edge()` for stage clarity),
  `shadow=0`.
- **Semantic palette (`roles`):**

| Role | Fill | Stroke | Font | Meaning |
|---|---|---|---|---|
| `accent` | `#F3F9EA` | `#78BE21` | `#111111` | Highlighted stage, outcome, key block |
| `card` | `#FFFFFF` | `#CFCFCF` | `#111111` | Standard step or option |
| `muted` | `#FAFAFA` | `#CFCFCF` | `#111111` | Context / header / secondary row |
| `plain` | `none` | `none` | `#111111` | Clean annotations and callouts |
| `zone` | `#FAFAFA` | `#CFCFCF` | `#444444` | Dashed grouping frame (`20px`) |

- **Edges (`edges`):** `flow` (`#444444`, solid), `accent` (`#78BE21`, solid),
  `dash` (`#78BE21`, dashed `6 4` for feedback loops or optional branches).
- **Recommended export:** `--formats png --scale 3 --border 0 --embed-diagram`.

---

## Local Brand Overrides (Private / Team Palettes)

Never hardcode private client or corporate brand palettes into the public skill.
Instead, store local overrides outside git at:

```text
~/.config/drawio-diagrams/presets.json
```

or pass `--presets-file /path/to/brand-presets.json` to your build script.
Partial overrides on built-in presets are deep-merged so sibling roles stay intact.
Set `DRAWIO_IGNORE_USER_PRESETS=1` (or `include_user_config=False`) when you need
hermetic builds isolated from `~/.config/drawio-diagrams/presets.json`.

Supported JSON schema:

```json
{
  "my-brand": {
    "font": "Montserrat",
    "background": "#FFFFFF",
    "title_color": "#111111",
    "subtitle_color": "#444444",
    "eyebrow_color": "#64748B",
    "grid": true,
    "grid_size": 10,
    "roles": {
      "primary": {
        "fill": "#F3F9EA",
        "stroke": "#78BE21",
        "accent": "#4D7C0F",
        "font": "#111111",
        "font_size": 14,
        "bold": false,
        "align": "center",
        "shape": "rect",
        "dashed": false
      }
    },
    "edges": {
      "flow": {"stroke": "#444444", "font": "#444444", "dashed": false}
    }
  }
}
```
