#!/usr/bin/env python3
"""Build, validate, and export example diagrams for the README, site gallery, and tests.

Demonstrates all five built-in presets and all three v1.2 notation modules:
  1. event-pipeline.drawio: pastel-technical (default)
  2. editorial-light.drawio & editorial-dark.drawio: paired light/dark themes
  3. architecture-dfd.drawio: architecture-classic with four trust zones, bus bar, and legend
  4. slide-workflow.drawio: slide-clean on a 1120 by 380 px conference slide canvas
  5. c4-containers.drawio: C4 Level 2 container diagram in editorial-light
  6. order-sequence.drawio: UML sequence diagram with alt/else frames and activation bars
  7. commerce-er.drawio: ER / Crow's Foot schema generated from PostgreSQL DDL in editorial-dark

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

import ddl_to_drawio
import drawio_export
import validate_drawio
from drawio_kit import C4Diagram, DiagramBook, DiagramPage, ERDiagram, SequenceDiagram


def build_event_pipeline(preset: str = "pastel-technical") -> DiagramBook:
    """Example 1: transactional outbox event pipeline (preset configurable)."""
    book = DiagramBook()
    p = DiagramPage(
        "Event Pipeline",
        preset=preset,
        width=920,
        height=780,
        page=True,
        include_user_config=False,
    )
    p.header(
        "Order event pipeline",
        subtitle="Transactional outbox pattern with OTLP observability",
        x=80,
        y=20,
        w=760,
    )

    # Full-width cards span x=80..840 (w=760). Outer telemetry corridors run at
    # x=36 (left) and x=884 (right) so dashed OTLP lines never cross card edges.
    # Split cards (w=316 each) sit at x=80..396 (cx=238) and x=524..840 (cx=682),
    # leaving a generous 128px central gap for the "relay event" arrow shaft + head.
    left_x_frac = round((238 - 80) / 760, 4)
    right_x_frac = round((682 - 80) / 760, 4)

    gw = p.card(
        80,
        100,
        760,
        86,
        "API gateway",
        "Terminates TLS, validates JWT tokens, and enforces per-client rate limits",
        role="purple",
    )
    ingest = p.card(
        80,
        262,
        760,
        86,
        "Ingestion service",
        "Validates schema, checks idempotency key, writes transactional outbox",
        role="blue",
    )
    store = p.card(
        80,
        424,
        316,
        110,
        "PostgreSQL + outbox",
        "Transactional ledger and outbox table\nRead replicas serve product queries",
        role="teal",
    )
    queue = p.card(
        524,
        424,
        316,
        110,
        "Event broker & workers",
        "Durable queue, retries, DLQ (5x)\nWebhooks and invoice PDFs",
        role="amber",
    )
    obs = p.card(
        80,
        624,
        760,
        88,
        "Observability (OTLP)",
        "Collects metrics, structured logs, and traces with no PII fields",
        role="slate",
    )

    # Request path: gateway -> ingestion (single vertical, no bends).
    p.edge(gw, ingest, label="HTTPS JSON", kind="purple", exit_port=(0.5, 1), entry_port=(0.5, 0))

    # Transactional outbox path: ingestion writes SQL + outbox in one transaction;
    # a relay publishes to the broker. NO dual-write edge from ingestion to workers.
    p.edge(ingest, store, label="SQL + outbox", kind="teal", exit_port=(left_x_frac, 1), entry_port=(0.5, 0))
    p.edge(
        store, queue, label="relay event", kind="amber", exit_port=(1, 0.5), entry_port=(0, 0.5), label_padding=(3, 6)
    )

    # Telemetry dashed edges routed through clean corridors (zero crossings).
    p.edge(
        gw,
        obs,
        label="OTLP",
        kind="dash",
        exit_port=(0, 0.5),
        entry_port=(0, 0.5),
        points=[(36, 143), (36, 668)],
    )
    p.edge(
        ingest,
        obs,
        label="OTLP",
        kind="dash",
        exit_port=(1, 0.5),
        entry_port=(1, 0.5),
        points=[(884, 305), (884, 668)],
    )
    p.edge(store, obs, label="DB metrics", kind="dash", exit_port=(0.5, 1), entry_port=(left_x_frac, 0))
    p.edge(queue, obs, label="worker traces & logs", kind="dash", exit_port=(0.5, 1), entry_port=(right_x_frac, 0))

    book.add_page(p)
    return book


def build_architecture_dfd() -> DiagramBook:
    """Example 2: architecture-classic DFD with four trust zones, a bus bar, and a legend."""
    book = DiagramBook()
    p = DiagramPage(
        "Data Flow Diagram",
        preset="architecture-classic",
        width=1460,
        height=760,
        page=True,
        grid=False,
        include_user_config=False,
    )

    p.text(24, 16, 560, 36, "Service data flows", font_size=24, color="#1F4E78", bold=True, align="left")

    # Dashed trust zones on the background layer; titles render on the top layer.
    # Four separate boundaries: external SaaS (top right) is NEVER mixed with
    # the internal Kafka platform (bottom right).
    p.zone(24, 64, 240, 404, "Client device", role="zone-green")
    p.zone(376, 64, 328, 404, "Core service", role="zone")
    p.zone(820, 64, 616, 196, "External systems", role="zone-grey")
    p.zone(820, 286, 616, 446, "Internal platform", role="zone")

    # Client device zone
    app = p.box(54, 125, 180, 68, ["Mobile App", "React Native"], role="user")
    ks = p.box(44, 310, 96, 86, ["Keychain", "tokens"], role="db")
    cache = p.box(152, 310, 96, 86, ["Local DB", "drafts"], role="db")

    # Core service zone
    api = p.box(404, 124, 284, 80, ["Backend API", "Python / FastAPI"], role="core")
    pg = p.box(404, 312, 116, 86, ["PostgreSQL"], role="db")
    s3 = p.box(548, 312, 108, 86, ["S3 Storage", "media"], role="db")

    # External systems zone (top right)
    idp = p.box(1160, 104, 230, 56, ["Identity Provider", "OIDC / SMS OTP"], role="ext")
    crm = p.box(1160, 184, 230, 56, ["CRM Directory", "contacts"], role="ext")

    # Internal platform zone (bottom right)
    bus = p.bus(864, 336, 88, 366, ["Kafka", "Bus"], role="highlight")
    billing = p.box(1160, 346, 230, 56, ["Billing Service"], role="ext")
    notify = p.box(1160, 432, 230, 56, ["Notification Hub"], role="ext")
    search = p.box(1160, 518, 230, 56, ["Search Index"], role="ext")
    audit = p.box(1160, 604, 230, 56, ["Audit Archive"], role="ext")

    r = p.rect

    # Mobile App <-> Backend API
    y_api = r(app).cy
    p.edge(
        points=[(r(app).right, y_api), (r(api).left, y_api)],
        kind="flow",
        start="block",
        end="block",
    )
    p.edge_label(["HTTPS JSON", "orders & media"], (r(app).right + r(api).left) / 2, y_api, side="above", pad_x=6)

    # Mobile App <-> local storage; label has no background so it never patches
    # over the green trust zone.
    for nid in (ks, cache):
        p.edge(points=[(r(nid).cx, r(app).bottom), (r(nid).cx, r(nid).top)], kind="flow", start="block", end="block")
    p.edge_label(["read / write"], r(app).cx, (r(app).bottom + r(ks).top) / 2 + 6, side="center", bg=None)

    # Backend API <-> PostgreSQL and S3 (object storage is a dash)
    p.edge(points=[(r(pg).cx, r(api).bottom), (r(pg).cx, r(pg).top)], kind="flow", start="block", end="block")
    p.edge(points=[(r(s3).cx, r(api).bottom), (r(s3).cx, r(s3).top)], kind="dash", start="block", end="block")
    p.edge_label(["S3 API"], r(s3).cx, (r(api).bottom + r(s3).top) / 2, side="center")

    # Backend API <-> Identity Provider: bidirectional request + response at y=132.
    p.edge(
        points=[(r(api).right, r(idp).cy), (r(idp).left, r(idp).cy)],
        kind="flow",
        start="block",
        end="block",
    )
    p.edge_label(["OTP verify / claims"], (840 + 1160) / 2, r(idp).cy, side="above")

    # CRM Directory -> Backend API: read-only GET routed through the x=764 corridor,
    # which never meets the Kafka corridor at x=676/704..820.
    p.edge(
        points=[(r(crm).left, r(crm).cy), (764, r(crm).cy), (764, 184), (r(api).right, 184)],
        kind="flow",
        start="none",
        end="block",
    )
    p.edge_label(["profile data (GET)"], (840 + 1160) / 2, r(crm).cy, side="above")

    # Backend API <-> Kafka bus: exits API bottom at x=676 (inside API width,
    # 20 px right of S3), drops to y=519, then runs to the bus. The 2-line label
    # stays strictly inside the 704..820 corridor with zero zone border overlap.
    p.edge(
        points=[(676, r(api).bottom), (676, 519), (r(bus).left, 519)],
        kind="accent",
        start="block",
        end="block",
    )
    p.edge_label(["publish /", "consume"], 762, 519, side="above", color="#4D6100", pad_x=6)

    # Kafka bus to internal platform services (labels between bus right x=952
    # and service left x=1160). Audit Archive is direction="out": the bus
    # publishes the compliance feed, it does not receive it.
    bus_flows = [
        (billing, "both", ["orders / receipts"]),
        (notify, "out", ["email & push"]),
        (search, "out", ["index updates"]),
        (audit, "out", ["compliance feed"]),
    ]
    for target_id, direction, lbl in bus_flows:
        ty = r(target_id).cy
        p.edge(
            points=[(r(bus).right, ty), (r(target_id).left, ty)],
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
            "Arrows show data flow direction;",
            "bidirectional = request + response.",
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
        height=380,
        page=True,
        explicit_bg_rect=True,
        include_user_config=False,
    )

    steps = [
        ("1. Observe\nworkflow", False),
        ("2. Agree on\noutcome", False),
        ("3. Pick smallest\nchange", False),
        ("4. Ship to\nproduction", False),
        ("5. Measure\neffect", True),
    ]
    nodes: list[str] = []
    for idx, (label, is_accent) in enumerate(steps):
        x = 26 + idx * 222
        nid = p.box(
            x,
            72,
            180,
            124,
            label,
            role="accent" if is_accent else "card",
            font_size=18,
            bold=is_accent,
            radius=10,
            padding=10,
            stroke_width=2.0,
        )
        nodes.append(nid)

    for src, dst in itertools.pairwise(nodes):
        p.edge(src, dst, kind="flow", stroke_width=2.5, exit_port=(1, 0.5), entry_port=(0, 0.5))

    # Feedback loop routed below all cards in an explicit corridor at y=296
    p.edge(
        nodes[-1],
        nodes[0],
        kind="dash",
        stroke_width=2.5,
        exit_port=(0.5, 1),
        entry_port=(0.5, 1),
        points=[(p.rect(nodes[-1]).cx, 296), (p.rect(nodes[0]).cx, 296)],
    )
    p.edge_label(
        ["Repeat cycle if target metric does not improve"],
        560,
        296,
        side="above",
        color="#444444",
        font_size=18,
        italic=False,
        bg="#FFFFFF",
    )

    book.add_page(p)
    return book


def build_c4_containers() -> DiagramBook:
    """Example 5: C4 Level 2 Container diagram in editorial-light."""
    book = DiagramBook()
    c4 = C4Diagram(
        "Storefront C4 Containers",
        preset="editorial-light",
        width=1680,
        height=740,
        id_seed="example-c4-containers",
        include_user_config=False,
    )
    c4.header("Storefront Platform", "C4 Level 2 container view", "C4 CONTAINER", x=36, y=20, w=1608)

    customer = c4.person(36, 188, 206, 118, "Customer", "Browses catalog\nand submits orders")
    c4.boundary(320, 118, 978, 584, "Storefront Platform", kind="Software System")

    web = c4.container(350, 188, 210, 118, "Web App", "Next.js / React", "Storefront UI and\ncheckout pages")
    api = c4.container(1038, 188, 230, 118, "Order API", "Go / HTTP", "Validates carts,\ncreates orders")
    broker = c4.container(
        350,
        490,
        210,
        118,
        "Message Broker",
        "RabbitMQ",
        "Durable event queues\nand dead-letter routing",
        queue=True,
    )
    worker = c4.container(700, 490, 210, 118, "Fulfillment Worker", "Go / AMQP", "Sends receipts and\nshipping labels")
    db = c4.container(1038, 476, 230, 144, "Orders DB", "PostgreSQL 18", "Orders and ledger", database=True)
    psp = c4.system(1444, 188, 200, 118, "Payment PSP", "Card authorization\nand webhooks", external=True)

    c4.rel(customer, web, "Uses", "HTTPS", exit_port=(1, 0.5), entry_port=(0, 0.5), label_bg="#F8F4EC")
    c4.rel(web, api, "Places orders", "JSON/HTTPS", exit_port=(1, 0.5), entry_port=(0, 0.5))
    c4.rel(api, psp, "Authorizes card", "HTTPS", exit_port=(1, 0.28), entry_port=(0, 0.28), label_bg="#F8F4EC")
    c4.rel(psp, api, "Payment webhook", "HTTPS", exit_port=(0, 0.72), entry_port=(1, 0.72), label_bg="#F8F4EC")
    c4.rel(api, db, "Reads & writes", "SQL/TLS", exit_port=(0.5, 1), entry_port=(0.5, 0))
    c4.rel(
        api,
        broker,
        "Publishes OrderPaid",
        "AMQP",
        dashed=True,
        exit_port=(0.2, 1),
        entry_port=(0.5, 0),
        points=[(1084, 392), (455, 392)],
    )
    c4.rel(broker, worker, "Consumes event", "AMQP", dashed=True, exit_port=(1, 0.5), entry_port=(0, 0.5))
    c4.rel(worker, db, "Updates status", "SQL/TLS", exit_port=(1, 0.5), entry_port=(0, 0.5))

    c4.legend(
        36,
        508,
        230,
        title="C4 Legend",
        elements=[
            ("person", "Person"),
            ("container", "Container"),
            ("queue", "Message Broker"),
            ("database", "Database"),
            ("external", "External System"),
        ],
    )

    book.add_page(c4.page)
    return book


def build_order_sequence() -> DiagramBook:
    """Example 6: UML Sequence diagram built with SequenceDiagram."""
    seq = SequenceDiagram(
        "Checkout payment flow",
        preset="pastel-technical",
        subtitle="Idempotent card authorization with safe retry branch",
        max_page_height=1500,
        step_y=50,
        id_seed="example-order-sequence",
        include_user_config=False,
    )
    # db sits before psp so api<->db exchanges never cross the psp lifeline.
    seq.actor("client", "Web Client", role="purple")
    seq.actor("api", "Order API", role="blue")
    seq.actor("db", "Orders DB", role="teal")
    seq.actor("psp", "Payment PSP", role="amber")

    seq.message("client", "api", "POST /orders (Idempotency-Key)", activate_target=True)
    seq.message("api", "db", "UPSERT order (Idempotency-Key)", activate_target=True)
    seq.message("db", "api", "order_id (pending)", reply=True, deactivate_source=True)
    seq.message("api", "psp", "POST /authorize (amount, key)", activate_target=True)

    seq.begin_frame("alt", "[authorized]")
    seq.message("psp", "api", "200 OK (tx_id)", reply=True, deactivate_source=True)
    seq.message("api", "db", "UPDATE status=paid, tx_id", activate_target=True)
    seq.message("db", "api", "committed", reply=True, deactivate_source=True)
    seq.message("api", "client", "201 Created (order_id)", reply=True, deactivate_source=True)

    seq.else_section("[declined]")
    seq.message("psp", "api", "402 Declined", reply=True, deactivate_source=True)
    seq.message("api", "db", "UPDATE status=failed", activate_target=True)
    seq.message("db", "api", "committed", reply=True, deactivate_source=True)
    seq.message("api", "client", "402 Payment Required", reply=True, deactivate_source=True)

    seq.else_section("[PSP timeout]")
    seq.message("api", "api", "timeout after 5s")
    seq.note("api", "Keep pending state for\nsafe retry & reconciliation", side="right")
    seq.message("api", "client", "202 Accepted (Retry-After)", reply=True, deactivate_source=True)
    seq.end_frame()

    return seq.build_book()


_COMMERCE_DDL = """
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL REFERENCES customers(id),
    total_cents BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE products (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    price_cents BIGINT NOT NULL,
    currency CHAR(3) NOT NULL
);

