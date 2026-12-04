# Style Presets & Custom Overrides

Three sanitized, battle-tested presets are built into `scripts/drawio_kit.py`.
Pick one per deliverable and keep one color = one meaning across all pages.

## 1. `pastel-technical` (Default)

Best for technical guides, observability docs, runbooks, system overviews, and
standalone 16:9 explainers.

- **Font:** `Arial` (sans-serif fallback if unavailable on Linux).
- **Canvas:**
  - Vertical documentation page: `800px` wide (height fitted to content), white
    `#FFFFFF` background, `grid="1"`, `gridSize="10"`, `--border 15`.
  - Wide horizontal map: `1320px` wide (height fitted to content), `#FFFFFF`.
  - Standalone 16:9 slide: `1600×900`, `#F3F6FC` background, dark navy hero cards
    `#162E53`, blue accent `#4A70D1`.
- **Box style:** `rounded=1;arcSize=12;html=1;whiteSpace=wrap;overflow=hidden;strokeWidth=1.4;align=left;verticalAlign=middle;spacing=16;shadow=0;`
- **Typography:** Eyebrow `12px` bold `#64748B`, page title `28px` bold `#12213A`,
  subtitle `16px` `#56657B`, card title `20–22px` bold (accent), body `16–18px`
  `#12213A`, edge label `14–16px` `#56657B`.
- **Semantic palette:**

| Role | Fill | Stroke | Accent / Heading | Suggested meaning |
|---|---|---|---|---|
| `blue` | `#EFF6FF` | `#93B4ED` | `#1D4ED8` | Primary services, core apps, main flow |
| `teal` | `#ECFDF5` | `#82C7B4` | `#0F766E` | Healthy path, gateways, storage, verified state |
| `purple` | `#F5F3FF` | `#BAA5EC` | `#6D28D9` | Clients, UI surfaces, control plane |
| `amber` | `#FFFBEB` | `#E9C879` | `#A16207` | Alerts, queues, external boundaries, edge cases |
| `slate` | `#F1F5F9` | `#CBD5E1` | `#334155` | Neutral components, infra, notes |

- **Default export:** `--formats png,svg --scale 2 --border 15` (SVG with
  `--embed-diagram --embed-svg-fonts false`).

---

## 2. `architecture-classic`

Best for client HLD/DFD, UML sequence diagrams, Confluence wiki attachments, and
formal system-integration specs.

- **Font:** `Arial`.
- **Canvas:** Free canvas (`page="0"`, `grid="0"`, `shadow="0"`), white `#FFFFFF`.
- **Shapes:** Rounded boxes (`arcSize=6;absoluteArcSize=1`), cylinders
  (`shape=cylinder3;boundedLbl=1;size=9`) for databases/object storage, dashed
  grouping zones (`dashed=1;dashPattern=4 4`), elongated bus bars for message brokers.
- **Semantic palette:**

| Role | Fill | Stroke | Font | Meaning |
|---|---|---|---|---|
| `user` | `#91B601` | `#6E8A00` | `#1A1A1A` | End user, mobile/web client |
| `core` | `#1F4E78` | `#16395A` | `#FFFFFF` | Primary backend / core system (bold) |
| `comp` | `#2F5F8C` | `#1F4E78` | `#FFFFFF` | Internal service, broker/bus |
| `db` | `#2F5F8C` | `#1F4E78` | `#FFFFFF` | Database, keystore, object storage (`cylinder3`) |
| `ext` | `#F2F2F2` | `#7F7F7F` | `#262626` | External / third-party system |
| `note` | `#FFFFFF` | `#1F4E78` | `#1F4E78` | Processing rule, guard, step note (left-aligned) |
| `highlight` | `#D9E7F3` | `#1F4E78` | `#1F4E78` | Alt-frame tab, callout tag |
| `zone` | `#F7F9FB` | `#8EA9C1` | `#1F4E78` | Service boundary (dashed) |
| `zone-green` | `#F6FAEC` | `#91B601` | `#4D6100` | Client device / trust boundary (dashed) |
| `zone-grey` | `#FAFAFA` | `#A6A6A6` | `#404040` | Corporate / external / internet zone (dashed) |

- **Edges:** `flow` (`#4F6272`, solid), `dash` (`#4F6272`, `6 4` dashed for replies /
  object-store / optional paths), `accent` (`#6E8A00`, solid for event bus / Kafka).
- **Default export:** `--formats png --scale 2 --border 10` (or `-s 1 -b 10` + XML
  re-save `--formats xml --uncompressed` for Confluence).

---

## 3. `slide-clean`

Best for conference talks and slide-embedded diagrams (PPTX / Keynote / Google Slides).

- **Font:** `Montserrat` (falls back cleanly to `Arial` if not installed).
- **Canvas:** `1120×440` (fits inside a 16:9 slide body while leaving slide title,
  slide number, and conference chrome inside the deck itself), `grid="1"`, `gridSize="4"`,
  explicit white `#FFFFFF` background cell.
- **Typography:** Large stage-readable sizes (`20–44px`), `line-height: 1.2`,
  `strokeWidth=2`, `shadow=0`.
- **Semantic palette:**

| Role | Fill | Stroke | Font | Meaning |
|---|---|---|---|---|
| `accent` | `#F3F9EA` | `#78BE21` | `#111111` | Highlighted stage, outcome, key block |
| `card` | `#FFFFFF` | `#CFCFCF` | `#111111` | Standard step or option |
| `muted` | `#FAFAFA` | `#CFCFCF` | `#111111` | Context / header / secondary row |
| `plain` | `none` | `none` | `#111111` / `#444444` | Clean annotations and callouts |

- **Edges:** `strokeWidth=2.5`, `#444444` for primary steps, `#78BE21` for decision
  branches or feedback loops (`dashed=1;dashPattern=6 4`).
- **Default export:** `--formats png --scale 3 --border 0 --embed-diagram`.

---

## Local Brand Overrides (Private / Team Palettes)

Never hardcode private client or corporate brand palettes into the public skill.
Instead, store local overrides outside git at:

```text
~/.config/drawio-diagrams/presets.json
```

or pass `--presets-file /path/to/brand-presets.json` to your build script.
Format:

```json
{
  "my-brand": {
    "font": "Montserrat",
    "background": "#FFFFFF",
    "roles": {
      "primary": {"fill": "#F3F9EA", "stroke": "#78BE21", "font": "#111111"}
    },
    "edges": {
      "primary": {"stroke": "#444444", "font": "#444444"}
    }
  }
}
```
