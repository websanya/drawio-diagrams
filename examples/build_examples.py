#!/usr/bin/env python3
"""Build, validate, and export the three example diagrams for the README and tests.

Demonstrates all three built-in presets:
  1. event-pipeline.drawio: pastel-technical (default)
  2. architecture-dfd.drawio: architecture-classic with zones, bus bar, and legend
  3. slide-workflow.drawio: slide-clean on an 1120 by 440 px conference slide canvas

Supports --build-only and --export-only so manual edits in Draw.io Desktop
can be re-exported without overwriting XML.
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


def build_event_pipeline(preset: str = "pastel-technical") -> DiagramBook:
    """Example 1: event pipeline vertical guide (preset configurable)."""
    book = DiagramBook()
    p = DiagramPage(
        "Event Pipeline",
        preset=preset,
        width=800,
        height=712,
        page=True,
        include_user_config=False,
    )
    p.header("Order event pipeline", x=40, y=22, w=720)

    # Full-width cards span x=40..760 (w=720); split cards sit at cx=210 and cx=590.
    # Exit/entry fractions (210-40)/720 and (590-40)/720 produce vertical lines without bends.
    left_x_frac = round((210 - 40) / 720, 4)
    right_x_frac = round((590 - 40) / 720, 4)

    edge_gw = p.card(
        40,
        82,
        720,
        94,
        "API gateway",
        "Terminates TLS, validates JWT tokens, and enforces per-client rate limits",
        role="purple",
    )
    ingest = p.card(
        40,
        238,
        720,
        94,
        "Ingestion service",
        "Validates the schema, assigns an idempotency key, and writes to the durable log",
        role="blue",
    )
    store = p.card(
        40,
        410,
        340,
        116,
        "Primary PostgreSQL store",
        "Transactional ledger and state\nRead replicas serve dashboards",
        role="teal",
    )
    queue = p.card(
        420,
        410,
        340,
        116,
        "Async workers",
        "Webhooks, invoice PDFs, retries\nDead-letter queue after 5 attempts",
        role="amber",
    )
    obs = p.card(
        40,
        594,
        720,
        88,
        "Metrics, logs, and traces",
        "Exports structured logs and OTLP spans with no PII fields",
        role="slate",
    )

    p.edge(edge_gw, ingest, label="HTTPS JSON", kind="purple", exit_port=(0.5, 1), entry_port=(0.5, 0))
    p.edge(ingest, store, label="SQL write", kind="teal", exit_port=(left_x_frac, 1), entry_port=(0.5, 0))
    p.edge(ingest, queue, label="publish event", kind="amber", exit_port=(right_x_frac, 1), entry_port=(0.5, 0))
    p.edge(store, obs, label="metrics", kind="dash", exit_port=(0.5, 1), entry_port=(left_x_frac, 0))
    p.edge(queue, obs, label="traces and logs", kind="dash", exit_port=(0.5, 1), entry_port=(right_x_frac, 0))

    book.add_page(p)
    return book


def build_architecture_dfd() -> DiagramBook:
    """Example 2: architecture-classic DFD with zones, cylinders, and a bus bar."""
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

    p.text(24, 14, 520, 28, "Service data flows", font_size=18, color="#1F4E78", bold=True, align="left")

    # Dashed trust zones on the background layer; titles render on the top layer.
    p.zone(24, 60, 240, 410, "Client device", role="zone-green")
    p.zone(436, 60, 344, 410, "Core service", role="zone")
    p.zone(860, 60, 496, 616, "Platform and external", role="zone-grey")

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

    # Client and core API
    y_api = r(app).cy
    p.edge(
        points=[(r(app).right, y_api), (r(api).left, y_api)],
        kind="flow",
        start="block",
        end="block",
    )
    p.edge_label(["HTTPS JSON", "orders, media, status"], (r(app).right + r(api).left) / 2, y_api, side="above")

    # Client and local storage
    for nid in (ks, cache):
        p.edge(points=[(r(nid).cx, r(app).bottom), (r(nid).cx, r(nid).top)], kind="flow", start="block", end="block")
    p.edge_label(["read / write"], r(app).cx, (r(app).bottom + r(ks).top) / 2 + 6, side="center")

    # Core API, database, and object storage
    p.edge(points=[(r(pg).cx, r(api).bottom), (r(pg).cx, r(pg).top)], kind="flow", start="block", end="block")
    p.edge(points=[(r(s3).cx, r(api).bottom), (r(s3).cx, r(s3).top)], kind="dash", start="block", end="block")
    p.edge_label(["S3 API"], 0, (r(api).bottom + r(s3).top) / 2, side="center", x=r(s3).cx + 10)

    # Core API to identity provider
    p.edge(
        points=[(r(api).right, r(idp).cy), (r(idp).left, r(idp).cy)],
        kind="flow",
    )
    p.edge_label(["POST verify OTP"], (860 + r(idp).left) / 2, r(idp).cy, side="above")

    # CRM directory to core API (read-only GET turns in corridor x=820)
    p.edge(
        points=[(r(crm).left, r(crm).cy), (820, r(crm).cy), (820, 178), (r(api).right, 178)],
        kind="flow",
    )
    p.edge_label(["GET read-only profile"], (860 + r(crm).left) / 2, r(crm).cy, side="above")

    # Core API to Kafka bus through the 32 px corridor right of S3 Storage (x=736 vs S3 right=704)
    kx, ky = r(api).right - 12, 520
    p.edge(
        points=[(kx, r(api).bottom), (kx, ky), (r(bus).left, ky)],
        kind="accent",
        start="block",
        end="block",
    )
    p.edge_label(["publish / consume"], (kx + r(bus).left) / 2, ky, side="above", color="#4D6100")

    # Kafka bus to platform services
    bus_flows = [
        (billing, "both", ["orders / receipts"]),
        (notify, "out", ["email and push"]),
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

    # Legend in bottom-left whitespace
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
            "Arrows point to write targets,",
            "or from source to consumer on GET.",
        ],
    )

    book.add_page(p)
    return book


def build_slide_workflow() -> DiagramBook:
    """Example 3: slide-clean conference slide diagram."""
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
        ("Observe\nworkflow", False),
        ("Agree on\noutcome", False),
        ("Pick smallest\nchange", False),
        ("Ship to\nproduction", False),
        ("Measure\neffect", True),
    ]
    nodes: list[str] = []
    for idx, (label, is_accent) in enumerate(steps):
        x = 24 + idx * 218
        nid = p.box(
            x,
            110,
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

    # Feedback loop routed below all cards in an explicit corridor
    p.edge(
        nodes[-1],
        nodes[0],
        kind="dash",
        stroke_width=2.5,
        exit_port=(0.5, 1),
        entry_port=(0.5, 1),
        points=[(p.rect(nodes[-1]).cx, 318), (p.rect(nodes[0]).cx, 318)],
    )
    p.edge_label(
        ["Repeat if target metric does not move"],
        560,
        318,
        side="above",
        color="#444444",
        font_size=20,
        italic=False,
        bg="#FFFFFF",
    )

    book.add_page(p)
    return book


TARGETS = [
    ("event-pipeline", build_event_pipeline, 2, 15, False),
    ("editorial-light", lambda: build_event_pipeline("editorial-light"), 2, 15, False),
    ("editorial-dark", lambda: build_event_pipeline("editorial-dark"), 2, 15, False),
    ("architecture-dfd", build_architecture_dfd, 2, 10, False),
    ("slide-workflow", build_slide_workflow, 3, 0, True),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build, validate, and export the example diagrams.")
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
