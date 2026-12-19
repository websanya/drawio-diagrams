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


if __name__ == "__main__":
    unittest.main()
