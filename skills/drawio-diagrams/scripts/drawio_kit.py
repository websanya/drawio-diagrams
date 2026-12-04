#!/usr/bin/env python3
"""Stdlib-first builder for human-editable, native-looking draw.io XML diagrams.

Key guarantees:
- Native Electron XML: host="Electron", compressed="false", random 20-char
  diagram ID and cell ID prefixes (<rand20>-<n>).
- Strict 4-layer z-order: background/zones -> edges -> nodes -> labels/zone titles.
- Real TTF text metrics via Pillow when available, with a calibrated stdlib
  fallback (including Cyrillic width factors) when Pillow is not installed.
- Reusable build CLI supporting --build-only and --export-only so manual edits
  in desktop draw.io are never overwritten on re-export.
"""

from __future__ import annotations

import argparse
import json
import secrets
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from html import escape as html_escape
from pathlib import Path

_ID_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

# Calibrated relative widths for sans-serif fonts (fraction of font_size).
_NARROW_CHARS = set("iIl1!|.,:;'` ")
_MEDIUM_NARROW = set("fjrt()-/\\[]")
_WIDE_LATIN = set("mwMW@%&")
_WIDE_CYRILLIC_LOWER = set("шщжюмыф")
_WIDE_CYRILLIC_UPPER = set("ШЩЖЮМЫФД")

_FONT_CANDIDATES: dict[tuple[str, bool, bool], tuple[str, ...]] = {
    ("arial", False, False): ("Arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"),
    ("arial", True, False): ("Arial Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"),
    ("arial", False, True): ("Arial Italic.ttf", "LiberationSans-Italic.ttf", "DejaVuSans-Oblique.ttf"),
    ("arial", True, True): ("Arial Bold Italic.ttf", "LiberationSans-BoldItalic.ttf", "DejaVuSans-BoldOblique.ttf"),
    ("montserrat", False, False): ("Montserrat-Regular.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"),
    ("montserrat", True, False): ("Montserrat-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf"),
    ("montserrat", False, True): ("Montserrat-Italic.ttf", "Arial Italic.ttf", "LiberationSans-Italic.ttf"),
    ("montserrat", True, True): ("Montserrat-BoldItalic.ttf", "Arial Bold Italic.ttf", "LiberationSans-BoldItalic.ttf"),
}

