"""Deterministic UML Sequence diagram builder with auto-widths, frames, and pagination."""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from drawio_kit import DiagramBook, DiagramPage, _normalize_lines, load_presets, measure_text

_BAR_WIDTH = 12.0
_BAR_HALF = _BAR_WIDTH / 2.0
_SELF_LOOP_W = 46.0
_SELF_LOOP_H = 26.0
_ROLE_ROTATIONS: tuple[tuple[str, ...], ...] = (
    ("purple", "blue", "teal", "amber", "slate"),
    ("user", "core", "comp", "ext", "highlight"),
    ("accent", "card", "muted"),
)


@dataclass
class _Actor:
    key: str
    label: str
    role: str


@dataclass
class _MessageStep:
    src: str
    dst: str
    label: str
    reply: bool = False
    async_msg: bool = False
    kind: str | None = None
    activate_target: bool = False
    deactivate_source: bool = False


@dataclass
class _ActivateStep:
    actor: str
    active: bool


@dataclass
class _NoteStep:
    actor: str
    lines: list[str]
    side: str = "right"


@dataclass
class _FrameBlock:
    kind: str
    condition: str
    sections: list[tuple[str, list[object]]] = field(default_factory=list)


def _snap(val: float, grid: int = 10) -> int:
    return math.ceil(val / grid) * grid


