"""Unit tests for drawio_export.py (cross-platform resolution, CLI flags, atomic export)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/drawio-diagrams/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import drawio_export

_TWO_PAGE_XML = (
    '<mxfile host="Electron" compressed="false">'
    '<diagram id="AbCdEfGhIjKlMnOpQrSt" name="Overview">'
    '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel>'
    "</diagram>"
    '<diagram id="ZyXwVuTsRqPoNmLkJiHg" name="Details">'
    '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel>'
    "</diagram>"
    "</mxfile>"
)


class DrawioExportTests(unittest.TestCase):
    def test_rewrite_launch_services_args_resolves_relative_paths(self) -> None:
        cwd = Path(tempfile.gettempdir()) / "demo-project"
        args, batch = drawio_export.rewrite_launch_services_args(
            ["--export", "--format", "png", "--output", "out/diagram.png", "src/diagram.drawio"],
            cwd=cwd,
        )
        self.assertTrue(batch)
        self.assertEqual(args[args.index("--output") + 1], str((cwd / "out/diagram.png").resolve()))
        self.assertEqual(args[-1], str((cwd / "src/diagram.drawio").resolve()))

    def test_rewrite_launch_services_attached_output_flag(self) -> None:
        cwd = Path(tempfile.gettempdir()) / "demo-project"
        args, batch = drawio_export.rewrite_launch_services_args(
            ["-x", "-oout.png", "--output=alt.svg", "input.drawio"],
            cwd=cwd,
        )
        self.assertTrue(batch)
        self.assertTrue(os.path.isabs(args[1][2:]))
        self.assertTrue(os.path.isabs(args[2].split("=", 1)[1]))

    def test_build_export_args_formats_and_embed_symmetry(self) -> None:
        src = Path("/tmp/in.drawio")
        png_args = drawio_export.build_export_args(
            src, Path("/tmp/out.png"), "png", page_index=2, scale=3, border=0, embed_diagram=True
        )
        self.assertIn("--scale", png_args)
        self.assertIn("3", png_args)
        self.assertIn("--embed-diagram", png_args)
        self.assertIn("--page-index", png_args)

        svg_no_embed = drawio_export.build_export_args(src, Path("/tmp/out.svg"), "svg", page_index=1)
        self.assertNotIn("--embed-diagram", svg_no_embed)
        self.assertIn("--embed-svg-fonts", svg_no_embed)
        self.assertIn("false", svg_no_embed)

        svg_embed = drawio_export.build_export_args(src, Path("/tmp/out.svg"), "svg", embed_diagram=True)
        self.assertIn("--embed-diagram", svg_embed)

        pdf_args = drawio_export.build_export_args(src, Path("/tmp/out.pdf"), "pdf", embed_diagram=True, crop=True)
        self.assertIn("--embed-diagram", pdf_args)
        self.assertIn("--crop", pdf_args)

        xml_args = drawio_export.build_export_args(src, Path("/tmp/out.drawio"), "xml", page_index=2, uncompressed=True)
        self.assertIn("--uncompressed", xml_args)
        self.assertNotIn("--border", xml_args)
        self.assertNotIn("--page-index", xml_args)

        with self.assertRaises(ValueError):
            drawio_export.build_export_args(src, Path("/tmp/out.gif"), "gif")

    def test_slugify_page_unicode_and_fallback(self) -> None:
        self.assertEqual(drawio_export.slugify_page("Order Event Pipeline", 1), "order-event-pipeline")
        self.assertEqual(drawio_export.slugify_page("Схема потоков", 2), "схема-потоков")
        self.assertEqual(drawio_export.slugify_page("   !!!   ", 3), "page-03")

    def test_validation_rejects_bad_page_indices_formats_and_output_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")

            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, output=Path(tmp) / "x.png", all_pages=True)
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, output=Path(tmp) / "x.png", formats=("png", "svg"))
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, page_indices=[0])
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, page_indices=[3])
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, page_index=0)
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, page_index=3)
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, formats=())
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, formats=("webp",))
            with self.assertRaises(ValueError):
                drawio_export.export_drawio(src, all_pages=True, page_index=1)

    def test_atomic_export_preserves_existing_file_on_failure_and_handles_multipage_xml_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "book.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            out_dir.mkdir()
            existing = out_dir / "01-overview.png"
            existing.write_bytes(b"previous-good-png")

            # Simulated silent draw.io failure (rc=0 without writing output): existing file must remain intact.
            with (
                mock.patch.object(drawio_export, "run_drawio_cli", return_value=(0, "", "")),
                self.assertRaises(RuntimeError),
            ):
                drawio_export.export_drawio(src, out_dir=out_dir, formats=("png",), page_indices=[1])
            self.assertEqual(existing.read_bytes(), b"previous-good-png")

            # Multi-page export with png + xml: png runs twice (per page), xml runs ONCE.
            calls: list[list[str]] = []

            def fake_cli(args: list[str], *, timeout: float = 60.0) -> tuple[int, str, str]:
                calls.append(args)
                out_path = Path(args[args.index("--output") + 1])
                out_path.write_bytes(b"fresh-bytes")
                return 0, "", ""

            with mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli):
                files = drawio_export.export_drawio(src, out_dir=out_dir, formats=("png", "xml"), all_pages=True)

            self.assertEqual(len(calls), 3)
            names = [f.name for f in files]
            self.assertEqual(names, ["01-overview.png", "02-details.png", "book.xml"])
            self.assertEqual(existing.read_bytes(), b"fresh-bytes")

    def test_headless_linux_wraps_drawio_bin_with_xvfb(self) -> None:
        with (
            mock.patch.object(sys, "platform", "linux"),
            mock.patch.dict(os.environ, {"DRAWIO_BIN": "/opt/drawio/drawio"}, clear=True),
            mock.patch.object(drawio_export.shutil, "which", return_value="/usr/bin/xvfb-run"),
            mock.patch.object(drawio_export.subprocess, "run") as run_mock,
        ):
            run_mock.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            drawio_export.run_drawio_cli(["--export", "a.drawio"])
            cmd = run_mock.call_args.args[0]
            self.assertEqual(cmd[:3], ["/usr/bin/xvfb-run", "-a", "/opt/drawio/drawio"])

    def test_windows_cli_fallback_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "draw.io/draw.io.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")
            with (
                mock.patch.object(sys, "platform", "win32"),
                mock.patch.dict(os.environ, {"ProgramFiles": tmp}, clear=True),
                mock.patch.object(drawio_export.shutil, "which", return_value=None),
            ):
                self.assertEqual(drawio_export.resolve_cli_binary(), str(exe))

    def test_stale_file_fails_when_exit_status_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "stale.png"
            dest.write_bytes(b"old-png-bytes")
            with (
                mock.patch.object(drawio_export, "run_drawio_cli", return_value=(None, "", "crash")),
                self.assertRaises(RuntimeError),
            ):
                drawio_export._run_and_verify_export(["--export"], dest, timeout=5.0)

    def test_main_cli_success_and_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "book.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")

            def fake_cli(args: list[str], *, timeout: float = 60.0) -> tuple[int, str, str]:
                out_path = Path(args[args.index("--output") + 1])
                out_path.write_bytes(b"ok")
                return 0, "", ""

            with mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli):
                rc = drawio_export.main([str(src), "--out-dir", tmp, "--formats", "png", "--page-index", "2"])
            self.assertEqual(rc, 0)
            self.assertTrue((Path(tmp) / "book-p2.png").is_file())

            # Empty format string returns non-zero exit code.
            self.assertEqual(drawio_export.main([str(src), "--formats", ""]), 1)


if __name__ == "__main__":
    unittest.main()
