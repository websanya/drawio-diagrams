"""Unit tests for modular notation helpers (C4, Sequence, ER) and ddl_to_drawio.py."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/drawio-diagrams/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ddl_to_drawio
import drawio_kit
import validate_drawio
from notations import C4Diagram, ERColumn, ERDiagram, ERTable, SequenceDiagram


class NotationTests(unittest.TestCase):
    def setUp(self) -> None:
        env_patch = mock.patch.dict(os.environ, {"DRAWIO_IGNORE_USER_PRESETS": "1"})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_lazy_reexports_from_drawio_kit(self) -> None:
        self.assertIs(drawio_kit.C4Diagram, C4Diagram)
        self.assertIs(drawio_kit.SequenceDiagram, SequenceDiagram)
        self.assertIs(drawio_kit.ERColumn, ERColumn)
        self.assertIs(drawio_kit.ERTable, ERTable)
        self.assertIs(drawio_kit.ERDiagram, ERDiagram)
        with self.assertRaises(AttributeError):
            _ = drawio_kit.NonExistentNotation

    def test_c4_diagram_all_presets_pass_strict_c4_validation(self) -> None:
        for preset in ("pastel-technical", "editorial-light", "editorial-dark", "architecture-classic", "slide-clean"):
            book = drawio_kit.DiagramBook()
            c4 = C4Diagram(
                f"C4-{preset}",
                preset=preset,
                width=1200,
                height=720,
                id_seed=f"c4-{preset}",
                include_user_config=False,
            )
            c4.header("Commerce platform", "C4 container overview", "C4 L2")
            user = c4.person(40, 210, 210, 120, "Customer", "Places orders")
            c4.boundary(310, 110, 560, 490, "Commerce", kind="Software System")
            web = c4.container(340, 160, 220, 110, "Web App", "Next.js", "Storefront UI")
            api = c4.container(610, 160, 230, 110, "Order API", "Go / HTTP", "Checkout service")
            db = c4.container(610, 420, 230, 130, "Orders DB", "PostgreSQL 18", "Ledger", database=True)
            psp = c4.system(930, 160, 220, 110, "Payment PSP", "Card capture", external=True)

            c4.rel(user, web, "Uses", "HTTPS", exit_port=(1, 0.5), entry_port=(0, 0.5))
            c4.rel(web, api, "Submits order", "JSON/HTTPS", exit_port=(1, 0.5), entry_port=(0, 0.5))
            c4.rel(api, db, "Reads and writes", "SQL/TLS", exit_port=(0.5, 1), entry_port=(0.5, 0))
            c4.rel(api, psp, "Charges card", "HTTPS", dashed=True, exit_port=(1, 0.5), entry_port=(0, 0.5))
            c4.legend(40, 510, 240)
            with self.assertRaises(ValueError):
                c4.rel(web, api, "   ")

            book.add_page(c4.page)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / f"c4-{preset}.drawio"
                book.write(path)
                issues = validate_drawio.validate_file(path, check_no_yo=True, notation="c4")
                self.assertEqual(issues, [], f"{preset}: {[i.format() for i in issues]}")

    def test_sequence_diagram_frames_bars_notes_and_pagination(self) -> None:
        seq = SequenceDiagram(
            "Payment flow",
            preset="pastel-technical",
            subtitle="Checkout with retry branch",
            max_page_height=540,
            id_seed="pay-seq",
            include_user_config=False,
        )
        seq.actor("client", "Web Client", role="purple")
        seq.actor("api", "Order API", role="blue")
        seq.actor("psp", "Payment PSP", role="amber")
        seq.actor("db", "Orders DB", role="teal")

        seq.message("client", "api", "POST /orders (Idempotency-Key)", activate_target=True)
        seq.message("api", "api", "Validate cart total")
        seq.message("api", "db", "INSERT pending order", activate_target=True)
        seq.message("db", "api", "order_id", reply=True, deactivate_source=True)
        seq.message("api", "psp", "authorize(amount, key)", activate_target=True)

        seq.begin_frame("alt", "[authorized]")
        seq.message("psp", "api", "200 OK (tx_id)", reply=True)
        seq.message("api", "db", "UPDATE status=paid")
        seq.message("api", "client", "201 Created", reply=True)
        seq.else_section("[declined or timeout]")
        seq.message("psp", "api", "402 / 504 error", reply=True, deactivate_source=True)
        seq.note("api", "Keep pending state\nfor safe retry", side="right")
        seq.message("api", "client", "402 Payment Required", reply=True, deactivate_source=True)
        seq.end_frame()

        book = seq.build_book()
        self.assertGreaterEqual(len(book.pages), 2)
        self.assertTrue(book.pages[0].name.endswith("(1/2)") or "(1/" in book.pages[0].name)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "payment-seq.drawio"
            book.write(path)
            issues = validate_drawio.validate_file(path, check_no_yo=True, notation="sequence")
            self.assertEqual(issues, [], f"Sequence issues: {[i.format() for i in issues]}")

        # Unclosed frame raises ValueError cleanly.
        bad = SequenceDiagram("Broken", include_user_config=False)
        bad.actor("a", "A")
        bad.begin_frame("opt", "[x]")
        with self.assertRaises(ValueError):
            bad.build_book()

    def test_ddl_to_drawio_parse_and_cli_strict(self) -> None:
        sql = """
        -- Commerce schema sample
        CREATE TABLE public.customers (
            id UUID PRIMARY KEY,
            email VARCHAR(255) NOT NULL UNIQUE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL
        );

        /* Orders table with inline and table-level constraints */
        CREATE TABLE public.orders (
            id UUID PRIMARY KEY,
            customer_id UUID NOT NULL REFERENCES public.customers(id),
            total_amount NUMERIC(10, 2) NOT NULL,
            coupon_code TEXT,
            status TEXT NOT NULL
        );

        CREATE TABLE public.products (
            id UUID PRIMARY KEY,
            sku VARCHAR(64) NOT NULL UNIQUE,
            price NUMERIC(10, 2) NOT NULL
        );

        CREATE TABLE public.order_items (
            order_id UUID NOT NULL,
            product_id UUID NOT NULL,
            quantity INTEGER NOT NULL,
            PRIMARY KEY (order_id, product_id),
            CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES public.orders(id),
            CONSTRAINT fk_item_product FOREIGN KEY (product_id) REFERENCES public.products(id)
        );

        CREATE TABLE public.payments (
            id UUID PRIMARY KEY,
            order_id UUID NOT NULL UNIQUE,
            paid_amount NUMERIC(10, 2) NOT NULL,
            provider_ref TEXT
        );

        ALTER TABLE ONLY public.payments
            ADD CONSTRAINT fk_payment_order FOREIGN KEY (order_id) REFERENCES public.orders(id);
        """
        warnings: list[str] = []
        tables, relations = ddl_to_drawio.parse_ddl(sql, warnings=warnings)
        self.assertEqual(warnings, [])
        self.assertEqual([t.name for t in tables], ["customers", "orders", "products", "order_items", "payments"])
        self.assertEqual(len(relations), 4)
        # ALTER TABLE FK must attach fk badge back to payments.order_id and derive 0..1 -> 1 (UNIQUE NOT NULL).
        pay_rel = next(r for r in relations if r[0].endswith("payments"))
        self.assertEqual(pay_rel, ("public.payments", "public.orders", "0..1", "1", "order_id"))
        pay_tbl = next(t for t in tables if t.name == "payments")
        self.assertEqual(next(c for c in pay_tbl.columns if c.name == "order_id").fk, "public.orders")

        with tempfile.TemporaryDirectory() as tmp:
            sql_path = Path(tmp) / "commerce.sql"
            out_path = Path(tmp) / "commerce.drawio"
            sql_path.write_text(sql, encoding="utf-8")
            rc = ddl_to_drawio.main(
                [
                    str(sql_path),
                    "-o",
                    str(out_path),
                    "--preset",
                    "editorial-dark",
                    "--cols",
                    "3",
                    "--id-seed",
                    "commerce-er",
                    "--strict-warnings",
                ]
            )
            self.assertEqual(rc, 0)
            issues = validate_drawio.validate_file(out_path, check_no_yo=True, notation="er")
            self.assertEqual(issues, [], f"ER issues: {[i.format() for i in issues]}")

    def test_ddl_pg_dump_edge_cases_multischema_self_fk_and_escapes(self) -> None:
        pg_dump_sql = """
        CREATE TABLE auth.users (
            id UUID NOT NULL,
            email TEXT NOT NULL,
            note TEXT DEFAULT 'C:\\' CHECK (note IS NOT NULL)
        );
        CREATE TABLE public.users (
            id UUID NOT NULL,
            auth_user_id UUID NOT NULL,
            key TEXT NOT NULL,
            parent_id UUID
        );
        ALTER TABLE ONLY auth.users
            ADD CONSTRAINT auth_users_pkey PRIMARY KEY (id);
        ALTER TABLE ONLY auth.users
            ADD CONSTRAINT auth_users_email_key UNIQUE (email);
        ALTER TABLE ONLY public.users
            ADD CONSTRAINT public_users_pkey PRIMARY KEY (id);
        ALTER TABLE ONLY public.users
            ADD CONSTRAINT fk_public_auth FOREIGN KEY (auth_user_id) REFERENCES auth.users(id);
        ALTER TABLE ONLY public.users
            ADD CONSTRAINT fk_public_parent FOREIGN KEY (parent_id) REFERENCES public.users(id);
        """
        warnings: list[str] = []
        tables, relations = ddl_to_drawio.parse_ddl(pg_dump_sql, warnings=warnings)
        self.assertEqual(warnings, [])
        self.assertEqual([(t.schema, t.name) for t in tables], [("auth", "users"), ("public", "users")])
        auth_cols = {c.name: c for c in tables[0].columns}
        pub_cols = {c.name: c for c in tables[1].columns}
        self.assertTrue(auth_cols["id"].pk and not auth_cols["id"].nullable)
        self.assertTrue(auth_cols["email"].unique)
        # CHECK (note IS NOT NULL) must not falsely mark note as NOT NULL.
        self.assertTrue(auth_cols["note"].nullable)
        # Column literally named "key" must not be dropped as a MySQL KEY index.
        self.assertIn("key", pub_cols)
        self.assertEqual(len(relations), 2)
        self.assertIn(("public.users", "auth.users", "0..*", "1", "auth_user_id"), relations)
        self.assertIn(("public.users", "public.users", "0..*", "0..1", "parent_id"), relations)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pg_dump.drawio"
            book = ERDiagram.build_from_tables(
                "Multi-schema pg_dump",
                tables,
                relations,
                preset="pastel-technical",
                id_seed="pgdump",
                include_user_config=False,
            )
            book.write(out)
            issues = validate_drawio.validate_file(out, check_no_yo=True, notation="er")
            self.assertEqual(issues, [], f"pg_dump issues: {[i.format() for i in issues]}")

    def test_export_only_allows_desktop_reordered_edges_and_no_routing_checks_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "hand_edited.drawio"
            target.write_text(
                """<?xml version="1.0" encoding="utf-8"?>
                <mxfile host="Electron" compressed="false">
                  <diagram id="AbCdEfGhIjKlMnOpQr78" name="Edited">
                    <mxGraphModel page="1" pageWidth="600" pageHeight="300">
                      <root>
                        <mxCell id="0"/>
                        <mxCell id="1" parent="0"/>
                        <mxCell id="AbCdEfGhIjKlMnOpQr78-1" value="A" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                          <mxGeometry x="40" y="80" width="120" height="60" as="geometry"/>
                        </mxCell>
                        <mxCell id="AbCdEfGhIjKlMnOpQr78-2" value="B" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                          <mxGeometry x="340" y="80" width="120" height="60" as="geometry"/>
                        </mxCell>
                        <mxCell id="AbCdEfGhIjKlMnOpQr78-3" value="added in Desktop" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr78-1" target="AbCdEfGhIjKlMnOpQr78-2" style="edgeStyle=orthogonalEdgeStyle;endArrow=block;">
                          <mxGeometry relative="1" as="geometry"/>
                        </mxCell>
                      </root>
                    </mxGraphModel>
                  </diagram>
                </mxfile>""",
                encoding="utf-8",
            )
            self.assertIn("Z_ORDER_VIOLATION", {i.code for i in validate_drawio.validate_file(target)})
            self.assertEqual(validate_drawio.validate_file(target, routing_checks=False), [])
            with mock.patch("drawio_export.export_drawio", return_value=[Path(tmp) / "hand_edited.png"]):
                rc = drawio_kit.run_build_cli(
                    target,
                    lambda _: drawio_kit.DiagramBook(),
                    out_dir=Path(tmp),
                    argv=["--export-only", "--strict-warnings", "--formats", "png"],
                )
            self.assertEqual(rc, 0)

    def test_ddl_string_literals_composite_unique_comments_and_reserved_columns(self) -> None:
        sql = """
        # MySQL single-line comment
        ## MySQL section comment
        /* outer /* nested block comment */ still commented */
        CREATE FUNCTION noop() RETURNS void AS $$
        BEGIN
            PERFORM 'CREATE TABLE fake (id INT);';
        END;
        $$ LANGUAGE plpgsql;

        CREATE TABLE summary AS SELECT 1 AS id;
        CREATE TABLE summary_cols (a, b) AS SELECT 1, 2;

        CREATE TABLE public.users (
            id UUID PRIMARY KEY,
            key VARCHAR(255) NOT NULL UNIQUE,
            index INTEGER DEFAULT 0,
            primary BOOLEAN DEFAULT false,
            unique BOOLEAN DEFAULT false,
            payload JSONB,
            ext_id TEXT GENERATED ALWAYS AS (payload #>> '{ext,id}') STORED,
            status public.user_status DEFAULT 'NOT NULL PRIMARY KEY UNIQUE REFERENCES fake(id)',
            paren_default TEXT DEFAULT '(' NOT NULL,
            bio TEXT DEFAULT $$a; b) NOT NULL$$,
            email VARCHAR(255) NOT NULL,
            login VARCHAR(128) NOT NULL,
            handle VARCHAR(128) NOT NULL,
            KEY idx_status (status(32)) COMMENT 'prefix index',
            KEY idx_inv (index) INVISIBLE,
            INDEX USING BTREE (payload),
            UNIQUE KEY (email),
            UNIQUE INDEX USING BTREE (login),
            UNIQUE KEY uq_handle USING BTREE (handle(64)),
            EXCLUDE USING gist (id WITH =),
            LIKE template_users INCLUDING ALL
        );

        CREATE TABLE public."order items" (
            "item id" UUID PRIMARY KEY,
            tenant_id UUID NOT NULL,
            user_id UUID NOT NULL,
            UNIQUE (tenant_id, user_id)
        );

        ALTER TABLE IF EXISTS public."order items"
            ADD CONSTRAINT fk_items_user FOREIGN KEY (user_id) REFERENCES public.Users(id),
            ADD CONSTRAINT uq_items_composite UNIQUE (tenant_id, user_id);
        """
        warnings: list[str] = []
        tables, relations = ddl_to_drawio.parse_ddl(sql, warnings=warnings)
        self.assertEqual(warnings, [])
        self.assertEqual([(t.schema, t.name) for t in tables], [("public", "users"), ("public", "order items")])

        ucols = {c.name: c for c in tables[0].columns}
        for col_name in (
            "id",
            "key",
            "index",
            "primary",
            "unique",
            "payload",
            "ext_id",
            "status",
            "paren_default",
            "bio",
            "email",
            "login",
            "handle",
        ):
            self.assertIn(col_name, ucols)
        self.assertNotIn("KEY", ucols)
        self.assertNotIn("UNIQUE", ucols)
        self.assertTrue(ucols["email"].unique)
        self.assertTrue(ucols["login"].unique)
        self.assertTrue(ucols["handle"].unique)
        self.assertEqual(ucols["status"].col_type, "public.user_status")
        self.assertTrue(ucols["status"].nullable)
        self.assertFalse(ucols["status"].pk)
        self.assertFalse(ucols["status"].unique)
        self.assertIsNone(ucols["status"].fk)
        self.assertFalse(ucols["paren_default"].nullable)
        self.assertTrue(ucols["bio"].nullable)

        icols = {c.name: c for c in tables[1].columns}
        self.assertIn("item id", icols)
        # Composite UNIQUE(tenant_id, user_id) must NOT mark user_id as single-column unique (cardinality stays 0..*).
        self.assertFalse(icols["user_id"].unique)
        self.assertEqual(relations, [("public.order items", "public.users", "0..*", "1", "user_id")])

    def test_c4_and_sequence_kind_dash_and_sequence_geometry_layering(self) -> None:
        import xml.etree.ElementTree as ET

        c4 = C4Diagram("DashTest", width=900, height=400, id_seed="c4-dash", include_user_config=False)
        a = c4.container(40, 120, 200, 100, "API", "Go", "Gateway")
        b = c4.container(400, 120, 200, 100, "Queue", "NATS", "Broker")
        edge_id = c4.rel(a, b, "Publishes", "Async", kind="dash")
        c4_book = drawio_kit.DiagramBook()
        c4_book.add_page(c4.page)

        seq = SequenceDiagram("SeqDash", id_seed="seq-dash", include_user_config=False)
        seq.actor("a", "Client")
        seq.actor("b", "Worker")
        seq.message("a", "b", "Line one\nLine two", kind="dash", activate_target=True)
        seq.message("b", "b", "Self check", activate_target=True, deactivate_source=True)
        seq.begin_frame("alt", "[ok]")
        seq.message("b", "a", "200 OK", reply=True, deactivate_source=True)
        seq.else_section("[fail]")
        seq.message("b", "a", "500 Error", reply=True)
        seq.end_frame()
        book = seq.build_book()

        with tempfile.TemporaryDirectory() as tmp:
            c4_path = Path(tmp) / "c4_dash.drawio"
            c4_book.write(c4_path)
            c4_root = ET.parse(c4_path).getroot()
            c4_edge = next(el for el in c4_root.iter("mxCell") if el.attrib.get("id") == edge_id)
            self.assertIn("dashed=1", c4_edge.attrib.get("style", ""))

            path = Path(tmp) / "seq_dash.drawio"
            book.write(path)
            seq_root = ET.parse(path).getroot()
            cells = list(seq_root.iter("mxCell"))
            # First arrow edge (not a vertical arrowless lifeline) must carry dashed=1 from kind="dash".
            arrow_edges = [
                c for c in cells if c.attrib.get("edge") == "1" and "endArrow=none" not in c.attrib.get("style", "")
            ]
            self.assertGreaterEqual(len(arrow_edges), 1)
            self.assertIn("dashed=1", arrow_edges[0].attrib.get("style", ""))
            # Activation bars must appear AFTER dashed lifelines in XML z-order.
            lifeline_idxs = [
                idx
                for idx, c in enumerate(cells)
                if c.attrib.get("edge") == "1"
                and "dashed=1" in c.attrib.get("style", "")
                and "endArrow=none" in c.attrib.get("style", "")
            ]
            bar_idxs = [
                idx
                for idx, c in enumerate(cells)
                if c.attrib.get("vertex") == "1"
                and not c.attrib.get("value", "")
                and (geo := c.find("mxGeometry")) is not None
                and geo.attrib.get("width") == "12"
            ]
            self.assertGreaterEqual(len(lifeline_idxs), 2)
            self.assertGreaterEqual(len(bar_idxs), 1)
            self.assertGreater(min(bar_idxs), max(lifeline_idxs))

            issues = validate_drawio.validate_file(path, check_no_yo=True, notation="sequence")
            self.assertEqual(issues, [], f"SeqDash issues: {[i.format() for i in issues]}")

    def test_er_multi_row_span_routing_and_unknown_table_error(self) -> None:
        tables = [
            ERTable(f"t{i}", [ERColumn("id", "UUID", pk=True, nullable=False), ERColumn("ref", "UUID")])
            for i in range(9)
        ]
        # Multiple multi-row spans (|r1 - r2| == 2) from row 2 into hub t0 in row 0 plus an
        # adjacent-row lane in the same gutter must get distinct lanes, distinct ports independent of
        # declaration order (forward and reversed), zero crossings, and expanded right canvas margin.
        for order_name, rels in (
            (
                "forward",
                [
                    ("t7", "t0", "0..*", "1", "ref_b"),
                    ("t8", "t0", "0..*", "0..1", "ref_c"),
                    ("t6", "t4", "0..*", "1", "ref_mid"),
                ],
            ),
            (
                "reversed",
                [
                    ("t8", "t0", "0..*", "0..1", "ref_c"),
                    ("t7", "t0", "0..*", "1", "ref_b"),
                    ("t6", "t4", "0..*", "1", "ref_mid"),
                ],
            ),
        ):
            book = ERDiagram.build_from_tables(
                f"3x3 ER {order_name}",
                tables,
                rels,
                cols=3,
                id_seed=f"er-3x3-{order_name}",
                include_user_config=False,
            )
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / f"er3x3-{order_name}.drawio"
                book.write(path)
                issues = validate_drawio.validate_file(path, notation="er")
                self.assertEqual(issues, [], f"ER 3x3 ({order_name}) issues: {[i.format() for i in issues]}")

        with self.assertRaises(KeyError):
            ERDiagram.build_from_tables(
                "Bad ER",
                tables[:2],
                [("t0", "missing_table", "0..*", "1", "ref")],
                include_user_config=False,
            )

    def test_v122_c4_elements_legend_er_fk_uq_and_sequence_alt_activation_split(self) -> None:
        import xml.etree.ElementTree as ET

        # 1. C4 cylinder HTML card + elements legend pass strict c4 + contrast validation.
        c4 = C4Diagram(
            "C4V122", preset="editorial-light", width=920, height=520, id_seed="c4-v122", include_user_config=False
        )
        db = c4.container(40, 60, 230, 140, "Orders DB", "PostgreSQL 18", "Ledger", database=True)
        api = c4.container(420, 60, 220, 120, "Order API", "Go", "Service")
        c4.rel(api, db, "Reads & writes", "SQL/TLS", exit_port=(0, 0.5), entry_port=(1, 0.5))
        c4.legend(40, 260, 230, elements=[("container", "Container"), ("database", "Database")])
        c4_book = drawio_kit.DiagramBook()
        c4_book.add_page(c4.page)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "c4_v122.drawio"
            c4_book.write(p)
            root = ET.parse(p).getroot()
            db_cell = next(el for el in root.iter("mxCell") if el.attrib.get("id") == db)
            self.assertIn("font-weight:bold", db_cell.attrib.get("value", ""))
            self.assertEqual(validate_drawio.validate_file(p, notation="c4", check_contrast=True), [])

        # 2. ER FK/UQ combined badge + HTML table + include_legend=True pass strict er + contrast validation.
        er_tables = [
            ERTable("orders", [ERColumn("id", "UUID", pk=True, nullable=False)]),
            ERTable(
                "payments",
                [
                    ERColumn("id", "UUID", pk=True, nullable=False),
                    ERColumn("order_id", "UUID", fk="orders", nullable=False, unique=True),
                ],
            ),
        ]
        er_book = ERDiagram.build_from_tables(
            "ER V122",
            er_tables,
            [("payments", "orders", "0..1", "1", "order_id")],
            preset="editorial-dark",
            cols=3,
            include_legend=True,
            id_seed="er-v122",
            include_user_config=False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "er_v122.drawio"
            er_book.write(p)
            xml_txt = p.read_text(encoding="utf-8")
            self.assertIn("FK/UQ", xml_txt)
            self.assertIn("&lt;table", xml_txt)
            self.assertIn("ER Legend", xml_txt)
            self.assertEqual(validate_drawio.validate_file(p, notation="er", check_contrast=True), [])

        # 3. Sequence alt/else must create separate activation bars per branch (never leaking PSP across branches).
        seq = SequenceDiagram(
            "AltSplit", preset="pastel-technical", max_page_height=900, id_seed="seq-alt", include_user_config=False
        )
        seq.actor("api", "Order API")
        seq.actor("psp", "Payment PSP")
        seq.message("api", "psp", "authorize()", activate_target=True)
        seq.begin_frame("alt", "[ok]")
        seq.message("psp", "api", "200 OK", reply=True, deactivate_source=True)
        seq.else_section("[fail]")
        seq.message("psp", "api", "402 Error", reply=True, deactivate_source=True)
        seq.end_frame()
        seq_book = seq.build_book()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "seq_alt.drawio"
            seq_book.write(p)
            root = ET.parse(p).getroot()
            psp_bars = [
                el
                for el in root.iter("mxCell")
                if el.attrib.get("vertex") == "1"
                and not el.attrib.get("value", "")
                and (geo := el.find("mxGeometry")) is not None
                and geo.attrib.get("width") == "12"
            ]
            # Must produce 2 distinct PSP activation bars (one for [ok], one for [fail]).
            self.assertEqual(len(psp_bars), 2)
            self.assertEqual(validate_drawio.validate_file(p, notation="sequence", check_contrast=True), [])

    def test_er_inline_text_contrast_across_all_five_presets(self) -> None:
        import re
        import xml.etree.ElementTree as ET

        tables = [
            ERTable(
                "t1",
                [
                    ERColumn("id", "UUID", pk=True, nullable=False),
                    ERColumn("email", "TEXT", unique=True, nullable=False),
                ],
            ),
            ERTable(
                "t2",
                [ERColumn("id", "UUID", pk=True, nullable=False), ERColumn("t1_id", "UUID", fk="t1", nullable=False)],
            ),
            ERTable("t3", [ERColumn("id", "UUID", pk=True, nullable=False), ERColumn("note", "TEXT")]),
        ]
        presets = drawio_kit.load_presets(include_user_config=False)
        with tempfile.TemporaryDirectory() as tmp:
            for preset_name, cfg in presets.items():
                bg = cfg.get("background", "#FFFFFF")
                out = Path(tmp) / f"er-{preset_name}.drawio"
                ERDiagram.build_from_tables(
                    f"ER {preset_name}",
                    tables,
                    [("t2", "t1", "0..*", "1", "t1_id")],
                    preset=preset_name,
                    cols=3,
                    include_legend=True,
                    id_seed=f"er-cr-{preset_name}",
                    include_user_config=False,
                ).write(out)
                self.assertEqual(validate_drawio.validate_file(out, notation="er", check_contrast=True), [])
                root = ET.parse(out).getroot()
                for cell in root.iter("mxCell"):
                    if cell.attrib.get("vertex") != "1":
                        continue
                    st = validate_drawio._parse_style(cell.attrib.get("style", ""))
                    fill = st.get("fillColor", "none")
                    eff_bg = bg if fill in ("none", "") else fill
                    val = cell.attrib.get("value", "")
                    for ic in set(re.findall(r'(?:color\s*[:=]\s*"?)(#[0-9a-fA-F]{3,6})', val, re.I)):
                        ratio = validate_drawio._contrast_ratio(ic, eff_bg)
                        self.assertIsNotNone(ratio)
                        assert ratio is not None
                        self.assertGreaterEqual(ratio, 4.5, f"{preset_name}: inline {ic} on {eff_bg} = {ratio:.2f}:1")


if __name__ == "__main__":
    unittest.main()
