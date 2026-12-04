#!/usr/bin/env python3
"""Static XML, geometry, text-fit, and secret linter for .drawio files.

Stdlib-only (uses drawio_kit.measure_text for Pillow + stdlib fallback metrics).
Exit code 0 if no ERROR issues (or WARNING issues when --strict-warnings is set).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from html import unescape
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from drawio_kit import measure_text

_RANDOM_PREFIX_RE = re.compile(r"^[A-Za-z0-9_-]{12,}-\d+$")
_RANDOM_DIAGRAM_ID_RE = re.compile(r"^[A-Za-z0-9_-]{12,}$")
_SYNTHETIC_CELL_RE = re.compile(r"^(?:n|c|e|node|edge|box|cell|rect)\d+$", re.IGNORECASE)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("GitLab PAT", re.compile(r"\bglpat-[A-Za-z0-9_-]{15,}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Private Key PEM", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Bearer Token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{20,}\b")),
    ("Inline Credential", re.compile(r"(?i)\b(?:password|passwd|api[_-]?key|secret)\s*[:=]\s*['\"]?[^\s'\"<>]{6,}")),
)


@dataclass(frozen=True)
class Issue:
    severity: str  # "ERROR" or "WARNING"
    code: str
    diagram: str
    cell_id: str | None
    message: str

    def format(self) -> str:
        loc = f"{self.diagram}/{self.cell_id}" if self.cell_id else self.diagram
        return f"[{self.severity}] {self.code} ({loc}): {self.message}"


def _parse_style(style: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in style.split(";"):
        token = token.strip()
        if not token:
            continue
        if "=" in token:
            k, v = token.split("=", 1)
            out[k.strip()] = v.strip()
        else:
            out[token] = "1"
    return out


def _extract_text_segments(
    raw_value: str, base_fs: float, base_bold: bool, base_italic: bool
) -> list[tuple[str, float, bool, bool]]:
    """Parse draw.io HTML/plain label into (line_text, font_size, bold, italic) tuples."""
    if not raw_value:
        return []
    # Split blocks on <div...>, </div>, <p...>, </p>, <br>, newlines while tracking inline font-size/bold.
    segments: list[tuple[str, float, bool, bool]] = []
    # Match nested heading divs like <div style="font-size:20px;font-weight:bold...">Heading</div>
    token_re = re.compile(r"(<[^>]+>)", re.IGNORECASE)
    fs_stack = [base_fs]
    bold_stack = [base_bold]
    italic_stack = [base_italic]
    cur_text: list[str] = []
    cur_fs = base_fs
    cur_bold = base_bold
    cur_italic = base_italic

    def flush() -> None:
        text = unescape("".join(cur_text)).strip()
        cur_text.clear()
        if text:
            segments.append((text, cur_fs, cur_bold, cur_italic))

    for part in token_re.split(raw_value):
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            tag_low = part.lower()
            if tag_low.startswith(("<br", "</div", "</p")):
                flush()
                if tag_low.startswith(("</div", "</p")):
                    if len(fs_stack) > 1:
                        fs_stack.pop()
                    if len(bold_stack) > 1:
                        bold_stack.pop()
                    if len(italic_stack) > 1:
                        italic_stack.pop()
                    cur_fs, cur_bold, cur_italic = fs_stack[-1], bold_stack[-1], italic_stack[-1]
            elif tag_low.startswith(("<div", "<p", "<span")):
                if tag_low.startswith(("<div", "<p")):
                    flush()
                fs = fs_stack[-1]
                bold = bold_stack[-1]
                italic = italic_stack[-1]
                m_fs = re.search(r"font-size\s*:\s*(\d+(?:\.\d+)?)\s*px", part, re.IGNORECASE)
                if m_fs:
                    fs = float(m_fs.group(1))
                if re.search(r"font-weight\s*:\s*(?:bold|[6-9]00)", part, re.IGNORECASE):
                    bold = True
                if re.search(r"font-style\s*:\s*italic", part, re.IGNORECASE):
                    italic = True
                if tag_low.startswith(("<div", "<p")):
                    fs_stack.append(fs)
                    bold_stack.append(bold)
                    italic_stack.append(italic)
                cur_fs, cur_bold, cur_italic = fs, bold, italic
            elif tag_low.startswith(("<b", "<strong")):
                cur_bold = True
            elif tag_low.startswith(("</b", "</strong")):
                cur_bold = bold_stack[-1]
            elif tag_low.startswith(("<i", "<em")):
                cur_italic = True
            elif tag_low.startswith(("</i", "</em")):
                cur_italic = italic_stack[-1]
        else:
            for idx, sub in enumerate(part.split("\n")):
                if idx > 0:
                    flush()
                if sub:
                    cur_text.append(sub)
    flush()
    return segments


def _rect_intersects(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float], tol: float = 1.0
) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return (ax + aw - tol > bx) and (bx + bw - tol > ax) and (ay + ah - tol > by) and (by + bh - tol > ay)


def _is_background_or_zone(
    style_map: dict[str, str], rect: tuple[float, float, float, float], page_w: float | None, page_h: float | None
) -> bool:
    if style_map.get("dashed") == "1":
        return True
    if style_map.get("container") == "1" or style_map.get("swimlane") == "1":
        return True
    if style_map.get("selectable") == "0" or style_map.get("movable") == "0":
        return True
    if style_map.get("text") == "1":
        return True
    if page_w and page_h and rect[2] >= page_w * 0.95 and rect[3] >= page_h * 0.95:
        return True
    # Thin horizontal/vertical decorative lines or empty container frames (fill=none or empty value handled separately)
    return rect[2] <= 4 or rect[3] <= 4


def validate_file(path: Path | str, *, check_no_yo: bool = False) -> list[Issue]:
    """Validate a .drawio file and return a list of Issue findings."""
    target = Path(path)
    issues: list[Issue] = []
    if not target.is_file():
        return [Issue("ERROR", "FILE_MISSING", str(target), None, "File does not exist.")]

    raw_text = target.read_text(encoding="utf-8", errors="replace")
    try:
        root = ET.fromstring(raw_text)
    except ET.ParseError as exc:
        return [Issue("ERROR", "XML_INVALID", target.name, None, f"XML parse error: {exc}")]

    if root.tag != "mxfile":
        issues.append(Issue("ERROR", "ROOT_TAG", target.name, None, f"Expected <mxfile>, got <{root.tag}>."))
        return issues

    if root.get("compressed", "").lower() == "true":
        issues.append(Issue("ERROR", "COMPRESSED_XML", target.name, None, 'mxfile must use compressed="false".'))

    diagrams = root.findall("diagram")
    if not diagrams:
        issues.append(Issue("ERROR", "NO_DIAGRAMS", target.name, None, "No <diagram> pages found."))
        return issues

    seen_diag_ids: set[str] = set()
    for d_idx, diagram in enumerate(diagrams, start=1):
        d_name = diagram.get("name") or f"page-{d_idx}"
        if "ё" in d_name or "Ё" in d_name:
            sev = "ERROR" if check_no_yo else "WARNING"
            issues.append(
                Issue(
                    sev,
                    "CYRILLIC_YO",
                    d_name,
                    None,
                    "Diagram tab name contains 'ё'/'Ё' (use 'е'/'Е' per typography rule).",  # noqa: RUF001
                )
            )
        d_id = diagram.get("id") or ""
        if not d_id or d_id in seen_diag_ids:
            issues.append(Issue("ERROR", "DIAGRAM_ID", d_name, None, f"Missing or duplicate diagram id '{d_id}'."))
        else:
            seen_diag_ids.add(d_id)
            if not _RANDOM_DIAGRAM_ID_RE.match(d_id) or ("-" in d_id and len(d_id) < 16):
                issues.append(
                    Issue(
                        "WARNING",
                        "NON_NATIVE_DIAGRAM_ID",
                        d_name,
                        None,
                        f"Diagram id '{d_id}' looks hand-coded; prefer random 20-char native draw.io IDs.",
                    )
                )

        model = diagram.find("mxGraphModel")
        if model is None:
            issues.append(
                Issue(
                    "ERROR",
                    "COMPRESSED_DIAGRAM",
                    d_name,
                    None,
                    "Missing <mxGraphModel>; diagram content appears compressed or empty.",
                )
            )
            continue

        graph_root = model.find("root")
        if graph_root is None:
            issues.append(Issue("ERROR", "MISSING_ROOT", d_name, None, "Missing <root> inside <mxGraphModel>."))
            continue

        page_enabled = model.get("page") == "1"
        page_w = float(model.get("pageWidth")) if page_enabled and model.get("pageWidth") else None
        page_h = float(model.get("pageHeight")) if page_enabled and model.get("pageHeight") else None

        seen_ids: set[str] = set()
        vertex_ids: set[str] = set()
        edges: list[tuple[str, ET.Element]] = []
        solid_nodes: list[tuple[str, str, tuple[float, float, float, float], str]] = []
        synthetic_ids = 0

        # Walk both direct mxCell and UserObject/object wrappers.
        all_items: list[tuple[str, str, ET.Element]] = []
        for elem in graph_root:
            if elem.tag == "mxCell":
                cid = elem.get("id") or ""
                all_items.append((cid, elem.get("value") or "", elem))
            elif elem.tag in ("UserObject", "object"):
                cid = elem.get("id") or ""
                inner = elem.find("mxCell")
                if inner is not None:
                    all_items.append((cid, elem.get("label") or inner.get("value") or "", inner))

        for cid, val, cell in all_items:
            if not cid:
                issues.append(Issue("ERROR", "EMPTY_ID", d_name, None, "Found cell without id attribute."))
                continue
            if cid in seen_ids:
                issues.append(Issue("ERROR", "DUPLICATE_ID", d_name, cid, f"Duplicate cell id '{cid}'."))
            seen_ids.add(cid)

            if cid not in ("0", "1") and _SYNTHETIC_CELL_RE.match(cid):
                synthetic_ids += 1

            # Secret check
            plain_val = unescape(re.sub(r"<[^>]+>", " ", val))
            for secret_name, pat in _SECRET_PATTERNS:
                if pat.search(plain_val):
                    issues.append(
                        Issue("ERROR", "SECRET_DETECTED", d_name, cid, f"Possible {secret_name} in diagram label.")
                    )

            # Russian 'ё' check
            if "ё" in plain_val or "Ё" in plain_val:
                sev = "ERROR" if check_no_yo else "WARNING"
                issues.append(
                    Issue(
                        sev,
                        "CYRILLIC_YO",
                        d_name,
                        cid,
                        "Contains 'ё'/'Ё' (use 'е'/'Е' per typography rule).",  # noqa: RUF001
                    )
                )

            if cell.get("vertex") == "1":
                vertex_ids.add(cid)
                geo = cell.find("mxGeometry")
                if geo is None:
                    continue
                x = float(geo.get("x", "0"))
                y = float(geo.get("y", "0"))
                w = float(geo.get("width", "0"))
                h = float(geo.get("height", "0"))
                parent = cell.get("parent", "1")
                style_map = _parse_style(cell.get("style", ""))

                if (
                    page_enabled
                    and page_w is not None
                    and page_h is not None
                    and parent == "1"
                    and (x < -2 or y < -2 or x + w > page_w + 2 or y + h > page_h + 2)
                ):
                    issues.append(
                        Issue(
                            "ERROR",
                            "OUT_OF_BOUNDS",
                            d_name,
                            cid,
                            f"Vertex ({x:.0f},{y:.0f},{w:.0f}x{h:.0f}) exceeds page {page_w:.0f}x{page_h:.0f}.",
                        )
                    )

                # Track solid non-background, non-zone, non-empty-frame nodes for overlap checking.
                is_empty_frame = (not plain_val.strip()) and style_map.get("fillColor", "") in ("none", "")
                if not _is_background_or_zone(style_map, (x, y, w, h), page_w, page_h) and not is_empty_frame:
                    solid_nodes.append((cid, parent, (x, y, w, h), plain_val.strip()[:30]))

                # Text fit estimation on non-text-only boxes with positive dimensions.
                if plain_val.strip() and w > 0 and h > 0 and style_map.get("text") != "1":
                    font_family = style_map.get("fontFamily")
                    if not font_family:
                        m_ff = re.search(r"font-family\s*:\s*([^;\"'<>]+)", val, re.I)
                        font_family = m_ff.group(1).split(",")[0].strip() if m_ff else "Arial"
                    base_fs = float(style_map.get("fontSize", "12"))
                    font_style = (
                        int(style_map.get("fontStyle", "0")) if style_map.get("fontStyle", "0").isdigit() else 0
                    )
                    base_bold = bool(font_style & 1)
                    base_italic = bool(font_style & 2)
                    spacing = float(style_map.get("spacing", "4"))
                    pad_x = max(
                        spacing, float(style_map.get("spacingLeft", "0")), float(style_map.get("spacingRight", "0"))
                    )
                    pad_y = spacing + (10.0 if "cylinder" in style_map.get("shape", "") else 0.0)
                    segs = _extract_text_segments(val, base_fs, base_bold, base_italic)
                    if segs:
                        avail_w = w - 2 * pad_x
                        avail_h = h - 2 * pad_y
                        max_line_w = max(measure_text(s, fs, font_family, bold=b, italic=it) for s, fs, b, it in segs)
                        total_h = sum(fs * 1.2 for _, fs, _, _ in segs)
                        # Draw.io wraps text unless whiteSpace=nowrap; flag only severe clipping or height overflow.
                        if style_map.get("whiteSpace") == "nowrap" and max_line_w > avail_w + 6:
                            issues.append(
                                Issue(
                                    "WARNING",
                                    "TEXT_WIDTH_OVERFLOW",
                                    d_name,
                                    cid,
                                    f"Nowrap text (~{max_line_w:.0f}px) exceeds box width ({avail_w:.0f}px).",
                                )
                            )
                        est_wrapped_h = 0.0
                        for s, fs, b, it in segs:
                            lw = measure_text(s, fs, font_family, bold=b, italic=it)
                            wraps = max(1, int((lw - 1) // max(avail_w, 20.0)) + 1) if avail_w > 0 else 1
                            est_wrapped_h += wraps * fs * 1.22
                        if est_wrapped_h > avail_h + 14 and total_h > 0:
                            issues.append(
                                Issue(
                                    "WARNING",
                                    "TEXT_HEIGHT_OVERFLOW",
                                    d_name,
                                    cid,
                                    f"Estimated text height (~{est_wrapped_h:.0f}px) may clip inside box height ({avail_h:.0f}px).",
                                )
                            )

            elif cell.get("edge") == "1":
                edges.append((cid, cell))

        if synthetic_ids > 0:
            issues.append(
                Issue(
                    "WARNING",
                    "SYNTHETIC_IDS",
                    d_name,
                    None,
                    f"Found {synthetic_ids} sequential cell ID(s) (e.g. n1/e1); prefer random 20-char prefixes (<rand20>-<n>).",
                )
            )

        # Validate edge endpoints
        for cid, cell in edges:
            src = cell.get("source")
            tgt = cell.get("target")
            geo = cell.find("mxGeometry")
            has_src_pt = geo is not None and any(p.get("as") == "sourcePoint" for p in geo.findall("mxPoint"))
            has_tgt_pt = geo is not None and any(p.get("as") == "targetPoint" for p in geo.findall("mxPoint"))
            if src is not None and src not in vertex_ids:
                issues.append(Issue("ERROR", "DANGLING_SOURCE", d_name, cid, f"Edge source '{src}' is not a vertex."))
            if tgt is not None and tgt not in vertex_ids:
                issues.append(Issue("ERROR", "DANGLING_TARGET", d_name, cid, f"Edge target '{tgt}' is not a vertex."))
            if src is None and not has_src_pt:
                issues.append(
                    Issue("ERROR", "UNANCHORED_EDGE", d_name, cid, "Edge has neither source nor sourcePoint.")
                )
            if tgt is None and not has_tgt_pt:
                issues.append(
                    Issue("ERROR", "UNANCHORED_EDGE", d_name, cid, "Edge has neither target nor targetPoint.")
                )

        # Pairwise overlap check on sibling solid nodes
        for i in range(len(solid_nodes)):
            id_a, parent_a, rect_a, lbl_a = solid_nodes[i]
            for j in range(i + 1, len(solid_nodes)):
                id_b, parent_b, rect_b, lbl_b = solid_nodes[j]
                if parent_a != parent_b:
                    continue
                if _rect_intersects(rect_a, rect_b, tol=1.5):
                    issues.append(
                        Issue(
                            "ERROR",
                            "NODE_OVERLAP",
                            d_name,
                            id_a,
                            f"Node '{lbl_a}' ({id_a}) overlaps '{lbl_b}' ({id_b}).",
                        )
                    )

    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate draw.io XML structure, geometry, text fit, and secrets.")
    parser.add_argument("files", nargs="+", type=Path, help="One or more .drawio files to validate.")
    parser.add_argument("--strict-warnings", action="store_true", help="Treat WARNING findings as errors.")
    parser.add_argument("--check-no-yo", action="store_true", help="Fail with ERROR if Russian 'ё'/'Ё' appears.")
    parser.add_argument("--json", action="store_true", help="Emit findings as JSON.")
    args = parser.parse_args(argv)

    all_results: dict[str, list[dict[str, str | None]]] = {}
    failed = False

    for file_path in args.files:
        issues = validate_file(file_path, check_no_yo=args.check_no_yo)
        all_results[str(file_path)] = [
            {"severity": i.severity, "code": i.code, "diagram": i.diagram, "cell_id": i.cell_id, "message": i.message}
            for i in issues
        ]
        bad = [i for i in issues if i.severity == "ERROR" or (args.strict_warnings and i.severity == "WARNING")]
        if bad:
            failed = True
        if not args.json:
            if not issues:
                print(f"OK: {file_path}")
            else:
                for issue in issues:
                    stream = sys.stderr if issue.severity == "ERROR" else sys.stdout
                    print(f"{file_path}: {issue.format()}", file=stream)

    if args.json:
        print(json.dumps(all_results, ensure_ascii=False, indent=2))

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
