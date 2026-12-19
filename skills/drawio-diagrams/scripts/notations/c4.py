"""C4 model (Context, Container, Component) builder on top of drawio_kit.DiagramPage."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from drawio_kit import DiagramPage, Rect, _normalize_lines

_ROLE_ORDER: dict[str, tuple[str, ...]] = {
    "person": ("purple", "user", "accent", "blue"),
    "system": ("blue", "core", "accent", "card"),
    "external": ("slate", "ext", "muted", "card"),
    "container": ("blue", "comp", "card"),
    "database": ("teal", "db", "card", "blue"),
    "queue": ("amber", "comp", "card"),
    "component": ("teal", "comp", "card", "blue"),
    "boundary": ("zone",),
}


class C4Diagram:
    """Thin semantic builder over DiagramPage for C4 Context, Container, and Component views."""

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

    def _pick_role(self, kind: str) -> str:
        roles = self.page.preset.get("roles") or {}
        for candidate in _ROLE_ORDER.get(kind, ()):
            if candidate in roles:
                return candidate
        return next(iter(roles), "blue")

    def _use_card(self, role: str) -> bool:
        cfg = (self.page.preset.get("roles") or {}).get(role)
        return isinstance(cfg, dict) and "accent" in cfg

    def _render_element(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        name: str,
        tag: str,
        description: str | Sequence[str],
        *,
        role: str,
        shape: str = "rect",
    ) -> str:
        body_lines: list[str] = [tag] if tag else []
        if description:
            body_lines.extend(_normalize_lines(description))

        if shape == "rect" and self._use_card(role):
            return self.page.card(
                x,
                y,
                w,
                h,
                name,
                body_lines,
                role=role,
                title_size=15,
                body_size=12,
                padding=12,
                radius=10,
            )

        all_lines = [name, *body_lines]
        font_size = 11 if shape == "cylinder" else 12
        return self.page.box(
            x,
            y,
            w,
            h,
            all_lines,
            role=role,
            shape=shape,
            font_size=font_size,
            padding=8,
        )

    def rect(self, cid: str) -> Rect:
        return self.page.rect(cid)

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
        self.page.header(title, subtitle, eyebrow, x=x, y=y, w=w)

    def text(self, *args, **kwargs) -> str:
        return self.page.text(*args, **kwargs)

    def edge_label(self, *args, **kwargs) -> str:
        return self.page.edge_label(*args, **kwargs)

    def corridor_route(self, *args, **kwargs) -> str:
        return self.page.corridor_route(*args, **kwargs)

    def fan_out(self, *args, **kwargs) -> list[str]:
        return self.page.fan_out(*args, **kwargs)

    def to_element(self):
        return self.page.to_element()

    def person(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        name: str,
        description: str | Sequence[str] = "",
        *,
        external: bool = False,
        role: str | None = None,
    ) -> str:
        """Add a C4 Person or External Person element."""
        tag = "[External Person]" if external else "[Person]"
        kind = "external" if external else "person"
        return self._render_element(x, y, w, h, name, tag, description, role=role or self._pick_role(kind))

    def system(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        name: str,
        description: str | Sequence[str] = "",
        *,
        external: bool = False,
        role: str | None = None,
    ) -> str:
        """Add a C4 Software System or External System element."""
        tag = "[External System]" if external else "[Software System]"
        kind = "external" if external else "system"
        return self._render_element(x, y, w, h, name, tag, description, role=role or self._pick_role(kind))

    def container(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        name: str,
        technology: str,
        description: str | Sequence[str] = "",
        *,
        database: bool = False,
        queue: bool = False,
        role: str | None = None,
    ) -> str:
        """Add a C4 Container element (optionally rendered as a cylinder3 database or queue role)."""
        if database:
            kind, shape = "database", "cylinder"
        elif queue:
            kind, shape = "queue", "rect"
        else:
            kind, shape = "container", "rect"
        tag = f"[Container: {technology}]" if technology else "[Container]"
        return self._render_element(
            x,
            y,
            w,
            h,
            name,
            tag,
            description,
            role=role or self._pick_role(kind),
            shape=shape,
        )

    def component(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        name: str,
        technology: str,
        description: str | Sequence[str] = "",
        *,
        role: str | None = None,
    ) -> str:
        """Add a C4 Component element."""
        tag = f"[Component: {technology}]" if technology else "[Component]"
        return self._render_element(
            x,
            y,
            w,
            h,
            name,
            tag,
            description,
            role=role or self._pick_role("component"),
        )

    def boundary(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        *,
        kind: str = "System Boundary",
        role: str | None = None,
    ) -> str:
        """Add a dashed C4 System, Container, or Enterprise boundary zone."""
        zone_title = f"{title} [{kind}]" if kind else title
        return self.page.zone(x, y, w, h, zone_title, role=role or self._pick_role("boundary"))

    def rel(
        self,
        source: str,
        target: str,
        label: str,
        technology: str = "",
        *,
        points: Sequence[tuple[float, float]] = (),
        exit_port: tuple[float, float] | None = None,
        entry_port: tuple[float, float] | None = None,
        dashed: bool = False,
        kind: str | None = None,
        **edge_kwargs,
    ) -> str:
        """Add a labeled C4 relationship edge with optional [technology] second line."""
        if not label or not label.strip():
            raise ValueError("C4 rel() requires a non-empty relationship label.")
        edge_lines: str | list[str] = (
            [label.strip(), f"[{technology.strip()}]"] if technology.strip() else label.strip()
        )
        resolved_kind = kind or ("dash" if dashed else "flow")
        return self.page.edge(
            source,
            target,
            label=edge_lines,
            points=points,
            kind=resolved_kind,
            dashed=dashed if kind is not None else None,
            exit_port=exit_port,
            entry_port=entry_port,
            **edge_kwargs,
        )

    def legend(
        self,
        x: float,
        y: float,
        w: float = 320,
        *,
        title: str = "C4 Legend",
        items: Sequence[tuple[str, str]] | None = None,
        footnote: str | Sequence[str] | None = None,
    ) -> str:
        """Add a C4 edge legend box."""
        default_items: list[tuple[str, str]] = [
            ("flow", "Sync call"),
            ("dash", "Async event"),
        ]
        return self.page.legend(x, y, w, items or default_items, title=title, footnote=footnote)
