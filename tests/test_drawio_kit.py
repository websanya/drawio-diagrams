"""Unit tests for drawio_kit.py (including forced no-Pillow stdlib fallback)."""

from __future__ import annotations

import importlib
import json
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

    def test_strict_four_layer_z_order(self) -> None:
        p = drawio_kit.DiagramPage("ZOrder", preset="architecture-classic", width=800, height=500)
        # Deliberately create node and label BEFORE zone and edge to prove z-order sorting.
        node_id = p.box(100, 140, 160, 60, "API", role="core")
        lbl_id = p.edge_label("label", 300, 170)
        zone_id = p.zone(40, 80, 300, 200, "Boundary", role="zone")
        edge_id = p.edge(points=[(260, 170), (420, 170)], kind="flow")

        elem = p.to_element()
        ids = [c.get("id") for c in elem.findall("mxGraphModel/root/mxCell")]
        self.assertLess(ids.index(zone_id), ids.index(edge_id))
        self.assertLess(ids.index(edge_id), ids.index(node_id))
        self.assertLess(ids.index(node_id), ids.index(lbl_id))

    def test_bounds_and_overflow_assertions(self) -> None:
        p = drawio_kit.DiagramPage("Bounds", preset="pastel-technical", width=400, height=300)
        with self.assertRaises(ValueError):
            p.box(350, 20, 100, 60, "Out", role="blue")
        with self.assertRaises(ValueError):
            p.box(20, 20, 60, 50, "Very long unbreakable headline text", role="blue", font_size=18)

    def test_stdlib_fallback_without_pillow(self) -> None:
        """Ensure measure_text works accurately even when PIL is completely unavailable."""
        with mock.patch.dict(sys.modules, {"PIL": None, "PIL.ImageFont": None}):
            drawio_kit._FONT_CACHE.clear()
            reloaded = importlib.reload(drawio_kit)
            self.assertFalse(reloaded.using_pillow_metrics("Arial"))
            w_latin = reloaded.measure_text("Hello world", font_size=14, font_family="Arial")
            w_cyr = reloaded.measure_text("Привет мир", font_size=14, font_family="Arial")
            w_wide = reloaded.measure_text("ЩЖЮШМ", font_size=14, font_family="Arial", bold=True)
            w_narrow = reloaded.measure_text("iiiii", font_size=14, font_family="Arial")
            self.assertGreater(w_latin, 40.0)
            self.assertGreater(w_cyr, 40.0)
            self.assertGreater(w_wide, w_narrow * 2.5)
        # Restore normal module cache after test
        drawio_kit._FONT_CACHE.clear()
        importlib.reload(drawio_kit)

    def test_custom_presets_deep_merge_preserves_siblings(self) -> None:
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
                        "custom-brand": {
                            "font": "Arial",
                            "background": "#FFFFFF",
                            "roles": {"hero": {"fill": "#EEF2FF", "stroke": "#4F46E5", "font": "#1E1B4B"}},
                            "edges": {"flow": {"stroke": "#4F46E5", "font": "#1E1B4B"}},
                        },
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.object(Path, "home", return_value=Path(tmp)):
                merged = drawio_kit.load_presets(override)
                # Partial override updates blue.fill while keeping blue.stroke AND sibling roles like teal!
                self.assertEqual(merged["pastel-technical"]["roles"]["blue"]["fill"], "#E0F2FE")
                self.assertEqual(merged["pastel-technical"]["roles"]["blue"]["stroke"], "#93B4ED")
                self.assertIn("teal", merged["pastel-technical"]["roles"])
                self.assertIn("amber", merged["pastel-technical"]["roles"])

                p = drawio_kit.DiagramPage(
                    "Brand", preset="custom-brand", width=400, height=200, presets_override=override
                )
                cid = p.box(20, 20, 160, 60, "Hero", role="hero")
                self.assertTrue(re.match(r"^[A-Za-z0-9_-]{20}-1$", cid))

    def test_pages_cli_filter(self) -> None:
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
                    argv=["--pages", "Details", "--formats", "png"],
                )
            self.assertEqual(rc, 0)
            _, kwargs = exp_mock.call_args
            self.assertEqual(kwargs["page_indices"], [2])
            self.assertFalse(kwargs["all_pages"])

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
