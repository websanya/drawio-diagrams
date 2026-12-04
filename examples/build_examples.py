#!/usr/bin/env python3
"""Build, validate, and export the three showcase examples for README & tests.

Demonstrates all three built-in presets:
  1. event-pipeline.drawio   -> pastel-technical (default)
  2. architecture-dfd.drawio -> architecture-classic (DFD with zones, bus bar, legend)
  3. slide-workflow.drawio   -> slide-clean (1120x440 conference slide visual)

Supports --build-only and --export-only so manual edits in desktop draw.io
can be re-exported safely without overwriting XML.
"""

from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "skills/drawio-diagrams/scripts"
sys.path.insert(0, str(SCRIPTS))

import drawio_export
import validate_drawio
from drawio_kit import DiagramBook, DiagramPage


def build_event_pipeline() -> DiagramBook:
    """Example 1: pastel-technical (default preset, 800x740 vertical guide)."""
    book = DiagramBook()
    p = DiagramPage(
        "Event Pipeline",
        preset="pastel-technical",
        width=800,
        height=740,
        page=True,
        include_user_config=False,
    )
    p.header(
        "Order Event Pipeline",
        "Ingest, persist, and process asynchronous side effects with explicit backpressure",
        x=40,
        y=20,
        w=720,
    )

    # Aligned column geometry: full-width cards span x=40..760 (w=720),
    # split cards sit at cx=210 (x=40, w=340) and cx=590 (x=420, w=340).
    # Exit/entry fractions (210-40)/720 = 0.2361 and (590-40)/720 = 0.7639 yield dead-straight verticals.
    left_x_frac = round((210 - 40) / 720, 4)
    right_x_frac = round((590 - 40) / 720, 4)

    edge_gw = p.card(
        40,
        106,
        720,
        94,
        "API Gateway",
        "Terminates TLS, validates JWT, enforces per-client rate limits",
        role="purple",
    )
    ingest = p.card(
        40,
        262,
        720,
        94,
        "Ingestion Service",
        "Validates schema, assigns idempotency key, writes to durable log",
        role="blue",
    )
    store = p.card(
        40,
        436,
        340,
        116,
        "Primary Store (PostgreSQL)",
        "Transactional ledger and state\nRead replicas serve dashboards",
        role="teal",
    )
    queue = p.card(
        420,
        436,
        340,
        116,
        "Async Workers",
        "Webhooks, invoice PDFs, retries\nDead-letter queue after 5 attempts",
        role="amber",
    )
    obs = p.card(
        40,
        620,
        720,
        88,
        "Metrics, Logs & Traces",
        "Structured logs and OTLP spans exported with zero PII fields",
        role="slate",
    )

    p.edge(edge_gw, ingest, label="HTTPS JSON", kind="purple", exit_port=(0.5, 1), entry_port=(0.5, 0))
    p.edge(ingest, store, label="SQL write", kind="teal", exit_port=(left_x_frac, 1), entry_port=(0.5, 0))
    p.edge(ingest, queue, label="publish event", kind="amber", exit_port=(right_x_frac, 1), entry_port=(0.5, 0))
    p.edge(store, obs, label="metrics", kind="dash", exit_port=(0.5, 1), entry_port=(left_x_frac, 0))
    p.edge(queue, obs, label="traces & logs", kind="dash", exit_port=(0.5, 1), entry_port=(right_x_frac, 0))

    book.add_page(p)
    return book


