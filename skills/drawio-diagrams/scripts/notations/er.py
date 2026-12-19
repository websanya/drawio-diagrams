"""ER / Crow's Foot diagram builder on top of drawio_kit.DiagramPage."""

from __future__ import annotations

import html
import math
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from drawio_kit import DiagramBook, DiagramPage, measure_text

__all__ = ["CARDINALITY_ARROWS", "ERColumn", "ERDiagram", "ERTable"]

CARDINALITY_ARROWS: dict[str, str] = {
    "1": "ERmandOne",
    "one": "ERmandOne",
    "ERmandOne": "ERmandOne",
    "ERone": "ERone",
    "0..1": "ERzeroToOne",
    "zero_or_one": "ERzeroToOne",
    "ERzeroToOne": "ERzeroToOne",
    "1..*": "ERoneToMany",
    "one_or_many": "ERoneToMany",
    "ERoneToMany": "ERoneToMany",
    "0..*": "ERzeroToMany",
    "zero_or_many": "ERzeroToMany",
    "ERzeroToMany": "ERzeroToMany",
    "*": "ERmany",
    "many": "ERmany",
    "ERmany": "ERmany",
}

_ER_ROLE_ORDER = ("blue", "teal", "purple", "amber", "slate", "highlight", "note", "card", "ext")


@dataclass(frozen=True)
class ERColumn:
    name: str
    col_type: str
    pk: bool = False
    fk: str | None = None
    nullable: bool = True
    unique: bool = False


@dataclass(frozen=True)
class ERTable:
    name: str
    columns: Sequence[ERColumn]
    role: str | None = None
    schema: str = ""


def _badge(col: ERColumn) -> str:
    if col.pk and col.fk:
        return "PK/FK"
    if col.pk:
        return "PK"
    if col.fk:
        return "FK"
    if col.unique:
        return "UQ"
    return ""


def _row_text(col: ERColumn) -> str:
    badge = _badge(col)
    prefix = f"{badge}  " if badge else ""
    null_mark = "  ?" if col.nullable else ""
    return f"{prefix}{col.name}   {col.col_type}{null_mark}"


def _clamp(v: float, lo: float = 0.15, hi: float = 0.85) -> float:
    return max(lo, min(hi, v))


