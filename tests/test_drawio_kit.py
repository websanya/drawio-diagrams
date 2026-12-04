"""Unit tests for drawio_kit.py (including stdlib fallback, Pillow path, z-order, and CLI)."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/drawio-diagrams/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import drawio_kit


class DrawioKitTests(unittest.TestCase):
    def setUp(self) -> None:
        # Isolate every test from any user ~/.config/drawio-diagrams/presets.json on the host machine.
        env_patch = mock.patch.dict(os.environ, {"DRAWIO_IGNORE_USER_PRESETS": "1"})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_native_xml_headers_and_random_ids(self) -> None:
        book = drawio_kit.DiagramBook()
        p = drawio_kit.DiagramPage("Service Map", preset="pastel-technical", width=800, height=400)
        a = p.card(40, 40, 300, 100, "Gateway", "Validates tokens", role="purple")
        b = p.card(440, 40, 300, 100, "Service", "Handles requests", role="blue")
        e = p.edge(a, b, label="HTTPS", exit_port=(1, 0.5), entry_port=(0, 0.5))
        book.add_page(p)

        root = ET.fromstring(book.to_xml_bytes())
        self.assertEqual(root.tag, "mxfile")
        self.assertEqual(root.get("host"), "Electron")
        self.assertEqual(root.get("compressed"), "false")

        diag = root.find("diagram")
        assert diag is not None
        self.assertRegex(diag.get("id") or "", r"^[A-Za-z0-9_-]{20}$")
        self.assertRegex(a, r"^[A-Za-z0-9_-]{20}-\d+$")
        self.assertRegex(b, r"^[A-Za-z0-9_-]{20}-\d+$")
        self.assertRegex(e, r"^[A-Za-z0-9_-]{20}-\d+$")

    def test_strict_four_layer_z_order_and_legend_above_zones(self) -> None:
        p = drawio_kit.DiagramPage("ZOrder", preset="architecture-classic", width=800, height=500)
        # Deliberately create node, label, and legend BEFORE zone and edge to prove z-order sorting.
        node_id = p.box(100, 140, 160, 60, "API", role="core")
        lbl_id = p.edge_label("label", 300, 170)
        legend_id = p.legend(40, 320, 260, [("flow", "HTTP")])
        zone_id = p.zone(40, 80, 300, 200, "Boundary", role="zone")
        edge_id = p.edge(points=[(260, 170), (420, 170)], kind="flow")

        elem = p.to_element()
        cells = elem.findall("mxGraphModel/root/mxCell")
        ids = [c.get("id") for c in cells]
        by_id = {c.get("id"): c for c in cells}

        self.assertLess(ids.index(zone_id), ids.index(legend_id))
        self.assertLess(ids.index(legend_id), ids.index(edge_id))
        self.assertLess(ids.index(edge_id), ids.index(node_id))
        self.assertLess(ids.index(node_id), ids.index(lbl_id))
        self.assertIn("container=1", by_id[legend_id].get("style", ""))

    def test_bounds_overflow_and_builder_edge_cases(self) -> None:
        p = drawio_kit.DiagramPage("Bounds", preset="pastel-technical", width=400, height=300)
        with self.assertRaises(ValueError):
            p.box(350, 20, 100, 60, "Out", role="blue")
        with self.assertRaises(ValueError):
            p.box(20, 20, 60, 50, "Very long unbreakable headline text", role="blue", font_size=18)
        with self.assertRaises(ValueError):
            p.text(350, 20, 100, 30, "Out of bounds text")
        with self.assertRaises(ValueError):
            p.edge_label("", 100, 100)
        with self.assertRaises(ValueError):
            p.edge(source="", target=None, points=[(10, 10), (50, 10)])

        # Multi-line card title and filled classic/diamond arrowheads.
        cid = p.card(20, 20, 220, 110, "Primary\nGateway", "Handles traffic", role="blue")
        eid = p.edge(cid, cid, start="diamond", end="classic", exit_port=(1, 0.5), entry_port=(1, 0.7))
        elem = p.to_element()
        by_id = {c.get("id"): c for c in elem.findall("mxGraphModel/root/mxCell")}
        self.assertIn("Primary<br>Gateway", by_id[cid].get("value", ""))
        self.assertIn("endArrow=classic;endFill=1", by_id[eid].get("style", ""))
        self.assertIn("startArrow=diamond;startFill=1", by_id[eid].get("style", ""))

    def test_stdlib_fallback_and_zero_font_size_safety(self) -> None:
        """Ensure measure_text works without Pillow and handles font_size <= 0 safely."""
        with mock.patch.object(drawio_kit, "_load_pil_font", return_value=None):
            self.assertFalse(drawio_kit.using_pillow_metrics("Arial"))
            self.assertEqual(drawio_kit.measure_text("Hello", font_size=0), 0.0)
            self.assertEqual(drawio_kit.measure_text("Hello", font_size=-4), 0.0)
            w_latin = drawio_kit.measure_text("Hello world", font_size=14, font_family="Arial")
            w_cyr = drawio_kit.measure_text("Привет мир", font_size=14, font_family="Arial")
            w_wide = drawio_kit.measure_text("ЩЖЮШМ", font_size=14, font_family="Arial", bold=True)
            w_narrow = drawio_kit.measure_text("iiiii", font_size=14, font_family="Arial")
            self.assertGreater(w_latin, 40.0)
            self.assertGreater(w_cyr, 40.0)
            self.assertGreater(w_wide, w_narrow * 2.5)

    def test_montserrat_fallback_applies_width_scale(self) -> None:
        """When Montserrat TTF is absent and Arial TTF is used as fallback, width scales by 1.08."""
        fake_font = mock.Mock()
        fake_font.getlength.return_value = 100.0
        with mock.patch.object(drawio_kit, "_load_pil_font", return_value=(fake_font, 1.08)):
            self.assertAlmostEqual(drawio_kit.measure_text("Test", font_size=14, font_family="Montserrat"), 108.0)

    def test_custom_presets_deep_merge_and_minimal_preset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            override = Path(tmp) / "brand.json"
            override.write_text(
                json.dumps(
                    {
                        "pastel-technical": {
                            "roles": {
                                "blue": {"fill": "#E0F2FE"},
                            }
                        },
                        "minimal-brand": {
                            "font": "Arial",
                            "roles": {"hero": {"fill": "#EEF2FF", "stroke": "#4F46E5", "font": "#1E1B4B"}},
                        },
                    }
                ),
                encoding="utf-8",
            )
            merged = drawio_kit.load_presets(override, include_user_config=False)
            self.assertEqual(merged["pastel-technical"]["roles"]["blue"]["fill"], "#E0F2FE")
            self.assertEqual(merged["pastel-technical"]["roles"]["blue"]["stroke"], "#93B4ED")
            self.assertIn("teal", merged["pastel-technical"]["roles"])
            self.assertIn("amber", merged["pastel-technical"]["roles"])

            # Minimal preset without "edges" must still allow edge() and header() cleanly.
            p = drawio_kit.DiagramPage(
                "Brand",
                preset="minimal-brand",
                width=400,
                height=260,
                presets_override=override,
                include_user_config=False,
            )
            p.header("Brand Overview", "Subtitle")
            cid = p.box(20, 120, 160, 60, "Hero", role="hero")
            p.bus(220, 120, 80, 60, "Bus", role="hero")
            p.edge(points=[(180, 150), (220, 150)])
            self.assertTrue(re.match(r"^[A-Za-z0-9_-]{20}-\d+$", cid))

    def test_run_build_cli_pages_embed_toggle_and_check_no_yo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "multi.drawio"
            book = drawio_kit.DiagramBook()
            p1 = drawio_kit.DiagramPage("Overview", width=400, height=200)
            p1.box(20, 20, 140, 60, "One", role="blue")
            p2 = drawio_kit.DiagramPage("Details", width=400, height=200)
            p2.box(20, 20, 140, 60, "Two", role="teal")
            book.add_page(p1)
            book.add_page(p2)

            with mock.patch("drawio_export.export_drawio", return_value=[Path(tmp) / "02-details.png"]) as exp_mock:
                rc = drawio_kit.run_build_cli(
                    target,
                    lambda _: book,
                    out_dir=Path(tmp),
                    embed_diagram=True,
                    argv=["--pages", "Details,2", "--formats", "png", "--no-embed-diagram"],
                )
            self.assertEqual(rc, 0)
            _, kwargs = exp_mock.call_args
            self.assertEqual(kwargs["page_indices"], [2])
            self.assertFalse(kwargs["all_pages"])
            self.assertFalse(kwargs["embed_diagram"])

            # Invalid page index returns exit code 1 cleanly.
            rc_bad = drawio_kit.run_build_cli(
                target,
                lambda _: book,
                out_dir=Path(tmp),
                argv=["--pages", "99", "--formats", "png"],
            )
            self.assertEqual(rc_bad, 1)

            # --check-no-yo blocks Russian 'ё' at validation step.
            yo_book = drawio_kit.DiagramBook()
            py = drawio_kit.DiagramPage("Схема", width=400, height=200)
            py.box(20, 20, 140, 60, "Отчёт", role="blue")
            yo_book.add_page(py)
            rc_yo = drawio_kit.run_build_cli(
                Path(tmp) / "yo.drawio",
                lambda _: yo_book,
                argv=["--build-only", "--check-no-yo"],
            )
            self.assertEqual(rc_yo, 1)

    def test_export_only_does_not_overwrite_xml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "manual.drawio"
            book = drawio_kit.DiagramBook()
            p = drawio_kit.DiagramPage("Manual", width=400, height=200)
            p.box(20, 20, 140, 60, "Hand tuned", role="blue")
            book.add_page(p)
            book.write(target)
            original_bytes = target.read_bytes()

            called_build = False

            def should_not_run(_presets):
                nonlocal called_build
                called_build = True
                return book

            with mock.patch("drawio_export.export_drawio", return_value=[Path(tmp) / "manual.png"]) as exp_mock:
                rc = drawio_kit.run_build_cli(
                    target,
                    should_not_run,
                    out_dir=Path(tmp),
                    argv=["--export-only", "--formats", "png"],
                )
            self.assertEqual(rc, 0)
            self.assertFalse(called_build)
            self.assertEqual(target.read_bytes(), original_bytes)
            exp_mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