def build_architecture_dfd() -> DiagramBook:
    """Example 2: architecture-classic (DFD with zones, cylinders, bus bar, ordered turns)."""
    book = DiagramBook()
    p = DiagramPage(
        "Data Flow Diagram",
        preset="architecture-classic",
        width=1380,
        height=700,
        page=True,
        grid=False,
        include_user_config=False,
    )

    p.text(24, 14, 520, 28, "Service Data Flows (DFD)", font_size=18, color="#1F4E78", bold=True, align="left")

    # Dashed trust zones (background layer; titles painted automatically on top layer)
    p.zone(24, 60, 240, 410, "Client Device", role="zone-green")
    p.zone(436, 60, 344, 410, "Core Service", role="zone")
    p.zone(860, 60, 496, 616, "Platform & External", role="zone-grey")

    # Nodes
    app = p.box(54, 125, 180, 68, ["Mobile App", "React Native"], role="user")
    ks = p.box(44, 310, 96, 86, ["Keychain", "tokens"], role="db")
    cache = p.box(152, 310, 96, 86, ["Local DB", "drafts"], role="db")

    api = p.box(468, 118, 280, 82, ["Backend API", "Python / FastAPI"], role="core")
    pg = p.box(468, 310, 108, 86, ["PostgreSQL"], role="db")
    s3 = p.box(596, 310, 108, 86, ["S3 Storage", "media"], role="db")

    idp = p.box(1136, 108, 196, 54, ["Identity Provider", "OIDC / SMS OTP"], role="ext")
    crm = p.box(1136, 196, 196, 54, ["CRM Directory", "contacts"], role="ext")
    bus = p.bus(916, 300, 84, 344, ["Kafka", "Bus"], role="comp")

    billing = p.box(1136, 316, 196, 54, ["Billing Service"], role="ext")
    notify = p.box(1136, 404, 196, 54, ["Notification Hub"], role="ext")
    search = p.box(1136, 492, 196, 54, ["Search Index"], role="ext")
    audit = p.box(1136, 580, 196, 54, ["Audit Archive"], role="ext")

    r = p.rect

    # Client <-> Core API
    y_api = r(app).cy
    p.edge(
        points=[(r(app).right, y_api), (r(api).left, y_api)],
        kind="flow",
        start="block",
        end="block",
    )
    p.edge_label(["HTTPS JSON", "orders, media, status"], (r(app).right + r(api).left) / 2, y_api, side="above")

    # Client <-> local storage
    for nid in (ks, cache):
        p.edge(points=[(r(nid).cx, r(app).bottom), (r(nid).cx, r(nid).top)], kind="flow", start="block", end="block")
    p.edge_label(["read / write"], r(app).cx, (r(app).bottom + r(ks).top) / 2 + 6, side="center")

    # Core API <-> DB & S3
    p.edge(points=[(r(pg).cx, r(api).bottom), (r(pg).cx, r(pg).top)], kind="flow", start="block", end="block")
    p.edge(points=[(r(s3).cx, r(api).bottom), (r(s3).cx, r(s3).top)], kind="dash", start="block", end="block")
    p.edge_label(["S3 API"], 0, (r(api).bottom + r(s3).top) / 2, side="center", x=r(s3).cx + 10)

    # Core API -> Identity Provider (straight horizontal line at y=cy(idp)=135)
    p.edge(
        points=[(r(api).right, r(idp).cy), (r(idp).left, r(idp).cy)],
        kind="flow",
    )
    p.edge_label(["POST verify OTP"], (860 + r(idp).left) / 2, r(idp).cy, side="above")

    # CRM Directory -> Core API (read-only GET; turns cleanly in corridor x=820)
    p.edge(
        points=[(r(crm).left, r(crm).cy), (820, r(crm).cy), (820, 178), (r(api).right, 178)],
        kind="flow",
    )
    p.edge_label(["GET read-only profile"], (860 + r(crm).left) / 2, r(crm).cy, side="above")

    # Core API <-> Kafka bus: exits right of S3 Storage (x=736 vs S3 right=704 -> 32px clean corridor!)
    kx, ky = r(api).right - 12, 520
    p.edge(
        points=[(kx, r(api).bottom), (kx, ky), (r(bus).left, ky)],
        kind="accent",
        start="block",
        end="block",
    )
    p.edge_label(["publish / consume"], (kx + r(bus).left) / 2, ky, side="above", color="#4D6100")

    # Kafka bus <-> platform services (straight horizontal taps, zero crossings)
    bus_flows = [
        (billing, "both", ["orders / receipts"]),
        (notify, "out", ["email & push"]),
        (search, "out", ["index updates"]),
        (audit, "in", ["compliance feed"]),
    ]
    for target_id, direction, lbl in bus_flows:
        ty = r(target_id).cy
        pts = [(r(bus).right, ty), (r(target_id).left, ty)]
        if direction == "in":
            pts = pts[::-1]
        p.edge(
            points=pts,
            kind="accent",
            start="block" if direction == "both" else "none",
            end="block",
        )
        p.edge_label(lbl, (r(bus).right + r(target_id).left) / 2, ty, side="above", color="#4D6100")

    # Compact legend in bottom-left whitespace
    p.legend(
        24,
        506,
        340,
        [
            ("accent", "Kafka event bus"),
            ("flow", "REST / HTTPS / SQL"),
            ("dash", "S3 object storage API"),
        ],
        title="Legend",
        footnote=[
            "Arrowhead marks write or action target;",
            "read-only GET points from source to consumer.",
        ],
    )

    book.add_page(p)
    return book