class SequenceDiagram:
    """Linear deterministic UML Sequence builder with automatic spacing and multi-page splits."""

    def __init__(
        self,
        title: str,
        *,
        preset: str = "pastel-technical",
        subtitle: str = "",
        max_page_height: int = 860,
        actor_min_w: int = 130,
        actor_h: int = 52,
        actor_gap: int = 70,
        step_y: int = 56,
        margin_x: int = 44,
        margin_y: int = 24,
        id_seed: str | None = None,
        presets_override: Path | None = None,
        include_user_config: bool = True,
    ) -> None:
        all_presets = load_presets(presets_override, include_user_config=include_user_config)
        if preset not in all_presets:
            raise KeyError(f"Unknown preset '{preset}'. Available: {', '.join(sorted(all_presets))}")
        self.title = title
        self.subtitle = subtitle
        self.preset_name = preset
        self.preset = all_presets[preset]
        self.font = self.preset.get("font", "Arial")
        self.max_page_height = max_page_height
        self.actor_min_w = actor_min_w
        self.actor_h = actor_h
        self.actor_gap = actor_gap
        self.step_y = step_y
        self.margin_x = margin_x
        self.margin_y = margin_y
        self.id_seed = id_seed
        self.presets_override = presets_override
        self.include_user_config = include_user_config

        self._actors: list[_Actor] = []
        self._actor_index: dict[str, int] = {}
        self._items: list[object] = []
        self._frame_stack: list[_FrameBlock] = []

    def _current_target(self) -> list[object]:
        if self._frame_stack:
            return self._frame_stack[-1].sections[-1][1]
        return self._items

    def _pick_actor_role(self, index: int) -> str:
        roles = self.preset.get("roles") or {}
        for rotation in _ROLE_ROTATIONS:
            avail = [r for r in rotation if r in roles]
            if avail:
                return avail[index % len(avail)]
        return next(iter(roles), "blue")

    def _check_actor(self, key: str) -> None:
        if key not in self._actor_index:
            raise KeyError(f"Unknown sequence actor '{key}'. Declared: {list(self._actor_index)}")

    def actor(self, key: str, label: str, *, role: str | None = None) -> str:
        """Register an actor column in left-to-right order."""
        if not key or not key.strip():
            raise ValueError("Actor key must be non-empty.")
        if key in self._actor_index:
            raise ValueError(f"Duplicate sequence actor key '{key}'.")
        eff_role = role or self._pick_actor_role(len(self._actors))
        self._actor_index[key] = len(self._actors)
        self._actors.append(_Actor(key=key, label=label, role=eff_role))
        return key

    def message(
        self,
        src: str,
        dst: str,
        label: str,
        *,
        reply: bool = False,
        async_msg: bool = False,
        kind: str | None = None,
        activate_target: bool = False,
        deactivate_source: bool = False,
    ) -> None:
        """Append a synchronous, asynchronous, reply, or self-call message."""
        self._check_actor(src)
        self._check_actor(dst)
        if not label or not label.strip():
            raise ValueError("Sequence message requires a non-empty label.")
        self._current_target().append(
            _MessageStep(
                src=src,
                dst=dst,
                label=label.strip(),
                reply=reply,
                async_msg=async_msg,
                kind=kind,
                activate_target=activate_target,
                deactivate_source=deactivate_source,
            )
        )

    def activate(self, actor_key: str) -> None:
        """Start an activation bar on an actor's lifeline."""
        self._check_actor(actor_key)
        self._current_target().append(_ActivateStep(actor=actor_key, active=True))

    def deactivate(self, actor_key: str) -> None:
        """End an activation bar on an actor's lifeline."""
        self._check_actor(actor_key)
        self._current_target().append(_ActivateStep(actor=actor_key, active=False))

    def note(self, actor_key: str, text: str | Sequence[str], *, side: str = "right") -> None:
        """Attach a side note next to an actor's lifeline."""
        self._check_actor(actor_key)
        if side not in ("right", "left"):
            raise ValueError(f"note side must be 'right' or 'left', got {side!r}")
        lines = _normalize_lines(text)
        if not lines:
            raise ValueError("Sequence note requires non-empty text.")
        self._current_target().append(_NoteStep(actor=actor_key, lines=lines, side=side))

    def begin_frame(self, kind: str, condition: str = "") -> None:
        """Start a combined fragment frame (alt, opt, loop, par, break, critical)."""
        if not kind or not kind.strip():
            raise ValueError("Frame kind must be non-empty.")
        frame = _FrameBlock(kind=kind.strip(), condition=condition.strip(), sections=[(condition.strip(), [])])
        self._current_target().append(frame)
        self._frame_stack.append(frame)

    def else_section(self, condition: str = "") -> None:
        """Add an else branch inside the currently open combined fragment frame."""
        if not self._frame_stack:
            raise ValueError("else_section() called with no open frame.")
        self._frame_stack[-1].sections.append((condition.strip(), []))

    def end_frame(self) -> None:
        """Close the innermost combined fragment frame."""
        if not self._frame_stack:
            raise ValueError("end_frame() called with no open frame.")
        self._frame_stack.pop()

    def _walk_items(self, items: Sequence[object]) -> list[object]:
        flat: list[object] = []
        for item in items:
            if isinstance(item, _FrameBlock):
                for _cond, body in item.sections:
                    flat.extend(self._walk_items(body))
            else:
                flat.append(item)
        return flat

    def _note_size(self, step: _NoteStep) -> tuple[float, float]:
        max_w = max(measure_text(line, 11, self.font) for line in step.lines)
        w = float(_snap(max(110.0, max_w + 26.0), 10))
        h = float(_snap(max(34.0, len(step.lines) * 15.0 + 16.0), 10))
        return w, h

    def _measure_item_height(self, item: object) -> float:
        if isinstance(item, _ActivateStep):
            return 0.0
        if isinstance(item, _MessageStep):
            lines = _normalize_lines(item.label)
            extra = (len(lines) - 1) * 16.0
            if item.src == item.dst:
                return max(float(self.step_y), _SELF_LOOP_H + 34.0) + extra
            return float(self.step_y) + extra
        if isinstance(item, _NoteStep):
            _nw, nh = self._note_size(item)
            return nh + 20.0
        if isinstance(item, _FrameBlock):
            total = 34.0  # top badge header space
            for idx, (_cond, body) in enumerate(item.sections):
                if idx > 0:
                    total += 28.0  # else divider + condition header
                for child in body:
                    total += self._measure_item_height(child)
            return total + 14.0
        return 0.0

    def _compute_horizontal_layout(self) -> tuple[list[float], list[float], float]:
        """Compute actor box widths, lifeline center X coordinates, and total page width."""
        n = len(self._actors)
        actor_ws: list[float] = []
        for act in self._actors:
            lines = _normalize_lines(act.label)
            max_lw = max((measure_text(line, 13, self.font, bold=True) for line in lines), default=0.0)
            actor_ws.append(float(_snap(max(float(self.actor_min_w), max_lw + 32.0), 10)))

        # Center-to-center spacing between adjacent actors i and i+1.
        gaps = [float(_snap((actor_ws[i] + actor_ws[i + 1]) / 2.0 + self.actor_gap, 10)) for i in range(max(0, n - 1))]

        left_pad = float(self.margin_x)
        right_extra = 0.0
        all_flat = self._walk_items(self._items)
        for item in all_flat:
            if isinstance(item, _MessageStep):
                lines = _normalize_lines(item.label)
                lbl_w = max((measure_text(line, 12, self.font) for line in lines), default=0.0) + 56.0
                i, j = self._actor_index[item.src], self._actor_index[item.dst]
                if i == j:
                    needed_right = _SELF_LOOP_W + lbl_w + 16.0
                    if i < n - 1:
                        gaps[i] = max(gaps[i], float(_snap(needed_right + actor_ws[i + 1] / 2.0, 10)))
                    else:
                        right_extra = max(right_extra, needed_right - actor_ws[i] / 2.0)
                else:
                    lo, hi = min(i, j), max(i, j)
                    cur_span = sum(gaps[lo:hi])
                    if lbl_w > cur_span:
                        add_each = math.ceil((lbl_w - cur_span) / (hi - lo) / 10.0) * 10.0
                        for k in range(lo, hi):
                            gaps[k] += add_each
            elif isinstance(item, _NoteStep):
                nw, _nh = self._note_size(item)
                idx = self._actor_index[item.actor]
                if item.side == "right":
                    needed = _BAR_HALF + 16.0 + nw + 18.0
                    if idx < n - 1:
                        gaps[idx] = max(gaps[idx], float(_snap(needed + _BAR_HALF + 14.0, 10)))
                    else:
                        right_extra = max(right_extra, needed - actor_ws[idx] / 2.0)
                else:
                    needed = _BAR_HALF + 16.0 + nw + 18.0
                    if idx > 0:
                        gaps[idx - 1] = max(gaps[idx - 1], float(_snap(needed + _BAR_HALF + 14.0, 10)))
                    else:
                        left_pad = max(left_pad, float(_snap(needed - actor_ws[0] / 2.0 + self.margin_x, 10)))

        cx: list[float] = []
        cur_x = left_pad + actor_ws[0] / 2.0
        cx.append(cur_x)
        for g in gaps:
            cur_x += g
            cx.append(cur_x)

        total_w = float(_snap(cx[-1] + actor_ws[-1] / 2.0 + right_extra + self.margin_x, 10))
        return actor_ws, cx, total_w

    def _split_pages(self, usable_h: float) -> list[list[object]]:
        if not self._items:
            return [[]]
        pages: list[list[object]] = []
        cur_page: list[object] = []
        cur_h = 0.0
        for item in self._items:
            ih = self._measure_item_height(item)
            if cur_page and cur_h + ih > usable_h:
                pages.append(cur_page)
                cur_page = [item]
                cur_h = ih
            else:
                cur_page.append(item)
                cur_h += ih
        if cur_page:
            pages.append(cur_page)
        return pages

    def _render_items(
        self,
        page: DiagramPage,
        items: Sequence[object],
        start_y: float,
        lifeline_top: float,
        cx: Sequence[float],
        actor_ws: Sequence[float],
        active_set: set[str],
        bar_starts: dict[str, float],
        bar_intervals: list[tuple[str, float, float]],
        *,
        depth: int = 0,
    ) -> float:
        cur_y = start_y
        for item in items:
            if isinstance(item, _ActivateStep):
                if item.active and item.actor not in active_set:
                    active_set.add(item.actor)
                    bar_starts[item.actor] = max(lifeline_top + 8.0, cur_y - 12.0)
                elif not item.active and item.actor in active_set:
                    active_set.discard(item.actor)
                    y0 = bar_starts.pop(item.actor, lifeline_top + 8.0)
                    bar_intervals.append((item.actor, y0, max(y0 + 18.0, cur_y - 6.0)))
            elif isinstance(item, _MessageStep):
                self._render_message(page, item, cur_y, cx, active_set, bar_starts, bar_intervals)
                cur_y += self._measure_item_height(item)
            elif isinstance(item, _NoteStep):
                self._render_note(page, item, cur_y, cx)
                cur_y += self._measure_item_height(item)
            elif isinstance(item, _FrameBlock):
                cur_y = self._render_frame(
                    page, item, cur_y, lifeline_top, cx, actor_ws, active_set, bar_starts, bar_intervals, depth
                )
        return cur_y

    def build_pages(self) -> list[DiagramPage]:
        """Build one or more DiagramPage instances with strict 4-layer z-order."""
        if self._frame_stack:
            raise ValueError(f"Unclosed sequence frame(s): {[f.kind for f in self._frame_stack]}")
        if not self._actors:
            raise ValueError("SequenceDiagram requires at least one actor.")

        header_h = 84.0 if self.subtitle else 56.0
        actor_top = self.margin_y + header_h + 10.0
        first_step_y = actor_top + self.actor_h + 38.0
        bottom_margin = 36.0
        usable_h = max(180.0, float(self.max_page_height) - first_step_y - bottom_margin)

        actor_ws, cx, total_w = self._compute_horizontal_layout()
        chunks = self._split_pages(usable_h)
        total_pages = len(chunks)

        # Carry active lifeline bars smoothly across page breaks.
        active_set: set[str] = set()
        pages: list[DiagramPage] = []

        for page_idx, chunk in enumerate(chunks, start=1):
            content_h = sum(self._measure_item_height(it) for it in chunk)
            page_h = float(_snap(first_step_y + max(content_h, 60.0) + bottom_margin, 10))
            page_title = self.title if total_pages == 1 else f"{self.title} ({page_idx}/{total_pages})"
            seed = f"{self.id_seed}:p{page_idx}" if self.id_seed else None

            page = DiagramPage(
                page_title,
                preset=self.preset_name,
                width=total_w,
                height=page_h,
                id_seed=seed,
                presets_override=self.presets_override,
                include_user_config=self.include_user_config,
            )
            page.header(page_title, self.subtitle, x=self.margin_x, y=self.margin_y, w=total_w - 2 * self.margin_x)

            lifeline_top = actor_top + self.actor_h
            lifeline_bottom = page_h - bottom_margin + 8.0

            # Actor headers (nodes layer) and vertical dashed lifelines (edges layer).
            for idx, act in enumerate(self._actors):
                ax = cx[idx] - actor_ws[idx] / 2.0
                page.box(
                    ax,
                    actor_top,
                    actor_ws[idx],
                    self.actor_h,
                    act.label,
                    role=act.role,
                    font_size=13,
                    bold=True,
                    radius=8,
                    padding=8,
                )
                page.edge(
                    points=[(cx[idx], lifeline_top), (cx[idx], lifeline_bottom)],
                    kind="dash",
                    start="none",
                    end="none",
                    dashed=True,
                    stroke_width=1.4,
                )

            bar_starts: dict[str, float] = {k: lifeline_top + 10.0 for k in active_set}
            bar_intervals: list[tuple[str, float, float]] = []
            end_y = self._render_items(
                page, chunk, first_step_y, lifeline_top, cx, actor_ws, active_set, bar_starts, bar_intervals, depth=0
            )

            # Close any activation bars still open at the bottom of this page.
            for act_key in list(active_set):
                y0 = bar_starts.get(act_key, lifeline_top + 10.0)
                bar_intervals.append((act_key, y0, max(y0 + 20.0, min(lifeline_bottom - 8.0, end_y))))

            # Render activation bars on bg_frame with container=1 so spanning messages
            # never trigger EDGE_THROUGH_NODE while keeping bars visually crisp on lifelines.
            zone_cfg = (self.preset.get("roles") or {}).get("zone", {})
            bar_fill = self.preset.get("legend_fill", zone_cfg.get("fill", "#F1F5F9"))
            bar_stroke = zone_cfg.get("stroke", "#64748B")
            for act_key, y0, y1 in bar_intervals:
                idx = self._actor_index[act_key]
                bh = max(16.0, y1 - y0)
                page._append_vertex(
                    "",
                    cx[idx] - _BAR_HALF,
                    y0,
                    _BAR_WIDTH,
                    bh,
                    f"rounded=0;container=1;fillColor={bar_fill};strokeColor={bar_stroke};strokeWidth=1.2;shadow=0;",
                    layer="bg_frame",
                    record_rect=False,
                )

            pages.append(page)

        return pages

    def _render_items(
        self,
        page: DiagramPage,
        items: Sequence[object],
        start_y: float,
        lifeline_top: float,
        cx: Sequence[float],
        actor_ws: Sequence[float],
        active_set: set[str],
        bar_starts: dict[str, float],
        bar_intervals: list[tuple[str, float, float]],
        *,
        depth: int = 0,
    ) -> float:
        cur_y = start_y
        for item in items:
            if isinstance(item, _ActivateStep):
                if item.active and item.actor not in active_set:
                    active_set.add(item.actor)
                    bar_starts[item.actor] = max(lifeline_top + 8.0, cur_y - 12.0)
                elif not item.active and item.actor in active_set:
                    active_set.discard(item.actor)
                    y0 = bar_starts.pop(item.actor, lifeline_top + 8.0)
                    bar_intervals.append((item.actor, y0, max(y0 + 18.0, cur_y - 6.0)))
            elif isinstance(item, _MessageStep):
                self._render_message(page, item, cur_y, cx, active_set, bar_starts, bar_intervals)
                cur_y += self._measure_item_height(item)
            elif isinstance(item, _NoteStep):
                self._render_note(page, item, cur_y, cx)
                cur_y += self._measure_item_height(item)
            elif isinstance(item, _FrameBlock):
                cur_y = self._render_frame(
                    page, item, cur_y, lifeline_top, cx, actor_ws, active_set, bar_starts, bar_intervals, depth
                )
        return cur_y

    def _render_message(
        self,
        page: DiagramPage,
        step: _MessageStep,
        y: float,
        cx: Sequence[float],
        active_set: set[str],
        bar_starts: dict[str, float],
        bar_intervals: list[tuple[str, float, float]],
    ) -> None:
        i = self._actor_index[step.src]
        j = self._actor_index[step.dst]
        if step.activate_target and step.dst not in active_set:
            active_set.add(step.dst)
            bar_starts[step.dst] = y - 6.0

        src_active = step.src in active_set
        dst_active = step.dst in active_set
        end_arrow = "open" if (step.reply or step.async_msg) else "block"
        eff_kind = step.kind or ("dash" if step.reply else "flow")
        eff_dashed = bool(step.reply)

        if i == j:
            x0 = cx[i] + (_BAR_HALF if src_active else 0.0)
            pts = [
                (x0, y),
                (x0 + _SELF_LOOP_W, y),
                (x0 + _SELF_LOOP_W, y + _SELF_LOOP_H),
                (x0, y + _SELF_LOOP_H),
            ]
            page.edge(
                points=pts,
                kind=eff_kind,
                start="none",
                end=end_arrow,
                dashed=eff_dashed,
                stroke_width=1.8,
            )
            page.edge_label(
                step.label,
                x0 + _SELF_LOOP_W + 8.0,
                y + _SELF_LOOP_H / 2.0,
                side="center",
                x=x0 + _SELF_LOOP_W + 8.0,
                italic=step.reply,
            )
        else:
            direction = 1.0 if j > i else -1.0
            x1 = cx[i] + (direction * _BAR_HALF if src_active else 0.0)
            x2 = cx[j] - (direction * _BAR_HALF if dst_active else 0.0)
            page.edge(
                points=[(x1, y), (x2, y)],
                kind=eff_kind,
                start="none",
                end=end_arrow,
                dashed=eff_dashed,
                stroke_width=1.8,
            )
            page.edge_label(
                step.label,
                (x1 + x2) / 2.0,
                y,
                side="above",
                italic=step.reply,
                pad_y=3,
                pad_x=7,
            )

        if step.deactivate_source and step.src in active_set:
            active_set.discard(step.src)
            y0 = bar_starts.pop(step.src, y - 16.0)
            bar_intervals.append((step.src, y0, y + 6.0))

    def _render_note(self, page: DiagramPage, step: _NoteStep, y: float, cx: Sequence[float]) -> None:
        idx = self._actor_index[step.actor]
        nw, nh = self._note_size(step)
        nx = (cx[idx] + _BAR_HALF + 12.0) if step.side == "right" else (cx[idx] - _BAR_HALF - 12.0 - nw)
        ny = y - 10.0
        roles = self.preset.get("roles") or {}
        note_role = next((r for r in ("note", "amber", "slate", "muted", "card") if r in roles), None)
        page.box(
            nx,
            ny,
            nw,
            nh,
            step.lines,
            role=note_role or "note",
            font_size=11,
            align="left",
            padding=7,
            radius=6,
            stroke_width=1.2,
        )

    def _render_frame(
        self,
        page: DiagramPage,
        frame: _FrameBlock,
        start_y: float,
        lifeline_top: float,
        cx: Sequence[float],
        actor_ws: Sequence[float],
        active_set: set[str],
        bar_starts: dict[str, float],
        bar_intervals: list[tuple[str, float, float]],
        depth: int,
    ) -> float:
        inset = depth * 12.0
        fx0 = max(16.0, cx[0] - actor_ws[0] / 2.0 - 12.0 + inset)
        fx1 = min((page.width or 1000.0) - 16.0, cx[-1] + actor_ws[-1] / 2.0 + 12.0 - inset)
        fw = fx1 - fx0
        frame_top = start_y - 16.0

        zone_cfg = (self.preset.get("roles") or {}).get("zone", {})
        frame_stroke = zone_cfg.get("stroke", "#94A3B8")
        badge_fill = self.preset.get("legend_fill", zone_cfg.get("fill", "#F8FAFC"))
        badge_color = zone_cfg.get("font", self.preset.get("text_color", "#1E293B"))

        cur_y = start_y + 24.0
        dividers: list[tuple[float, str]] = []
        for s_idx, (cond, body) in enumerate(frame.sections):
            if s_idx > 0:
                div_y = cur_y - 12.0
                dividers.append((div_y, cond))
                cur_y += 28.0
            cur_y = self._render_items(
                page, body, cur_y, lifeline_top, cx, actor_ws, active_set, bar_starts, bar_intervals, depth=depth + 1
            )

        frame_bottom = cur_y - 8.0
        fh = max(48.0, frame_bottom - frame_top)

        # Dashed combined-fragment frame on bg layer (container=1 so never triggers overlap).
        page._append_vertex(
            "",
            fx0,
            frame_top,
            fw,
            fh,
            f"rounded=1;arcSize=6;absoluteArcSize=1;container=1;dashed=1;dashPattern=5 4;"
            f"fillColor=none;strokeColor={frame_stroke};strokeWidth=1.3;shadow=0;",
            layer="bg",
            record_rect=False,
        )

        # Top-left fragment kind + guard badge on labels layer.
        header_txt = f"{frame.kind}  {frame.condition}".strip()
        badge_w = min(fw - 16.0, max(76.0, measure_text(header_txt, 11, self.font, bold=True) + 22.0))
        page.text(
            fx0 + 8.0,
            frame_top + 4.0,
            badge_w,
            20.0,
            header_txt,
            font_size=11,
            color=badge_color,
            bold=True,
            align="left",
            bg=badge_fill,
            layer="labels",
            extra=f"strokeColor={frame_stroke};strokeWidth=1;rounded=1;arcSize=4;spacingLeft=6;",
        )

        # Horizontal dashed else dividers (recognized as is_divider by validate_drawio.py).
        for div_y, cond in dividers:
            page.edge(
                points=[(fx0 + 2.0, div_y), (fx1 - 2.0, div_y)],
                kind="dash",
                start="none",
                end="none",
                dashed=True,
                stroke_width=1.2,
                stroke=frame_stroke,
            )
            else_txt = f"else  {cond}".strip()
            ew = min(fw - 20.0, max(64.0, measure_text(else_txt, 11, self.font, italic=True) + 18.0))
            page.text(
                fx0 + 10.0,
                div_y + 4.0,
                ew,
                18.0,
                else_txt,
                font_size=11,
                color=badge_color,
                italic=True,
                align="left",
                bg=page.edge_label_bg,
                layer="labels",
            )

        return frame_bottom + 24.0

    def build_book(self) -> DiagramBook:
        """Build a DiagramBook containing all generated sequence diagram pages."""
        book = DiagramBook()
        for page in self.build_pages():
            book.add_page(page)
        return book