_FONT_SEARCH_DIRS = (
    Path("/System/Library/Fonts/Supplemental"),
    Path("/System/Library/Fonts"),
    Path("/Library/Fonts"),
    Path.home() / "Library/Fonts",
    Path("/usr/share/fonts/truetype/liberation"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/truetype/msttcorefonts"),
    Path("/usr/share/fonts"),
)

_FONT_CACHE: dict[tuple[str, int, bool, bool], object | None] = {}

PRESETS: dict[str, dict] = {
    "pastel-technical": {
        "font": "Arial",
        "background": "#FFFFFF",
        "grid": True,
        "grid_size": 10,
        "roles": {
            "blue": {"fill": "#EFF6FF", "stroke": "#93B4ED", "accent": "#1D4ED8", "font": "#12213A"},
            "teal": {"fill": "#ECFDF5", "stroke": "#82C7B4", "accent": "#0F766E", "font": "#12213A"},
            "purple": {"fill": "#F5F3FF", "stroke": "#BAA5EC", "accent": "#6D28D9", "font": "#12213A"},
            "amber": {"fill": "#FFFBEB", "stroke": "#E9C879", "accent": "#A16207", "font": "#12213A"},
            "slate": {"fill": "#F1F5F9", "stroke": "#CBD5E1", "accent": "#334155", "font": "#12213A"},
            "zone": {
                "fill": "#F8FAFC",
                "stroke": "#CBD5E1",
                "accent": "#334155",
                "font": "#334155",
                "dashed": True,
            },
        },
        "edges": {
            "flow": {"stroke": "#64748B", "font": "#475569"},
            "blue": {"stroke": "#2563EB", "font": "#1D4ED8"},
            "teal": {"stroke": "#0F766E", "font": "#0F766E"},
            "purple": {"stroke": "#7C3AED", "font": "#6D28D9"},
            "amber": {"stroke": "#B45309", "font": "#A16207"},
            "dash": {"stroke": "#64748B", "font": "#475569", "dashed": True},
        },
    },
    "architecture-classic": {
        "font": "Arial",
        "background": "#FFFFFF",
        "grid": False,
        "grid_size": 10,
        "roles": {
            "user": {"fill": "#91B601", "stroke": "#6E8A00", "font": "#1A1A1A", "font_size": 13},
            "core": {"fill": "#1F4E78", "stroke": "#16395A", "font": "#FFFFFF", "font_size": 14, "bold": True},
            "comp": {"fill": "#2F5F8C", "stroke": "#1F4E78", "font": "#FFFFFF", "font_size": 13},
            "db": {
                "fill": "#2F5F8C",
                "stroke": "#1F4E78",
                "font": "#FFFFFF",
                "font_size": 13,
                "shape": "cylinder",
            },
            "ext": {"fill": "#F2F2F2", "stroke": "#7F7F7F", "font": "#262626", "font_size": 13},
            "highlight": {"fill": "#D9E7F3", "stroke": "#1F4E78", "font": "#1F4E78", "font_size": 13},
            "note": {
                "fill": "#FFFFFF",
                "stroke": "#1F4E78",
                "font": "#1F4E78",
                "font_size": 12,
                "align": "left",
            },
            "zone": {
                "fill": "#F7F9FB",
                "stroke": "#8EA9C1",
                "font": "#1F4E78",
                "font_size": 14,
                "dashed": True,
            },
            "zone-green": {
                "fill": "#F6FAEC",
                "stroke": "#91B601",
                "font": "#4D6100",
                "font_size": 14,
                "dashed": True,
            },
            "zone-grey": {
                "fill": "#FAFAFA",
                "stroke": "#A6A6A6",
                "font": "#404040",
                "font_size": 14,
                "dashed": True,
            },
        },
        "edges": {
            "flow": {"stroke": "#4F6272", "font": "#404040"},
            "dash": {"stroke": "#4F6272", "font": "#404040", "dashed": True},
            "accent": {"stroke": "#6E8A00", "font": "#4D6100"},
        },
    },
    "slide-clean": {
        "font": "Montserrat",
        "background": "#FFFFFF",
        "grid": True,
        "grid_size": 4,
        "roles": {
            "accent": {"fill": "#F3F9EA", "stroke": "#78BE21", "font": "#111111", "font_size": 24},
            "card": {"fill": "#FFFFFF", "stroke": "#CFCFCF", "font": "#111111", "font_size": 24},
            "muted": {"fill": "#FAFAFA", "stroke": "#CFCFCF", "font": "#111111", "font_size": 24},
            "plain": {"fill": "none", "stroke": "none", "font": "#111111", "font_size": 24},
            "zone": {
                "fill": "#FAFAFA",
                "stroke": "#CFCFCF",
                "font": "#444444",
                "font_size": 20,
                "dashed": True,
            },
        },
        "edges": {
            "flow": {"stroke": "#444444", "font": "#444444"},
            "accent": {"stroke": "#78BE21", "font": "#111111"},
            "dash": {"stroke": "#78BE21", "font": "#444444", "dashed": True},
        },
    },
}


def random_id(length: int = 20) -> str:
    """Return a URL-safe random ID matching desktop draw.io's native format."""
    return "".join(secrets.choice(_ID_ALPHABET) for _ in range(length))


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base without clobbering sibling keys."""
    for key, val in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(val, dict):
            _deep_merge(base[key], val)
        else:
            base[key] = val
    return base


def load_presets(override_path: Path | None = None) -> dict[str, dict]:
    """Load built-in presets merged with optional local user/project overrides."""
    merged = json.loads(json.dumps(PRESETS))
    candidates: list[Path] = []
    default_local = Path.home() / ".config/drawio-diagrams/presets.json"
    if default_local.is_file():
        candidates.append(default_local)
    if override_path is not None:
        candidates.append(Path(override_path))
    for path in candidates:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Presets file must contain a JSON object: {path}")
        for name, cfg in data.items():
            if name in merged and isinstance(cfg, dict):
                _deep_merge(merged[name], cfg)
            else:
                merged[name] = cfg
    return merged


def _find_ttf(font_family: str, bold: bool, italic: bool) -> Path | None:
    key = (font_family.strip().lower(), bold, italic)
    names = _FONT_CANDIDATES.get(key) or _FONT_CANDIDATES[("arial", bold, italic)]
    for name in names:
        for base in _FONT_SEARCH_DIRS:
            candidate = base / name
            if candidate.is_file():
                return candidate
    return None


def _load_pil_font(font_family: str, font_size: int, bold: bool, italic: bool) -> object | None:
    cache_key = (font_family.strip().lower(), font_size, bold, italic)
    if cache_key in _FONT_CACHE:
        return _FONT_CACHE[cache_key]
    font_obj = None
    try:
        from PIL import ImageFont  # type: ignore

        ttf = _find_ttf(font_family, bold, italic)
        if ttf is not None:
            font_obj = ImageFont.truetype(str(ttf), font_size)
    except (ImportError, OSError):
        font_obj = None
    _FONT_CACHE[cache_key] = font_obj
    return font_obj


def _heuristic_width(text: str, font_size: float, font_family: str, bold: bool, italic: bool) -> float:
    total = 0.0
    for ch in text:
        code = ord(ch)
        if ch in _NARROW_CHARS:
            w = 0.31
        elif ch in _MEDIUM_NARROW:
            w = 0.42
        elif ch in _WIDE_LATIN:
            w = 0.88
        elif ch in _WIDE_CYRILLIC_LOWER:
            w = 0.82
        elif ch in _WIDE_CYRILLIC_UPPER:
            w = 0.94
        elif 0x0400 <= code <= 0x04FF:
            w = 0.74 if ch.isupper() else 0.61
        elif ch.isupper():
            w = 0.69
        else:
            w = 0.56
        total += w
    scale = 1.0
    if bold:
        scale *= 1.08
    if italic:
        scale *= 1.02
    if "montserrat" in font_family.strip().lower():
        scale *= 1.08
    return total * font_size * scale


def measure_text(
    text: str,
    font_size: float = 14,
    font_family: str = "Arial",
    bold: bool = False,
    italic: bool = False,
) -> float:
    """Measure rendered single-line width in px (Pillow TTF when available, stdlib fallback otherwise)."""
    if not text:
        return 0.0
    pil_font = _load_pil_font(font_family, round(font_size), bold, italic)
    if pil_font is not None:
        return float(pil_font.getlength(text))
    return _heuristic_width(text, font_size, font_family, bold, italic)


def using_pillow_metrics(font_family: str = "Arial") -> bool:
    """Return True if Pillow TTF metrics are active for the given font family."""
    return _load_pil_font(font_family, 14, False, False) is not None


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0


def _fmt_num(val: float) -> str:
    return str(round(val)) if abs(val - round(val)) < 1e-6 else f"{val:.2f}".rstrip("0").rstrip(".")


def _normalize_lines(value: str | Sequence[str]) -> list[str]:
    if isinstance(value, str):
        return value.split("\n") if value else []
    lines: list[str] = []
    for item in value:
        lines.extend(str(item).split("\n"))
    return lines


class DiagramPage:
    """Single draw.io page with strict 4-layer z-order and native random IDs."""

    def __init__(
        self,
        name: str,
        preset: str = "pastel-technical",
        *,
        width: float | None = 800,
        height: float | None = 900,
        page: bool = True,
        grid: bool | None = None,
        grid_size: int | None = None,
        background: str | None = None,
        explicit_bg_rect: bool = False,
        presets_override: Path | None = None,
        check_bounds: bool = True,
        check_text_fit: bool = True,
    ) -> None:
        all_presets = load_presets(presets_override)
        if preset not in all_presets:
            raise KeyError(f"Unknown preset '{preset}'. Available: {', '.join(sorted(all_presets))}")
        self.preset_name = preset
        self.preset = all_presets[preset]
        self.name = name
        self.diagram_id = random_id(20)
        self.prefix = random_id(20)
        self.font = self.preset.get("font", "Arial")
        self.background = background or self.preset.get("background", "#FFFFFF")
        self.page = page
        self.width = width
        self.height = height
        self.grid = self.preset.get("grid", True) if grid is None else grid
        self.grid_size = self.preset.get("grid_size", 10) if grid_size is None else grid_size
        self.check_bounds = check_bounds and page and width is not None and height is not None
        self.check_text_fit = check_text_fit

        self._seq = 0
        self._bg_cells: list[ET.Element] = []
        self._edge_cells: list[ET.Element] = []
        self._node_cells: list[ET.Element] = []
        self._label_cells: list[ET.Element] = []
        self.rects: dict[str, Rect] = {}

        if explicit_bg_rect and width is not None and height is not None:
            self._append_vertex(
                "",
                0,
                0,
                width,
                height,
                f"rounded=0;fillColor={self.background};strokeColor=none;movable=0;resizable=0;selectable=0;connectable=0;",
                layer="bg",
                record_rect=False,
            )

    def _next_id(self) -> str:
        self._seq += 1
        return f"{self.prefix}-{self._seq}"

    def _assert_bounds(self, label: str, x: float, y: float, w: float, h: float) -> None:
        if not self.check_bounds:
            return
        assert self.width is not None and self.height is not None
        if x < -0.5 or y < -0.5 or x + w > self.width + 0.5 or y + h > self.height + 0.5:
            raise ValueError(
                f"Out of canvas bounds in '{self.name}' for '{label}': "
                f"rect=({x}, {y}, {w}, {h}), canvas=({self.width}, {self.height})"
            )

    def _assert_fit(
        self,
        lines: Sequence[str],
        w: float,
        h: float,
        font_size: float,
        bold: bool,
        italic: bool,
        padding_x: float,
        padding_y: float,
        line_height: float = 1.25,
        context: str = "",
    ) -> None:
        if not self.check_text_fit or not lines:
            return
        avail_w = w - 2 * padding_x
        avail_h = h - 2 * padding_y
        max_w = max(measure_text(line, font_size, self.font, bold=bold, italic=italic) for line in lines)
        need_h = len(lines) * font_size * line_height
        if max_w > avail_w + 4:
            raise ValueError(
                f"Text width overflow in '{self.name}' ({context}): "
                f"max_line={max_w:.1f}px > avail={avail_w:.1f}px for {lines!r}"
            )
        if need_h > avail_h + 6:
            raise ValueError(
                f"Text height overflow in '{self.name}' ({context}): "
                f"need_h={need_h:.1f}px > avail={avail_h:.1f}px for {lines!r}"
            )

    def _append_vertex(
        self,
        value: str,
        x: float,
        y: float,
        w: float,
        h: float,
        style: str,
        *,
        layer: str = "nodes",
        record_rect: bool = True,
    ) -> str:
        cid = self._next_id()
        cell = ET.Element(
            "mxCell",
            {"id": cid, "value": value, "style": style, "vertex": "1", "parent": "1"},
        )
        ET.SubElement(
            cell,
            "mxGeometry",
            {"x": _fmt_num(x), "y": _fmt_num(y), "width": _fmt_num(w), "height": _fmt_num(h), "as": "geometry"},
        )
        target_list = {
            "bg": self._bg_cells,
            "edges": self._edge_cells,
            "nodes": self._node_cells,
            "labels": self._label_cells,
        }[layer]
        target_list.append(cell)
        if record_rect:
            self.rects[cid] = Rect(x, y, w, h)
        return cid

    def rect(self, cid: str) -> Rect:
        """Return stored geometry Rect for a previously added vertex ID."""
        return self.rects[cid]

    def header(
        self,
        title: str,
        subtitle: str = "",
        eyebrow: str = "",
        *,
        x: float = 30,
        y: float = 16,
        w: float | None = None,
    ) -> None:
        """Add a clean top header block (eyebrow optional, title, optional factual subtitle)."""
        width = w if w is not None else ((self.width - 2 * x) if self.width else 740)
        cur_y = y
        if eyebrow:
            self.text(x, cur_y, width, 18, eyebrow, font_size=12, color="#64748B", bold=True, align="left")
            cur_y += 22
        self.text(x, cur_y, width, 38, title, font_size=26, color="#12213A", bold=True, align="left")
        cur_y += 40
        if subtitle:
            self.text(x, cur_y, width, 26, subtitle, font_size=15, color="#56657B", align="left")

    def card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        body: str | Sequence[str],
        *,
        role: str = "blue",
        title_size: int = 19,
        body_size: int = 15,
        padding: int = 16,
        radius: int = 12,
        stroke_width: float = 1.4,
        extra: str = "",
    ) -> str:
        """Add a pastel-technical two-tier card (accent heading + body lines)."""
        cfg = self.preset["roles"][role]
        fill = cfg["fill"]
        stroke = cfg["stroke"]
        accent = cfg.get("accent", cfg.get("font", "#12213A"))
        font_color = cfg.get("font", "#12213A")
        body_lines = _normalize_lines(body)

        self._assert_bounds(title, x, y, w, h)
        if self.check_text_fit:
            avail_w = w - 2 * padding
            t_w = measure_text(title, title_size, self.font, bold=True)
            if t_w > avail_w + 4:
                raise ValueError(f"Card title overflow in '{self.name}': '{title}' ({t_w:.1f}px > {avail_w:.1f}px)")
            if body_lines:
                b_w = max(measure_text(line, body_size, self.font) for line in body_lines)
                if b_w > avail_w + 4:
                    raise ValueError(
                        f"Card body overflow in '{self.name}' ({title}): {b_w:.1f}px > {avail_w:.1f}px for {body_lines!r}"
                    )
            need_h = title_size * 1.25 + 8 + len(body_lines) * body_size * 1.28
            if need_h > (h - 2 * padding) + 8:
                raise ValueError(
                    f"Card height overflow in '{self.name}' ({title}): need {need_h:.1f}px > avail {h - 2 * padding:.1f}px"
                )

        body_html = "<br>".join(html_escape(line) for line in body_lines)
        value = (
            f'<div style="font-family:{self.font};color:{font_color};font-size:{body_size}px;line-height:1.25;">'
            f'<div style="font-size:{title_size}px;font-weight:bold;color:{accent};margin-bottom:6px;">'
            f"{html_escape(title)}</div>{body_html}</div>"
        )
        style = (
            f"rounded=1;arcSize={radius};absoluteArcSize=1;html=1;whiteSpace=wrap;overflow=hidden;"
            f"fontFamily={self.font};fillColor={fill};strokeColor={stroke};strokeWidth={_fmt_num(stroke_width)};"
            f"align=left;verticalAlign=middle;spacing={padding};shadow=0;{extra}"
        )
        return self._append_vertex(value, x, y, w, h, style, layer="nodes")

    def box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str | Sequence[str],
        *,
        role: str = "core",
        shape: str | None = None,
        font_size: int | None = None,
        bold: bool | None = None,
        align: str | None = None,
        padding: int = 8,
        radius: int = 8,
        stroke_width: float = 1.6,
        fill: str | None = None,
        stroke: str | None = None,
        color: str | None = None,
        line_height: float = 1.22,
        extra: str = "",
    ) -> str:
        """Add a standard diagram node (rounded box, cylinder3 database, or bus bar)."""
        cfg = self.preset["roles"].get(role, {})
        lines = _normalize_lines(text)
        eff_shape = shape or cfg.get("shape", "rect")
        eff_fs = font_size if font_size is not None else int(cfg.get("font_size", 13))
        eff_bold = bold if bold is not None else bool(cfg.get("bold", False))
        eff_align = align or cfg.get("align", "center")
        eff_fill = fill if fill is not None else cfg.get("fill", "#FFFFFF")
        eff_stroke = stroke if stroke is not None else cfg.get("stroke", "#475569")
        eff_color = color if color is not None else cfg.get("font", "#111111")

        self._assert_bounds(" ".join(lines)[:40] or role, x, y, w, h)
        pad_y = padding + (12 if eff_shape == "cylinder" else 0)
        self._assert_fit(
            lines,
            w,
            h,
            eff_fs,
            bold=eff_bold,
            italic=False,
            padding_x=padding,
            padding_y=pad_y,
            line_height=line_height,
            context=f"box:{role}",
        )

        if lines:
            value = (
                f'<div style="line-height:{line_height};">'
                + "<br>".join(html_escape(line) for line in lines)
                + "</div>"
            )
        else:
            value = ""

        if eff_shape == "cylinder":
            shape_style = "shape=cylinder3;boundedLbl=1;size=9;"
        else:
            rounded = 1 if radius > 0 else 0
            shape_style = f"rounded={rounded};arcSize={radius};absoluteArcSize=1;"

        style = (
            f"{shape_style}html=1;whiteSpace=wrap;overflow=hidden;fontFamily={self.font};"
            f"fontSize={eff_fs};fontStyle={int(eff_bold)};fontColor={eff_color};"
            f"fillColor={eff_fill};strokeColor={eff_stroke};strokeWidth={_fmt_num(stroke_width)};"
            f"align={eff_align};verticalAlign=middle;spacing={padding};shadow=0;{extra}"
        )
        return self._append_vertex(value, x, y, w, h, style, layer="nodes")

    def bus(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str | Sequence[str],
        *,
        role: str = "comp",
        **kwargs,
    ) -> str:
        """Add an elongated broker / message bus bar."""
        return self.box(x, y, w, h, label, role=role, shape="rect", **kwargs)

    def zone(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        *,
        role: str = "zone",
        font_size: int | None = None,
        radius: int = 8,
    ) -> str:
        """Add a dashed grouping zone on the background layer with its title painted last on top."""
        cfg = self.preset["roles"][role]
        fill = cfg["fill"]
        stroke = cfg["stroke"]
        font_color = cfg.get("font", "#1F4E78")
        eff_fs = font_size if font_size is not None else int(cfg.get("font_size", 14))
        self._assert_bounds(f"zone:{title}", x, y, w, h)

        style = (
            f"rounded=1;arcSize={radius};absoluteArcSize=1;html=1;whiteSpace=wrap;"
            f"fillColor={fill};strokeColor={stroke};strokeWidth=1.4;dashed=1;dashPattern=4 4;"
            f"shadow=0;"
        )
        zid = self._append_vertex("", x, y, w, h, style, layer="bg")

        if title:
            tw = min(w - 16, measure_text(title, eff_fs, self.font, bold=True) + 20)
            tx = x + (w - tw) / 2.0
            self.text(
                tx,
                y + 6,
                tw,
                eff_fs + 8,
                title,
                font_size=eff_fs,
                color=font_color,
                bold=True,
                italic=False,
                align="center",
                bg=fill,
                layer="labels",
            )
        return zid

    def text(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str | Sequence[str],
        *,
        font_size: int = 13,
        color: str = "#334155",
        bold: bool = False,
        italic: bool = False,
        align: str = "left",
        bg: str | None = None,
        layer: str = "labels",
        extra: str = "",
    ) -> str:
        """Add a borderless text label or annotation."""
        lines = _normalize_lines(text)
        value = "<br>".join(html_escape(line) for line in lines)
        font_style = (1 if bold else 0) + (2 if italic else 0)
        fill_part = f"fillColor={bg};" if bg else "fillColor=none;"
        style = (
            f"text;html=1;whiteSpace=wrap;fontFamily={self.font};fontSize={font_size};"
            f"fontColor={color};fontStyle={font_style};align={align};verticalAlign=middle;"
            f"spacing=0;{fill_part}strokeColor=none;shadow=0;{extra}"
        )
        return self._append_vertex(value, x, y, w, h, style, layer=layer, record_rect=False)

    def edge_label(
        self,
        lines: str | Sequence[str],
        cx: float,
        y_line: float,
        *,
        side: str = "above",
        color: str = "#404040",
        font_size: int = 12,
        italic: bool = True,
        bold: bool = False,
        bg: str = "#FFFFFF",
        x: float | None = None,
    ) -> str:
        """Place a clean opaque-backed label beside a straight edge segment."""
        norm = _normalize_lines(lines)
        lh = round(font_size * 1.28)
        h = len(norm) * lh + 2
        w = max(measure_text(line, font_size, self.font, bold=bold, italic=italic) for line in norm) + 12
        if side == "above":
            y = y_line - h - 4
        elif side == "below":
            y = y_line + 4
        else:
            y = y_line - h / 2.0
        lx = (cx - w / 2.0) if x is None else x
        return self.text(
            lx,
            y,
            w,
            h,
            norm,
            font_size=font_size,
            color=color,
            bold=bold,
            italic=italic,
            align="center" if x is None else "left",
            bg=bg,
            layer="labels",
        )

    def edge(
        self,
        source: str | None = None,
        target: str | None = None,
        *,
        label: str | Sequence[str] = "",
        points: Sequence[tuple[float, float]] = (),
        kind: str = "flow",
        start: str = "none",
        end: str = "block",
        dashed: bool | None = None,
        exit_port: tuple[float, float] | None = None,
        entry_port: tuple[float, float] | None = None,
        stroke_width: float = 2.0,
        font_size: int = 12,
        italic: bool = False,
        stroke: str | None = None,
        font_color: str | None = None,
        arc_size: int = 12,
        extra: str = "",
    ) -> str:
        """Add an orthogonal rounded edge on the edges layer."""
        cfg = self.preset["edges"].get(kind, self.preset["edges"].get("flow", {}))
        eff_stroke = stroke or cfg.get("stroke", "#4F6272")
        eff_font = font_color or cfg.get("font", "#404040")
        eff_dashed = cfg.get("dashed", False) if dashed is None else dashed

        parts = [
            "edgeStyle=orthogonalEdgeStyle",
            "rounded=1",
            f"arcSize={arc_size}",
            "orthogonalLoop=1",
            "jettySize=auto",
            "html=1",
            f"fontFamily={self.font}",
            f"fontSize={font_size}",
            f"fontStyle={2 if italic else 0}",
            f"strokeColor={eff_stroke}",
            f"fontColor={eff_font}",
            f"strokeWidth={_fmt_num(stroke_width)}",
            f"endArrow={end}",
            f"endFill={1 if end == 'block' else 0}",
            f"startArrow={start}",
            f"startFill={1 if start == 'block' else 0}",
            "endSize=8",
            "startSize=8",
            "labelBackgroundColor=#FFFFFF",
        ]
        if eff_dashed:
            parts.extend(["dashed=1", "dashPattern=6 4"])
        if exit_port is not None:
            parts.extend([f"exitX={exit_port[0]}", f"exitY={exit_port[1]}", "exitDx=0", "exitDy=0", "exitPerimeter=0"])
        if entry_port is not None:
            parts.extend(
                [f"entryX={entry_port[0]}", f"entryY={entry_port[1]}", "entryDx=0", "entryDy=0", "entryPerimeter=0"]
            )
        style = ";".join(parts) + ";" + extra

        norm_label = _normalize_lines(label) if label else []
        value = "<br>".join(html_escape(line) for line in norm_label)

        cid = self._next_id()
        attrs = {"id": cid, "value": value, "style": style, "edge": "1", "parent": "1"}
        if source:
            attrs["source"] = source
        if target:
            attrs["target"] = target
        cell = ET.Element("mxCell", attrs)
        geo = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})

        mids = list(points)
        if source is None:
            if not mids:
                raise ValueError("Edge without source requires points[0] as sourcePoint")
            p0 = mids.pop(0)
            ET.SubElement(geo, "mxPoint", {"x": _fmt_num(p0[0]), "y": _fmt_num(p0[1]), "as": "sourcePoint"})
        if target is None:
            if not mids:
                raise ValueError("Edge without target requires points[-1] as targetPoint")
            pn = mids.pop()
            ET.SubElement(geo, "mxPoint", {"x": _fmt_num(pn[0]), "y": _fmt_num(pn[1]), "as": "targetPoint"})
        if mids:
            arr = ET.SubElement(geo, "Array", {"as": "points"})
            for px, py in mids:
                ET.SubElement(arr, "mxPoint", {"x": _fmt_num(px), "y": _fmt_num(py)})

        self._edge_cells.append(cell)
        return cid

    def legend(
        self,
        x: float,
        y: float,
        w: float,
        items: Sequence[tuple[str, str]],
        *,
        title: str = "Legend",
        footnote: str | Sequence[str] | None = None,
    ) -> str:
        """Add a compact legend box for edge types (items = list of (edge_kind, label))."""
        foot_lines = _normalize_lines(footnote) if footnote else []
        h = 34 + len(items) * 24 + (len(foot_lines) * 16 + 10 if foot_lines else 6)
        self._assert_bounds(f"legend:{title}", x, y, w, h)
        frame = self._append_vertex(
            "",
            x,
            y,
            w,
            h,
            "rounded=1;arcSize=8;absoluteArcSize=1;fillColor=#FFFFFF;strokeColor=#CBD5E1;strokeWidth=1.2;shadow=0;",
            layer="bg",
        )
        self.text(x + 12, y + 8, w - 24, 18, title, font_size=12, color="#1E293B", bold=True, align="left")
        cur_y = y + 36
        for kind, desc in items:
            self.edge(points=[(x + 14, cur_y), (x + 64, cur_y)], kind=kind, stroke_width=2.0)
            self.text(x + 74, cur_y - 9, w - 86, 18, desc, font_size=12, color="#334155", align="left")
            cur_y += 24
        if foot_lines:
            self.text(
                x + 12,
                cur_y - 2,
                w - 24,
                len(foot_lines) * 16,
                foot_lines,
                font_size=11,
                color="#64748B",
                align="left",
            )
        return frame

    def to_element(self) -> ET.Element:
        """Build <diagram> XML element in strict 4-layer z-order with integrity checks."""
        diagram = ET.Element("diagram", {"id": self.diagram_id, "name": self.name})
        model_attrs = {
            "grid": "1" if self.grid else "0",
            "gridSize": str(self.grid_size),
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1" if self.page else "0",
            "pageScale": "1",
            "math": "0",
            "shadow": "0",
            "background": self.background,
        }
        if self.width is not None:
            model_attrs["dx"] = _fmt_num(self.width)
            model_attrs["pageWidth"] = _fmt_num(self.width)
        if self.height is not None:
            model_attrs["dy"] = _fmt_num(self.height)
            model_attrs["pageHeight"] = _fmt_num(self.height)

        model = ET.SubElement(diagram, "mxGraphModel", model_attrs)
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", {"id": "0"})
        ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

        ordered = [*self._bg_cells, *self._edge_cells, *self._node_cells, *self._label_cells]
        seen_ids = {"0", "1"}
        vertex_ids: set[str] = set()
        for cell in ordered:
            cid = cell.get("id")
            if not cid or cid in seen_ids:
                raise ValueError(f"Duplicate or empty cell id '{cid}' in diagram '{self.name}'")
            seen_ids.add(cid)
            if cell.get("vertex") == "1":
                vertex_ids.add(cid)
        for cell in self._edge_cells:
            for endpoint in ("source", "target"):
                ref = cell.get(endpoint)
                if ref is not None and ref not in vertex_ids:
                    raise ValueError(f"Edge '{cell.get('id')}' references unknown {endpoint} '{ref}'")
        root.extend(ordered)
        return diagram


class DiagramBook:
    """Multi-page <mxfile host="Electron" compressed="false"> document."""

    def __init__(self) -> None:
        self.pages: list[DiagramPage] = []

    def add_page(self, page: DiagramPage) -> DiagramPage:
        self.pages.append(page)
        return page

    def to_element(self) -> ET.Element:
        mxfile = ET.Element("mxfile", {"host": "Electron", "compressed": "false"})
        seen_diag_ids: set[str] = set()
        for page in self.pages:
            if page.diagram_id in seen_diag_ids:
                raise ValueError(f"Duplicate diagram id '{page.diagram_id}'")
            seen_diag_ids.add(page.diagram_id)
            mxfile.append(page.to_element())
        return mxfile

    def to_xml_bytes(self) -> bytes:
        root = self.to_element()
        ET.indent(root, space="  ")
        return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"

    def write(self, path: Path | str) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.to_xml_bytes())
        return target


def run_build_cli(
    drawio_path: Path | str,
    build_fn: Callable[[Path | None], DiagramBook],
    *,
    out_dir: Path | str | None = None,
    formats: Iterable[str] = ("png", "svg"),
    scale: float = 2.0,
    border: int = 15,
    embed_diagram: bool = False,
    argv: Sequence[str] | None = None,
) -> int:
    """Standard CLI runner for project diagram builders with --build-only / --export-only."""
    parser = argparse.ArgumentParser(description="Build, validate, and export editable draw.io diagrams.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build-only", action="store_true", help="Generate XML only; skip draw.io export.")
    mode.add_argument(
        "--export-only",
        action="store_true",
        help="Re-export existing .drawio without overwriting manual edits.",
    )
    parser.add_argument("--skip-validate", action="store_true", help="Skip validate_drawio.py pre-export check.")
    parser.add_argument(
        "--formats", default=",".join(formats), help="Comma-separated export formats (png,svg,pdf,xml)."
    )
    parser.add_argument("--scale", type=float, default=scale, help="PNG export scale factor (default: 2).")
    parser.add_argument("--border", type=int, default=border, help="Export border in px.")
    parser.add_argument(
        "--embed-diagram", action="store_true", default=embed_diagram, help="Embed draw.io XML in PNG/SVG."
    )
    parser.add_argument("--presets-file", type=Path, default=None, help="Optional local JSON presets override.")
    parser.add_argument(
        "--pages",
        default="",
        help="Optional comma-separated 1-based page indices or page names to export.",
    )
    parser.add_argument("--out-dir", type=Path, default=Path(out_dir) if out_dir else Path(drawio_path).parent)
    args = parser.parse_args(list(argv) if argv is not None else None)

    target = Path(drawio_path)
    if not args.export_only:
        book = build_fn(args.presets_file)
        book.write(target)
        print(f"Built: {target}", flush=True)
    elif not target.is_file():
        print(f"Error: --export-only requires existing file: {target}", file=sys.stderr)
        return 1

    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

    if not args.skip_validate:
        import validate_drawio

        issues = validate_drawio.validate_file(target)
        errors = [i for i in issues if i.severity == "ERROR"]
        for issue in issues:
            print(issue.format(), file=sys.stderr if issue.severity == "ERROR" else sys.stdout)
        if errors:
            print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
            return 1

    if not args.build_only:
        import drawio_export

        fmt_list = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
        selected_indices: list[int] | None = None
        if args.pages.strip():
            available = drawio_export.list_pages(target)
            by_name = {name.lower(): idx for idx, _did, name in available}
            selected_indices = []
            for raw_tok in (t.strip() for t in args.pages.split(",") if t.strip()):
                if raw_tok.isdigit():
                    idx = int(raw_tok)
                    if idx < 1 or idx > len(available):
                        print(f"Error: page index {idx} out of range 1..{len(available)}", file=sys.stderr)
                        return 1
                    selected_indices.append(idx)
                elif raw_tok.lower() in by_name:
                    selected_indices.append(by_name[raw_tok.lower()])
                else:
                    print(f"Error: unknown page '{raw_tok}'", file=sys.stderr)
                    return 1

        exported = drawio_export.export_drawio(
            target,
            out_dir=args.out_dir,
            formats=fmt_list,
            all_pages=selected_indices is None,
            page_indices=selected_indices,
            scale=args.scale,
            border=args.border,
            embed_diagram=args.embed_diagram,
        )
        for out_file in exported:
            print(f"Exported: {out_file}", flush=True)

    return 0