def build_slide_workflow() -> DiagramBook:
    """Example 3: slide-clean (1120x440 conference slide visual)."""
    book = DiagramBook()
    p = DiagramPage(
        "Delivery Loop",
        preset="slide-clean",
        width=1120,
        height=440,
        page=True,
        explicit_bg_rect=True,
        include_user_config=False,
    )

    steps = [
        ("01", "Observe\nworkflow", False),
        ("02", "Agree on\noutcome", False),
        ("03", "Pick smallest\nchange", False),
        ("04", "Ship to\nproduction", False),
        ("05", "Verify real\neffect", True),
    ]
    nodes: list[str] = []
    for idx, (num, label, is_accent) in enumerate(steps):
        x = 24 + idx * 218
        p.text(x, 36, 192, 32, num, font_size=18, color="#64748B", bold=True, align="center")
        nid = p.box(
            x,
            84,
            192,
            120,
            label,
            role="accent" if is_accent else "card",
            font_size=22,
            bold=is_accent,
            radius=10,
            padding=12,
            stroke_width=2.0,
        )
        nodes.append(nid)

    for src, dst in itertools.pairwise(nodes):
        p.edge(src, dst, kind="flow", stroke_width=2.5, exit_port=(1, 0.5), entry_port=(0, 0.5))

    # Feedback loop cleanly routed below all cards with explicit corridor
    p.edge(
        nodes[-1],
        nodes[0],
        kind="dash",
        stroke_width=2.5,
        exit_port=(0.5, 1),
        entry_port=(0.5, 1),
        points=[(p.rect(nodes[-1]).cx, 286), (p.rect(nodes[0]).cx, 286)],
    )
    p.edge_label(
        ["If target metric does not move, iterate"],
        560,
        286,
        side="above",
        color="#444444",
        font_size=20,
        italic=False,
        bg="#FFFFFF",
    )

    p.text(
        40,
        352,
        1040,
        40,
        "Success is measured in the user's process, not at merge.",
        font_size=24,
        color="#111111",
        bold=True,
        align="center",
    )

    book.add_page(p)
    return book


TARGETS = [
    ("event-pipeline", build_event_pipeline, 2, 15, False),
    ("architecture-dfd", build_architecture_dfd, 2, 10, False),
    ("slide-workflow", build_slide_workflow, 3, 0, True),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build, validate, and export showcase examples.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build-only", action="store_true", help="Write .drawio XML only.")
    mode.add_argument("--export-only", action="store_true", help="Re-export PNGs from existing .drawio files.")
    args = parser.parse_args(argv)

    for stem, builder, scale, border, embed in TARGETS:
        drawio_file = HERE / f"{stem}.drawio"
        if not args.export_only:
            builder().write(drawio_file)
            print(f"Built: {drawio_file}")

        issues = validate_drawio.validate_file(drawio_file, check_no_yo=True)
        for issue in issues:
            print(issue.format(), file=sys.stderr if issue.severity == "ERROR" else sys.stdout)
        if any(i.severity == "ERROR" for i in issues):
            return 1

        if not args.build_only:
            out_png = HERE / f"{stem}.png"
            drawio_export.export_drawio(
                drawio_file,
                output=out_png,
                formats=["png"],
                page_index=1,
                scale=scale,
                border=border,
                embed_diagram=embed,
            )
            print(f"Exported: {out_png}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
