"""Unit tests for drawio_export.py (path rewriting & CLI flags without launching GUI)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/drawio-diagrams/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import drawio_export


class DrawioExportTests(unittest.TestCase):
    def test_rewrite_launch_services_args_resolves_relative_paths(self) -> None:
        cwd = Path("/tmp/demo-project")
        args, batch = drawio_export.rewrite_launch_services_args(
            ["--export", "--format", "png", "--output", "out/diagram.png", "src/diagram.drawio"],
            cwd=cwd,
        )
        self.assertTrue(batch)
        self.assertEqual(args[args.index("--output") + 1], str((cwd / "out/diagram.png").resolve()))
        self.assertEqual(args[-1], str((cwd / "src/diagram.drawio").resolve()))

    def test_rewrite_launch_services_attached_output_flag(self) -> None:
        cwd = Path("/tmp/demo-project")
        args, batch = drawio_export.rewrite_launch_services_args(
            ["-x", "-oout.png", "--output=alt.svg", "input.drawio"],
            cwd=cwd,
        )
        self.assertTrue(batch)
        self.assertTrue(args[1].startswith("-o/"))
        self.assertTrue(args[2].startswith("--output=/"))

    def test_build_export_args_formats(self) -> None:
        src = Path("/tmp/in.drawio")
        png_args = drawio_export.build_export_args(
            src, Path("/tmp/out.png"), "png", page_index=2, scale=3, border=0, embed_diagram=True
        )
        self.assertIn("--scale", png_args)
        self.assertIn("3", png_args)
        self.assertIn("--embed-diagram", png_args)
        self.assertIn("--page-index", png_args)

        svg_args = drawio_export.build_export_args(src, Path("/tmp/out.svg"), "svg", page_index=1)
        self.assertIn("--embed-diagram", svg_args)
        self.assertIn("--embed-svg-fonts", svg_args)
        self.assertIn("false", svg_args)

        xml_args = drawio_export.build_export_args(src, Path("/tmp/out.drawio"), "xml", uncompressed=True)
        self.assertIn("--uncompressed", xml_args)
        self.assertNotIn("--border", xml_args)

    def test_slugify_page_unicode_and_fallback(self) -> None:
        self.assertEqual(drawio_export.slugify_page("Order Event Pipeline", 1), "order-event-pipeline")
        self.assertEqual(drawio_export.slugify_page("Схема потоков", 2), "схема-потоков")
        self.assertEqual(drawio_export.slugify_page("   !!!   ", 3), "page-03")

    def test_rejects_output_with_all_pages_or_multi_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.drawio"
            src.write_text(
                '<mxfile host="Electron" compressed="false"><diagram id="AbCdEfGhIjKlMnOpQrSt" name="One">'
                '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel>'
                "</diagram></mxfile>",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, output=Path(tmp) / "x.png", all_pages=True)
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, output=Path(tmp) / "x.png", formats=("png", "svg"))

    def test_stale_file_fails_when_exit_status_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "stale.png"
            dest.write_bytes(b"old-png-bytes")
            with (
                mock.patch.object(drawio_export, "run_drawio_cli", return_value=(None, "", "crash")),
                self.assertRaises(RuntimeError),
            ):
                drawio_export._run_and_verify_export(["--export"], dest, timeout=5.0)


if __name__ == "__main__":
    unittest.main()
