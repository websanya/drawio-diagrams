"""Unit tests for drawio_export.py (cross-platform resolution, CLI flags, atomic export)."""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import unittest
import urllib.parse
import zlib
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

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _minimal_png(*, extra_chunks: list[tuple[bytes, bytes]] | None = None) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    idat = zlib.compress((b"\x00" + b"\xff" * 6) * 2)
    chunks = [_png_chunk(b"IHDR", ihdr)]
    for ctype, cdata in extra_chunks or []:
        chunks.append(_png_chunk(ctype, cdata))
    chunks.append(_png_chunk(b"IDAT", idat))
    chunks.append(_png_chunk(b"IEND", b""))
    return PNG_SIGNATURE + b"".join(chunks)


def _valid_svg_bytes(*, embed: bool = False) -> bytes:
    if embed:
        escaped = _TWO_PAGE_XML.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" content="{escaped}"></svg>'.encode()
    return b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'


def _cli_payload(fmt: str, *, embed: bool = False) -> bytes:
    """Minimal byte payload a fake draw.io CLI writes for each format (valid unless mutated)."""
    if fmt == "png":
        chunks = [(b"tEXt", b"mxfile\x00" + _TWO_PAGE_XML.encode())] if embed else None
        return _minimal_png(extra_chunks=chunks)
    if fmt == "svg":
        return _valid_svg_bytes(embed=embed)
    if fmt == "pdf":
        return b"%PDF-1.4\n" + b"0" * 32 + b"\nstartxref\n48\n%%EOF\n"
    return _TWO_PAGE_XML.encode()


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
                fmt = args[args.index("--format") + 1]
                out_path.write_bytes(_cli_payload(fmt))
                return 0, "", ""

            with mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli):
                files = drawio_export.export_drawio(src, out_dir=out_dir, formats=("png", "xml"), all_pages=True)

            self.assertEqual(len(calls), 3)
            names = [f.name for f in files]
            self.assertEqual(names, ["01-overview.png", "02-details.png", "book.xml"])
            self.assertEqual(existing.read_bytes(), _cli_payload("png"))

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

    def test_verify_exported_artifact_accepts_valid_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            png = tmp_dir / "ok.png"
            png.write_bytes(_minimal_png())
            drawio_export.verify_exported_artifact(png, "png")

            embedded_png = tmp_dir / "embedded.png"
            embedded_png.write_bytes(_cli_payload("png", embed=True))
            drawio_export.verify_exported_artifact(embedded_png, "png", embed_diagram=True)

            svg = tmp_dir / "ok.svg"
            svg.write_bytes(_valid_svg_bytes())
            drawio_export.verify_exported_artifact(svg, "svg")

            svg_embed = tmp_dir / "embedded.svg"
            svg_embed.write_bytes(_valid_svg_bytes(embed=True))
            drawio_export.verify_exported_artifact(svg_embed, "svg", embed_diagram=True)

            pdf = tmp_dir / "ok.pdf"
            pdf.write_bytes(_cli_payload("pdf"))
            drawio_export.verify_exported_artifact(pdf, "pdf")

            xml = tmp_dir / "ok.xml"
            xml.write_bytes(_TWO_PAGE_XML.encode())
            drawio_export.verify_exported_artifact(xml, "xml")

            with self.assertRaises(ValueError):
                drawio_export.verify_exported_artifact(png, "gif")

    def test_png_international_text_embedded_diagram(self) -> None:
        xml = _TWO_PAGE_XML.encode()
        for flag, payload in ((0, xml), (1, zlib.compress(xml))):
            chunk = b"mxfile\x00" + bytes((flag, 0)) + b"en\x00diagram\x00" + payload
            drawio_export._verify_png_artifact(_minimal_png(extra_chunks=[(b"iTXt", chunk)]), embed_diagram=True)

    def test_png_requires_header_first_and_image_data(self) -> None:
        header = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        end = _png_chunk(b"IEND", b"")
        for chunks in (header + _png_chunk(b"IDAT", b"") + end, _png_chunk(b"IDAT", b"x") + header + end):
            with self.assertRaises(ValueError):
                drawio_export._verify_png_artifact(PNG_SIGNATURE + chunks, embed_diagram=False)

    def test_png_hardening_rejects_crc_and_chunk_order_defects(self) -> None:
        ihdr = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        idat = _png_chunk(b"IDAT", zlib.compress((b"\x00" + b"\xff" * 6) * 2))
        end = _png_chunk(b"IEND", b"")
        good = PNG_SIGNATURE + ihdr + idat + end

        flipped = bytearray(idat)
        flipped[8] ^= 0xFF  # corrupt payload byte; stored CRC is now stale
        with self.assertRaisesRegex(ValueError, "CRC mismatch"):
            drawio_export._verify_png_artifact(PNG_SIGNATURE + ihdr + bytes(flipped) + end, embed_diagram=False)

        with self.assertRaisesRegex(ValueError, "trailing data"):
            drawio_export._verify_png_artifact(good + b"\x00\x00", embed_diagram=False)

        with self.assertRaisesRegex(ValueError, "duplicate PNG IHDR"):
            drawio_export._verify_png_artifact(PNG_SIGNATURE + ihdr + ihdr + idat + end, embed_diagram=False)

        with self.assertRaisesRegex(ValueError, "missing PNG IDAT"):
            drawio_export._verify_png_artifact(PNG_SIGNATURE + ihdr + end, embed_diagram=False)

        separated = _png_chunk(b"tEXt", b"key\x00value")
        with self.assertRaisesRegex(ValueError, "non-contiguous"):
            drawio_export._verify_png_artifact(
                PNG_SIGNATURE + ihdr + idat + separated + idat + end, embed_diagram=False
            )

    def test_png_ztxt_url_encoded_mxgraphmodel_payload(self) -> None:
        xml = '<mxGraphModel><root><mxCell id="0"/></root></mxGraphModel>'
        encoded = urllib.parse.quote(xml, safe="").encode("latin-1")
        ztxt_data = b"mxGraphModel\x00\x00" + zlib.compress(encoded)
        drawio_export._verify_png_artifact(_minimal_png(extra_chunks=[(b"zTXt", ztxt_data)]), embed_diagram=True)

    def test_png_embedded_payload_zlib_bomb_size_limit(self) -> None:
        payload = _TWO_PAGE_XML.encode() * 4  # ~1.7 KB uncompressed; compressed bomb stays tiny
        ztxt_data = b"mxfile\x00\x00" + zlib.compress(payload)
        png = _minimal_png(extra_chunks=[(b"zTXt", ztxt_data)])
        with mock.patch.object(drawio_export, "_MAX_EMBED_BYTES", 1024):
            with self.assertRaisesRegex(ValueError, "exceeds limit or is truncated"):
                drawio_export._verify_png_artifact(png, embed_diagram=True)
            # Same patched limit still accepts a payload below the cap.
            small_png = _minimal_png(
                extra_chunks=[(b"zTXt", b"mxfile\x00\x00" + zlib.compress(_TWO_PAGE_XML.encode()))]
            )
            drawio_export._verify_png_artifact(small_png, embed_diagram=True)

    def test_svg_and_png_embed_reject_entity_declarations(self) -> None:
        svg = b'<!DOCTYPE svg [<!ENTITY x "y">]><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
        with self.assertRaisesRegex(ValueError, "<!ENTITY>"):
            drawio_export._verify_svg_artifact(svg, embed_diagram=False)

        payload = (
            b'<!DOCTYPE mxfile [<!ENTITY x "boom">]>'
            b"<mxfile><diagram><mxGraphModel><root/></mxGraphModel></diagram></mxfile>"
        )
        png = _minimal_png(extra_chunks=[(b"tEXt", b"mxfile\x00" + payload)])
        with self.assertRaisesRegex(ValueError, "<!ENTITY>"):
            drawio_export._verify_png_artifact(png, embed_diagram=True)

    def test_svg_rejects_zero_width_and_bad_viewbox(self) -> None:
        zero_width = b'<svg xmlns="http://www.w3.org/2000/svg" width="0" height="10"></svg>'
        bad_viewbox = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 0 10"></svg>'
        short_viewbox = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10"></svg>'
        junk_viewbox = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="abc"></svg>'
        for data in (zero_width, bad_viewbox, short_viewbox, junk_viewbox):
            with self.assertRaises(ValueError):
                drawio_export._verify_svg_artifact(data, embed_diagram=False)
        # CSS unit suffixes and fractional lengths are accepted.
        drawio_export._verify_svg_artifact(
            b'<svg xmlns="http://www.w3.org/2000/svg" width="10px" height="10.5"></svg>', embed_diagram=False
        )

    def test_pdf_requires_startxref(self) -> None:
        pdf = b"%PDF-1.4\n" + b"0" * 64 + b"\n%%EOF\n"
        with self.assertRaisesRegex(ValueError, "startxref"):
            drawio_export._verify_pdf_artifact(pdf)

    def test_xml_uncompressed_requires_plaintext_diagrams(self) -> None:
        compressed = (
            '<mxfile host="Electron" compressed="true">'
            '<diagram id="A" name="P">UEsDBBQAAAAIA' + "A" * 40 + "</diagram></mxfile>"
        ).encode()
        drawio_export._verify_xml_artifact(compressed)  # compressed=True is fine by default
        with self.assertRaisesRegex(ValueError, "uncompressed"):
            drawio_export._verify_xml_artifact(compressed, uncompressed=True)
        drawio_export._verify_xml_artifact(_TWO_PAGE_XML.encode(), uncompressed=True)

    def test_multifile_export_rolls_back_when_later_page_fails_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "book.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            out_dir.mkdir()
            page1_dest = out_dir / "01-overview.png"
            page2_dest = out_dir / "02-details.png"
            page1_dest.write_bytes(b"previous-good-png")
            page2_dest.write_bytes(b"previous-good-png")

            good = _cli_payload("png")
            broken_png = (
                PNG_SIGNATURE
                + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
                + _png_chunk(b"IEND", b"")
            )  # valid signature but no IDAT -> verification failure

            def fake_cli(args: list[str], *, timeout: float = 60.0) -> tuple[int, str, str]:
                out_path = Path(args[args.index("--output") + 1])
                page = args[args.index("--page-index") + 1]
                out_path.write_bytes(good if page == "1" else broken_png)
                return 0, "", ""

            with (
                mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli),
                self.assertRaises(RuntimeError),
            ):
                drawio_export.export_drawio(src, out_dir=out_dir, formats=("png",), all_pages=True)

            self.assertEqual(page1_dest.read_bytes(), b"previous-good-png")
            self.assertEqual(page2_dest.read_bytes(), b"previous-good-png")
            self.assertEqual(sorted(p.name for p in out_dir.iterdir()), ["01-overview.png", "02-details.png"])

    def test_invalid_artifacts_raise_runtime_error_and_preserve_existing_files(self) -> None:
        valid_png = _minimal_png()
        valid_svg = _valid_svg_bytes()
        cases: list[tuple[str, bytes, bool]] = [
            ("png", b"not-a-png", False),
            (
                "png",
                PNG_SIGNATURE
                + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
                + _png_chunk(b"IEND", b""),
                False,
            ),
            ("png", valid_png[:-6], False),  # truncated IEND tail
            ("png", valid_png, True),  # structurally valid but no embedded payload
            ("svg", b"<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'>", False),  # broken XML
            ("svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", False),  # no width/height/viewBox
            ("svg", valid_svg, True),  # no content attribute for --embed-diagram
            ("pdf", b"%PDF-1.4\nbroken-trailer-without-eof", False),
            ("xml", b"<mxfile></mxfile>", False),  # no <diagram>
            ("xml", b"<mxfile><diagram", False),  # broken XML
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = tmp_dir / "a.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")
            out_dir = tmp_dir / "out"
            out_dir.mkdir()

            for fmt, data, embed in cases:
                stem = "a" if fmt == "xml" else "01-overview"
                dest = out_dir / f"{stem}.{fmt}"
                dest.write_bytes(b"previous-good-bytes")

                def fake_cli(args: list[str], *, timeout: float = 60.0, _payload: bytes = data) -> tuple[int, str, str]:
                    out_path = Path(args[args.index("--output") + 1])
                    out_path.write_bytes(_payload)
                    return 0, "", ""

                with (
                    mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli),
                    self.assertRaises(RuntimeError),
                ):
                    drawio_export.export_drawio(
                        src, out_dir=out_dir, formats=(fmt,), page_indices=[1], embed_diagram=embed
                    )
                self.assertEqual(dest.read_bytes(), b"previous-good-bytes", f"{fmt} case overwrote existing file")

    def test_export_drawio_accepts_valid_embedded_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = tmp_dir / "a.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")
            out_dir = tmp_dir / "out"

            def fake_cli(args: list[str], *, timeout: float = 60.0) -> tuple[int, str, str]:
                out_path = Path(args[args.index("--output") + 1])
                fmt = args[args.index("--format") + 1]
                out_path.write_bytes(_cli_payload(fmt, embed=True))
                return 0, "", ""

            with mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli):
                files = drawio_export.export_drawio(
                    src, out_dir=out_dir, formats=("png", "svg", "xml"), page_indices=[1], embed_diagram=True
                )
            self.assertEqual([f.name for f in files], ["01-overview.png", "01-overview.svg", "a.xml"])
            for path in files:
                if path.suffix == ".xml":
                    drawio_export.verify_exported_artifact(path, "xml")
                else:
                    drawio_export.verify_exported_artifact(path, path.suffix[1:], embed_diagram=True)

    def test_main_cli_success_and_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "book.drawio"
            src.write_text(_TWO_PAGE_XML, encoding="utf-8")

            def fake_cli(args: list[str], *, timeout: float = 60.0) -> tuple[int, str, str]:
                out_path = Path(args[args.index("--output") + 1])
                out_path.write_bytes(_cli_payload("png"))
                return 0, "", ""

            with mock.patch.object(drawio_export, "run_drawio_cli", side_effect=fake_cli):
                rc = drawio_export.main([str(src), "--out-dir", tmp, "--formats", "png", "--page-index", "2"])
            self.assertEqual(rc, 0)
            self.assertTrue((Path(tmp) / "book-p2.png").is_file())

            # Empty format string returns non-zero exit code.
            self.assertEqual(drawio_export.main([str(src), "--formats", ""]), 1)


if __name__ == "__main__":
    unittest.main()