CREATE TABLE payments (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    idempotency_key VARCHAR(64) NOT NULL UNIQUE,
    amount_cents BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    status TEXT NOT NULL,
    provider_ref TEXT
);

CREATE TABLE order_items (
    order_id UUID NOT NULL REFERENCES orders(id),
    product_id UUID NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price_cents BIGINT NOT NULL,
    PRIMARY KEY (order_id, product_id)
);
"""


def build_commerce_er() -> DiagramBook:
    """Example 7: ER / Crow's Foot diagram parsed from PostgreSQL DDL in editorial-dark."""
    tables, relations = ddl_to_drawio.parse_ddl(_COMMERCE_DDL)
    return ERDiagram.build_from_tables(
        "Commerce relational schema",
        tables,
        relations,
        preset="editorial-dark",
        subtitle="Generated from PostgreSQL DDL with Crow's Foot cardinality",
        cols=3,
        include_legend=True,
        id_seed="example-commerce-er",
        include_user_config=False,
    )


TARGETS = [
    ("event-pipeline", build_event_pipeline, 2, 15, True, None),
    ("editorial-light", lambda: build_event_pipeline("editorial-light"), 2, 15, True, None),
    ("editorial-dark", lambda: build_event_pipeline("editorial-dark"), 2, 15, True, None),
    ("architecture-dfd", build_architecture_dfd, 2, 10, True, None),
    ("slide-workflow", build_slide_workflow, 3, 0, True, None),
    ("c4-containers", build_c4_containers, 2, 15, True, "c4"),
    ("order-sequence", build_order_sequence, 2, 15, True, "sequence"),
    ("commerce-er", build_commerce_er, 2, 15, True, "er"),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build, validate, and export the example diagrams.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build-only", action="store_true", help="Write .drawio XML only.")
    mode.add_argument("--export-only", action="store_true", help="Re-export PNGs from existing .drawio files.")
    args = parser.parse_args(argv)

    for stem, builder, scale, border, embed, notation in TARGETS:
        drawio_file = HERE / f"{stem}.drawio"
        if not args.export_only:
            builder().write(drawio_file)
            print(f"Built: {drawio_file}")

        issues = validate_drawio.validate_file(drawio_file, check_no_yo=True, check_contrast=True, notation=notation)
        for issue in issues:
            print(issue.format(), file=sys.stderr if issue.severity == "ERROR" else sys.stdout)
        if any(i.severity in ("ERROR", "WARNING") for i in issues):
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