class ERDiagram:
    """ER / Crow's Foot builder over a single drawio_kit DiagramPage."""

    def __init__(
        self,
        name_or_page: str | DiagramPage,
        preset: str = "pastel-technical",
        *,
        width: float | None = 1120,
        height: float | None = 760,
        id_seed: str | None = None,
        **page_kwargs,
    ) -> None:
        if isinstance(name_or_page, DiagramPage):
            self.page = name_or_page
        else:
            self.page = DiagramPage(
                name_or_page,
                preset=preset,
                width=width,
                height=height,
                id_seed=id_seed,
                **page_kwargs,
            )
        self.tables: dict[str, str] = {}

    def size_table(self, table: ERTable) -> tuple[int, int]:
        """Compute grid-snapped (w, h) for a table entity using font metrics."""
        head = f"{table.schema}.{table.name}" if table.schema else table.name
        widest = measure_text(head, font_size=14, font_family=self.page.font, bold=True)
        for col in table.columns:
            widest = max(widest, measure_text(_row_text(col), font_size=12, font_family=self.page.font))
        w = max(210, math.ceil((widest + 44) / 10) * 10)
        h = max(60, math.ceil((38 + len(table.columns) * 21 + 18) / 10) * 10)
        return int(w), int(h)

    def table(
        self,
        x: float,
        y: float,
        table: ERTable,
        *,
        w: int | None = None,
        h: int | None = None,
        role: str | None = None,
    ) -> str:
        """Render an ER table entity box and register it by table.name."""
        preset = self.page.preset
        roles = preset.get("roles") or {}
        eff_role = role or table.role or next((r for r in _ER_ROLE_ORDER if r in roles), "blue")
        entry = roles.get(eff_role) or {}
        fill = str(entry.get("fill") or "#EAF1FB")
        stroke = str(entry.get("stroke") or "#3B6FD4")
        accent = str(entry.get("accent") or stroke)
        font = self.page.font or str(preset.get("font") or "Arial")
        font_color = str(entry.get("font") or preset.get("text_color") or "#12213A")
        muted = str(preset.get("muted_color") or preset.get("subtitle_color") or "#5C6B82")

        sw, sh = self.size_table(table)
        eff_w = int(w) if w is not None else sw
        eff_h = int(h) if h is not None else sh
        self.page._assert_bounds(f"table:{table.name}", x, y, eff_w, eff_h)

        esc = html.escape
        head = f"{table.schema}.{table.name}" if table.schema else table.name
        parts = [
            f'<div style="border-bottom:2px solid {accent};padding-bottom:5px;'
            f'margin-bottom:5px;font-weight:bold;font-size:14px;color:{accent};">{esc(head)}</div>'
        ]
        for col in table.columns:
            badge = _badge(col)
            bits = [f'<font color="{accent}"><b>{esc(badge)}</b></font>&nbsp;&nbsp;' if badge else ""]
            bits.append(f"{esc(col.name)}&nbsp;&nbsp;&nbsp;")
            bits.append(f'<font color="{muted}">{esc(col.col_type)}</font>')
            if col.nullable:
                bits.append(f'&nbsp;&nbsp;<font color="{muted}">?</font>')
            parts.append('<div style="padding:1px 0;">' + "".join(bits) + "</div>")

        style = (
            "rounded=1;arcSize=8;absoluteArcSize=1;html=1;whiteSpace=wrap;overflow=hidden;"
            f"fontFamily={font};fontSize=12;fontColor={font_color};fillColor={fill};"
            f"strokeColor={stroke};strokeWidth=1.5;align=left;verticalAlign=top;"
            "spacing=8;shadow=0;"
        )
        cid = self.page._append_vertex("".join(parts), x, y, eff_w, eff_h, style, layer="nodes")
        full_key = f"{table.schema}.{table.name}" if table.schema else table.name
        self.tables[full_key] = cid
        if table.name not in self.tables:
            self.tables[table.name] = cid
        return cid

    def relation(
        self,
        source_table: str,
        target_table: str,
        *,
        start: str = "0..*",
        end: str = "1",
        label: str = "",
        points: Sequence[tuple[float, float]] = (),
        exit_port: tuple[float, float] | None = None,
        entry_port: tuple[float, float] | None = None,
        kind: str = "flow",
        dashed: bool = False,
    ) -> str:
        """Add an orthogonal Crow's Foot relationship edge between two tables."""
        src = self._resolve(source_table)
        tgt = self._resolve(target_table)
        return self.page.edge(
            src,
            tgt,
            label=label,
            points=points,
            kind=kind,
            start=self._arrow(start),
            end=self._arrow(end),
            dashed=dashed,
            exit_port=exit_port,
            entry_port=entry_port,
            extra="startSize=10;endSize=10;",
        )

    def _resolve(self, name_or_id: str) -> str:
        if name_or_id in self.tables:
            return self.tables[name_or_id]
        if name_or_id in self.page.rects:
            return name_or_id
        raise KeyError(f"Unknown ER table or cell ID: {name_or_id!r}")

    @staticmethod
    def _arrow(cardinality: str) -> str:
        try:
            return CARDINALITY_ARROWS[cardinality]
        except KeyError:
            raise ValueError(f"Unknown ER cardinality: {cardinality!r}") from None

    @classmethod
    def build_from_tables(
        cls,
        title: str,
        tables: Sequence[ERTable],
        relations: Sequence[tuple[str, str, str, str, str]],
        *,
        preset: str = "pastel-technical",
        subtitle: str = "",
        cols: int = 3,
        gap_x: int = 120,
        gap_y: int = 90,
        id_seed: str | None = None,
        presets_override: Path | None = None,
        include_user_config: bool = True,
    ) -> DiagramBook:
        """Lay out ER tables on a grid and route Crow's Foot relations through clean corridors."""
        if not tables:
            raise ValueError("build_from_tables() requires at least one table.")
        cols = max(1, min(int(cols), len(tables)))
        kw = {"presets_override": presets_override, "include_user_config": include_user_config}
        probe = cls("er-sizing", preset=preset, id_seed=id_seed, **kw)
        sizes = [probe.size_table(t) for t in tables]
        rows = math.ceil(len(tables) / cols)
        col_w = [0] * cols
        row_h = [0] * rows
        tkeys = [f"{t.schema}.{t.name}" if t.schema else t.name for t in tables]
        bare_counts: dict[str, int] = defaultdict(int)
        for t in tables:
            bare_counts[t.name] += 1
        key_lookup: dict[str, str] = {}
        for t, tk in zip(tables, tkeys, strict=True):
            key_lookup[tk] = tk
            if bare_counts[t.name] == 1:
                key_lookup[t.name] = tk

        grid: dict[str, tuple[int, int]] = {}
        for i, tk in enumerate(tkeys):
            r, c = divmod(i, cols)
            grid[tk] = (r, c)
            col_w[c] = max(col_w[c], sizes[i][0])
            row_h[r] = max(row_h[r], sizes[i][1])

        margin_x = max(70, gap_x // 2 + 34)
        bottom_margin = max(76, gap_y // 2 + 40)
        top_y = 96 if subtitle else 82

        xs: list[float] = []
        acc = float(margin_x)
        for c in range(cols):
            xs.append(acc)
            acc += col_w[c] + gap_x

        ys: list[float] = []
        acc = float(top_y)
        for r in range(rows):
            ys.append(acc)
            acc += row_h[r] + gap_y

        width = float(math.ceil((xs[-1] + col_w[-1] + margin_x) / 10) * 10)
        height = float(math.ceil((ys[-1] + row_h[-1] + bottom_margin) / 10) * 10)

        d = cls(title, preset=preset, width=width, height=height, id_seed=id_seed, **kw)
        d.page.header(title, subtitle=subtitle, x=margin_x, y=18, w=width - 2 * margin_x)

        roles = d.page.preset.get("roles") or {}
        palette_roles = [r for r in ("blue", "teal", "purple", "amber", "slate") if r in roles]
        if not palette_roles:
            palette_roles = [r for r in _ER_ROLE_ORDER if r in roles] or ["blue"]

        boxes: dict[str, tuple[float, float, float, float]] = {}
        for i, (t, tk) in enumerate(zip(tables, tkeys, strict=True)):
            r, c = divmod(i, cols)
            auto_role = t.role or palette_roles[i % len(palette_roles)]
            d.table(xs[c], ys[r], t, w=sizes[i][0], h=sizes[i][1], role=auto_role)
            boxes[tk] = (xs[c], ys[r], float(sizes[i][0]), float(sizes[i][1]))

        norm_rels = [(key_lookup.get(s, s), key_lookup.get(t, t), sc, ec, lbl) for s, t, sc, ec, lbl in relations]
        cls._route(
            d,
            grid,
            boxes,
            norm_rels,
            rows=rows,
            cols=cols,
            xs=xs,
            ys=ys,
            row_h=row_h,
            col_w=col_w,
            gap_x=gap_x,
            gap_y=gap_y,
        )
        book = DiagramBook()
        book.add_page(d.page)
        return book

    @classmethod
    def _route(
        cls,
        d: ERDiagram,
        grid: dict[str, tuple[int, int]],
        boxes: dict[str, tuple[float, float, float, float]],
        relations: Sequence[tuple[str, str, str, str, str]],
        *,
        rows: int,
        cols: int,
        xs: list[float],
        ys: list[float],
        row_h: list[int],
        col_w: list[int],
        gap_x: int,
        gap_y: int,
    ) -> None:
        pair_n: dict[tuple[str, str], int] = defaultdict(int)
        lane_n: dict[tuple[str, float], int] = defaultdict(int)
        plan: list[tuple[str, tuple[str, str, str, str, str], object]] = []

        adj_v_crossings: set[tuple[int, int]] = set()
        adj_v_sides: set[tuple[str, str]] = set()
        for rel in relations:
            src, tgt = rel[0], rel[1]
            if src not in grid or tgt not in grid or src == tgt:
                continue
            r1, c1 = grid[src]
            r2, c2 = grid[tgt]
            if c1 == c2 and abs(r1 - r2) == 1:
                adj_v_crossings.add((min(r1, r2), c1))
                top_tbl, bot_tbl = (src, tgt) if r1 < r2 else (tgt, src)
                adj_v_sides.add((top_tbl, "bottom"))
                adj_v_sides.add((bot_tbl, "top"))

        outer_idx = 0
        self_idx: dict[str, int] = defaultdict(int)
        for rel in relations:
            src, tgt = rel[0], rel[1]
            if src not in grid or tgt not in grid:
                continue
            if src == tgt:
                plan.append(("self-loop", rel, self_idx[src]))
                self_idx[src] += 1
                continue
            r1, c1 = grid[src]
            r2, c2 = grid[tgt]
            pkey = (min(src, tgt), max(src, tgt))
            if r1 == r2 and abs(c1 - c2) == 1:
                plan.append(("adj-h", rel, pkey))
                pair_n[pkey] += 1
            elif c1 == c2 and abs(r1 - r2) == 1:
                plan.append(("adj-v", rel, pkey))
                pair_n[pkey] += 1
            elif c1 == c2:
                plan.append(("col-gap", rel, c1))
                lane_n[("v", float(c1))] += 1
            else:
                if r1 == r2:
                    if r1 < rows - 1:
                        gutter_row = r1
                        base = ys[r1 + 1] - gap_y / 2.0
                    elif rows == 1:
                        gutter_row = 0
                        base = ys[0] + row_h[0] + gap_y / 2.0
                    else:
                        gutter_row = r1 - 1
                        base = ys[r1] - gap_y / 2.0
                else:
                    gutter_row = min(r1, r2)
                    base = ys[gutter_row + 1] - gap_y / 2.0

                c_lo, c_hi = min(c1, c2), max(c1, c2)
                blocked_interior = any((gutter_row, cm) in adj_v_crossings for cm in range(c_lo + 1, c_hi))
                explicit_outer = (
                    (r1 == rows - 1 and c2 == cols - 1)
                    or (r2 == rows - 1 and c1 == cols - 1)
                    or (r1 == rows - 1 and c2 == 0)
                    or (r2 == rows - 1 and c1 == 0)
                )
                if blocked_interior and explicit_outer:
                    plan.append(("outer-bottom", rel, outer_idx))
                    outer_idx += 1
                    continue
                lkey = ("h", round(base, 1))
                plan.append(("lane", rel, (base, lkey)))
                lane_n[lkey] += 1

        seen_pair: dict[tuple[str, str], int] = defaultdict(int)
        seen_lane: dict[tuple[str, float], int] = defaultdict(int)

        for kind, rel, meta in plan:
            src, tgt, s_card, e_card, lbl = rel
            src_id, tgt_id = d.tables[src], d.tables[tgt]
            start, end = d._arrow(s_card), d._arrow(e_card)
            extra = "startSize=10;endSize=10;"

            if kind == "self-loop":
                assert isinstance(meta, int)
                sr = d.page.rect(src_id)
                loop_x = sr.right + 26.0 + meta * 16.0
                y1 = sr.top + sr.h * 0.35
                y2 = sr.top + sr.h * 0.72
                d.page.edge(
                    src_id,
                    src_id,
                    label=lbl,
                    points=[(loop_x, y1), (loop_x, y2)],
                    start=start,
                    end=end,
                    dashed=False,
                    exit_port=(1.0, 0.35),
                    entry_port=(1.0, 0.72),
                    extra=extra,
                )
            elif kind == "adj-h":
                assert isinstance(meta, tuple)
                pkey = meta
                _, c1 = grid[src]
                _, c2 = grid[tgt]
                off = (seen_pair[pkey] - (pair_n[pkey] - 1) / 2.0) * 0.10
                seen_pair[pkey] += 1
                fy = _clamp(0.5 + off)
                ex, en = ((1.0, fy), (0.0, fy)) if c2 > c1 else ((0.0, fy), (1.0, fy))
                d.page.edge(
                    src_id,
                    tgt_id,
                    label=lbl,
                    start=start,
                    end=end,
                    dashed=False,
                    exit_port=ex,
                    entry_port=en,
                    extra=extra,
                )
            elif kind == "adj-v":
                assert isinstance(meta, tuple)
                pkey = meta
                r1, _ = grid[src]
                r2, _ = grid[tgt]
                off = (seen_pair[pkey] - (pair_n[pkey] - 1) / 2.0) * 0.10
                seen_pair[pkey] += 1
                fx = _clamp(0.5 + off)
                ex, en = ((fx, 1.0), (fx, 0.0)) if r2 > r1 else ((fx, 0.0), (fx, 1.0))
                d.page.edge(
                    src_id,
                    tgt_id,
                    label=lbl,
                    start=start,
                    end=end,
                    dashed=False,
                    exit_port=ex,
                    entry_port=en,
                    extra=extra,
                )
            elif kind == "col-gap":
                assert isinstance(meta, int)
                c = meta
                lkey = ("v", float(c))
                base_x = xs[c + 1] - gap_x / 2.0 if c + 1 < cols else xs[-1] + col_w[-1] + gap_x / 2.0
                off_idx = seen_lane[lkey] - (lane_n[lkey] - 1) / 2.0
                seen_lane[lkey] += 1
                lane_x = base_x + off_idx * 14.0
                fy = _clamp(0.5 + off_idx * 0.08)
                d.page.corridor_route(
                    src_id,
                    tgt_id,
                    corridor_x=lane_x,
                    exit_port=(1.0, fy),
                    entry_port=(1.0, fy),
                    label=lbl,
                    start=start,
                    end=end,
                    dashed=False,
                    extra=extra,
                )
            elif kind == "outer-bottom":
                assert isinstance(meta, int)
                sr = d.page.rect(src_id)
                tr = d.page.rect(tgt_id)
                r1, c1 = grid[src]
                r2, c2 = grid[tgt]
                bot_y = ys[-1] + row_h[-1] + 24.0 + meta * 14.0
                right_x = xs[-1] + col_w[-1] + 24.0 + meta * 14.0
                left_x = max(14.0, xs[0] - 24.0 - meta * 14.0)
                if r1 == rows - 1 and c2 == cols - 1:
                    pts = [(sr.cx, bot_y), (right_x, bot_y), (right_x, tr.cy)]
                    ex, en = (0.5, 1.0), (1.0, 0.5)
                elif r2 == rows - 1 and c1 == cols - 1:
                    pts = [(right_x, sr.cy), (right_x, bot_y), (tr.cx, bot_y)]
                    ex, en = (1.0, 0.5), (0.5, 1.0)
                elif r1 == rows - 1 and c2 == 0:
                    pts = [(sr.cx, bot_y), (left_x, bot_y), (left_x, tr.cy)]
                    ex, en = (0.5, 1.0), (0.0, 0.5)
                else:
                    pts = [(left_x, sr.cy), (left_x, bot_y), (tr.cx, bot_y)]
                    ex, en = (0.0, 0.5), (0.5, 1.0)
                d.page.edge(
                    src_id,
                    tgt_id,
                    label=lbl,
                    points=pts,
                    start=start,
                    end=end,
                    dashed=False,
                    exit_port=ex,
                    entry_port=en,
                    extra=extra,
                )
            else:
                assert isinstance(meta, tuple)
                base, lkey = meta
                off_idx = seen_lane[lkey] - (lane_n[lkey] - 1) / 2.0
                seen_lane[lkey] += 1
                lane_y = base + off_idx * 14.0
                src_side = "bottom" if lane_y >= ys[grid[src][0]] + boxes[src][3] else "top"
                tgt_side = "bottom" if lane_y >= ys[grid[tgt][0]] + boxes[tgt][3] else "top"
                _, c1 = grid[src]
                _, c2 = grid[tgt]
                fx_src = (
                    0.25
                    if ((src, src_side) in adj_v_sides and c2 < c1)
                    else (0.75 if ((src, src_side) in adj_v_sides and c2 > c1) else _clamp(0.5 + off_idx * 0.10))
                )
                fx_tgt = (
                    0.25
                    if ((tgt, tgt_side) in adj_v_sides and c1 < c2)
                    else (0.75 if ((tgt, tgt_side) in adj_v_sides and c1 > c2) else _clamp(0.5 + off_idx * 0.10))
                )
                ex = (fx_src, 1.0 if src_side == "bottom" else 0.0)
                en = (fx_tgt, 1.0 if tgt_side == "bottom" else 0.0)
                d.page.corridor_route(
                    src_id,
                    tgt_id,
                    corridor_y=lane_y,
                    exit_port=ex,
                    entry_port=en,
                    label=lbl,
                    start=start,
                    end=end,
                    dashed=False,
                    extra=extra,
                )
