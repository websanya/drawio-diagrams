"""Export artifact parsers and live Draw.io Desktop CI smoke tests.

The pure-stdlib parser unit tests always run in normal CI. Live native export
tests run when DRAWIO_RUN_EXPORT_SMOKE=1 is set (for example, in the
export-smoke GitHub Actions workflow with a pinned Draw.io Desktop package).
"""

from __future__ import annotations

import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "skills/drawio-diagrams/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import drawio_export
import drawio_kit
import validate_drawio

MULTIPAGE_FIXTURE = REPO_ROOT / "tests/fixtures/multipage.drawio"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _make_png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _build_minimal_png(*, extra_chunks: list[tuple[bytes, bytes]] | None = None) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    raw_scanlines = b"\x00" + (b"\xff\xff\xff" * 2) + b"\x00" + (b"\xff\xff\xff" * 2)
    idat = zlib.compress(raw_scanlines)
    chunks = [_make_png_chunk(b"IHDR", ihdr)]
    if extra_chunks:
        for ctype, cdata in extra_chunks:
            chunks.append(_make_png_chunk(ctype, cdata))
    chunks.append(_make_png_chunk(b"IDAT", idat))
    chunks.append(_make_png_chunk(b"IEND", b""))
    return PNG_SIGNATURE + b"".join(chunks)


def parse_png_artifact(path: Path) -> tuple[int, int, dict[str, str]]:
    """Validate PNG signature, chunk CRCs, IHDR/IEND, and extract text chunks."""
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path}: invalid PNG signature")

    offset = len(PNG_SIGNATURE)
    width = 0
    height = 0
    saw_ihdr = False
    saw_iend = False
    text_chunks: dict[str, str] = {}

    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError(f"{path}: truncated PNG chunk header at offset {offset}")
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        chunk_type = data[offset + 4 : offset + 8]
        chunk_start = offset + 8
        chunk_end = chunk_start + length
        crc_end = chunk_end + 4
        if crc_end > len(data):
            raise ValueError(f"{path}: truncated PNG chunk {chunk_type!r}")
        chunk_data = data[chunk_start:chunk_end]
        expected_crc = struct.unpack(">I", data[chunk_end:crc_end])[0]
        actual_crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError(f"{path}: CRC mismatch in {chunk_type!r}")

        if chunk_type == b"IHDR":
            if len(chunk_data) != 13:
                raise ValueError(f"{path}: invalid IHDR length {len(chunk_data)}")
            width, height = struct.unpack(">II", chunk_data[:8])
            saw_ihdr = True
        elif chunk_type == b"tEXt":
            key_b, sep, val_b = chunk_data.partition(b"\x00")
            if sep:
                text_chunks[key_b.decode("latin-1")] = val_b.decode("latin-1")
        elif chunk_type == b"zTXt":
            key_b, sep, rest = chunk_data.partition(b"\x00")
            if sep and len(rest) >= 1 and rest[0] == 0:
                text_chunks[key_b.decode("latin-1")] = zlib.decompress(rest[1:]).decode("latin-1")
        elif chunk_type == b"iTXt":
            key_b, sep, raw_rest = chunk_data.partition(b"\x00")
            if sep and len(raw_rest) >= 2:
                comp_flag = raw_rest[0]
                comp_method = raw_rest[1]
                after_flags = raw_rest[2:]
                _lang_b, sep1, after_lang = after_flags.partition(b"\x00")
                _trans_b, sep2, text_b = after_lang.partition(b"\x00")
                if sep1 and sep2:
                    if comp_flag == 1 and comp_method == 0:
                        text_b = zlib.decompress(text_b)
                    text_chunks[key_b.decode("latin-1")] = text_b.decode("utf-8")
        elif chunk_type == b"IEND":
            saw_iend = True
            offset = crc_end
            break

        offset = crc_end

    if not saw_ihdr or width <= 0 or height <= 0:
        raise ValueError(f"{path}: missing or empty IHDR ({width}x{height})")
    if not saw_iend:
        raise ValueError(f"{path}: missing IEND chunk")
    return width, height, text_chunks


def parse_embedded_mxfile(payload: str, *, origin: Path) -> ET.Element:
    """Parse an embedded draw.io mxfile or mxGraphModel payload (raw or URL-encoded XML)."""
    candidate = payload.strip()
    if not candidate:
        raise ValueError(f"{origin}: embedded diagram payload is empty")
    if not candidate.startswith("<"):
        candidate = urllib.parse.unquote(candidate).strip()
    root = ET.fromstring(candidate)
    if root.tag == "mxfile":
        if not root.findall("diagram"):
            raise ValueError(f"{origin}: embedded <mxfile> has no <diagram> elements")
        return root
    if root.tag == "mxGraphModel":
        if root.find("root") is None:
            raise ValueError(f"{origin}: embedded <mxGraphModel> has no <root> element")
        return root
    raise ValueError(f"{origin}: expected <mxfile> or <mxGraphModel> root, got <{root.tag}>")


def extract_embedded_mxfile_from_png(path: Path) -> ET.Element:
    """Validate a PNG artifact and parse its embedded draw.io text chunk."""
    _width, _height, text_chunks = parse_png_artifact(path)
    for key in ("mxfile", "mxGraphModel"):
        if key in text_chunks:
            return parse_embedded_mxfile(text_chunks[key], origin=path)
    raise ValueError(f"{path}: missing embedded mxfile/mxGraphModel PNG text chunk (keys: {sorted(text_chunks)})")


def parse_svg_artifact(path: Path, *, require_embedded: bool = False) -> tuple[ET.Element, ET.Element | None]:
    """Validate SVG XML root, dimensions, and optional embedded draw.io payload."""
    root = ET.parse(path).getroot()
    local_name = root.tag.rsplit("}", 1)[-1]
    if local_name != "svg":
        raise ValueError(f"{path}: expected <svg> root, got <{root.tag}>")
    has_dims = bool((root.get("width") and root.get("height")) or root.get("viewBox"))
    if not has_dims:
        raise ValueError(f"{path}: <svg> is missing width/height and viewBox")

    embedded: ET.Element | None = None
    content_attr = root.get("content")
    if require_embedded:
        if not content_attr:
            raise ValueError(f"{path}: missing content attribute for --embed-diagram")
        embedded = parse_embedded_mxfile(content_attr, origin=path)
    elif content_attr:
        embedded = parse_embedded_mxfile(content_attr, origin=path)
    return root, embedded


def verify_pdf_artifact(path: Path) -> None:
    """Verify PDF header/EOF and, when pypdf is installed, full PDF parsing."""
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError(f"{path}: missing %PDF- header")
    if b"%%EOF" not in data[-1024:]:
        raise ValueError(f"{path}: missing %%EOF trailer")

    try:
        import pypdf
    except ImportError:
        return

    reader = pypdf.PdfReader(str(path))
    if len(reader.pages) < 1:
        raise ValueError(f"{path}: pypdf parsed zero pages")


def verify_png_decode_if_pillow_installed(path: Path) -> None:
    """Decode a PNG completely via Pillow when Pillow is available."""
    try:
        from PIL import Image
    except ImportError:
        return

    with Image.open(path) as img:
        img.load()
        if img.width <= 0 or img.height <= 0:
            raise ValueError(f"{path}: Pillow decoded empty dimensions {img.size}")


def _svg_all_text(root: ET.Element) -> str:
    return " ".join(part.strip() for part in root.itertext() if part and part.strip())


class ExportArtifactParserUnitTests(unittest.TestCase):
    def test_multipage_fixture_passes_source_validator(self) -> None:
        self.assertTrue(MULTIPAGE_FIXTURE.is_file())
        rc = validate_drawio.main(["--strict-warnings", "--check-no-yo", str(MULTIPAGE_FIXTURE)])
        self.assertEqual(rc, 0)

    def test_png_embedded_mxfile_raw_url_encoded_ztxt_and_itxt(self) -> None:
        sample_xml = (
            '<mxfile host="Electron" compressed="false">'
            '<diagram id="AbCdEfGhIjKlMnOpQrSt" name="Overview">'
            '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel>'
            "</diagram></mxfile>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            raw_png = tmp_dir / "raw.png"
            raw_png.write_bytes(_build_minimal_png(extra_chunks=[(b"tEXt", b"mxfile\x00" + sample_xml.encode())]))
            mx = extract_embedded_mxfile_from_png(raw_png)
            self.assertEqual(mx.find("diagram").get("name"), "Overview")  # type: ignore[union-attr]

            encoded_payload = urllib.parse.quote(sample_xml, safe="").encode("latin-1")
            enc_png = tmp_dir / "encoded.png"
            enc_png.write_bytes(_build_minimal_png(extra_chunks=[(b"tEXt", b"mxfile\x00" + encoded_payload)]))
            mx_enc = extract_embedded_mxfile_from_png(enc_png)
            self.assertEqual(mx_enc.find("diagram").get("id"), "AbCdEfGhIjKlMnOpQrSt")  # type: ignore[union-attr]

            ztxt_png = tmp_dir / "ztxt.png"
            ztxt_data = b"mxfile\x00\x00" + zlib.compress(sample_xml.encode("utf-8"))
            ztxt_png.write_bytes(_build_minimal_png(extra_chunks=[(b"zTXt", ztxt_data)]))
            self.assertEqual(extract_embedded_mxfile_from_png(ztxt_png).tag, "mxfile")

            drawio_desktop_ztxt = tmp_dir / "desktop-ztxt.png"
            quoted_with_decl = urllib.parse.quote("<?xml version='1.0' encoding='utf-8'?>\n" + sample_xml, safe="")
            desktop_data = b"mxGraphModel\x00\x00" + zlib.compress(quoted_with_decl.encode("latin-1"))
            drawio_desktop_ztxt.write_bytes(_build_minimal_png(extra_chunks=[(b"zTXt", desktop_data)]))
            self.assertEqual(extract_embedded_mxfile_from_png(drawio_desktop_ztxt).tag, "mxfile")

            itxt_png = tmp_dir / "itxt.png"
            itxt_data = b"mxfile\x00\x01\x00\x00\x00" + zlib.compress(sample_xml.encode("utf-8"))
            itxt_png.write_bytes(_build_minimal_png(extra_chunks=[(b"iTXt", itxt_data)]))
            self.assertEqual(extract_embedded_mxfile_from_png(itxt_png).tag, "mxfile")

    def test_png_rejects_missing_or_malformed_payload_and_bad_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            no_embed = tmp_dir / "plain.png"
            no_embed.write_bytes(_build_minimal_png())
            with self.assertRaises(ValueError):
                extract_embedded_mxfile_from_png(no_embed)

            bad_xml = tmp_dir / "bad-xml.png"
            bad_xml.write_bytes(_build_minimal_png(extra_chunks=[(b"tEXt", b"mxfile\x00<not-mxfile/>")]))
            with self.assertRaises(ValueError):
                extract_embedded_mxfile_from_png(bad_xml)

            corrupt = tmp_dir / "corrupt.png"
            corrupt.write_bytes(b"not-a-png")
            with self.assertRaises(ValueError):
                parse_png_artifact(corrupt)

    def test_svg_and_pdf_parser_checks(self) -> None:
        sample_xml = '<mxfile host="Electron"><diagram id="AbCdEfGhIjKlMnOpQrSt" name="Overview"><mxGraphModel/></diagram></mxfile>'
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            svg_ok = tmp_dir / "ok.svg"
            escaped = sample_xml.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
            svg_ok.write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" content="{escaped}"></svg>',
                encoding="utf-8",
            )
            _svg_root, embedded = parse_svg_artifact(svg_ok, require_embedded=True)
            self.assertIsNotNone(embedded)
            self.assertEqual(embedded.find("diagram").get("name"), "Overview")  # type: ignore[union-attr]

            svg_no_embed = tmp_dir / "no-embed.svg"
            svg_no_embed.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"></svg>',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                parse_svg_artifact(svg_no_embed, require_embedded=True)

            bad_pdf = tmp_dir / "bad.pdf"
            bad_pdf.write_bytes(b"not a pdf")
            with self.assertRaises(ValueError):
                verify_pdf_artifact(bad_pdf)


@unittest.skipUnless(
    os.environ.get("DRAWIO_RUN_EXPORT_SMOKE") == "1",
    "Set DRAWIO_RUN_EXPORT_SMOKE=1 to run live Draw.io Desktop export smoke tests.",
)
class LiveDrawioExportSmokeTests(unittest.TestCase):
    def test_multipage_png_svg_pdf_export_and_embedded_payloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            exported = drawio_export.export_drawio(
                MULTIPAGE_FIXTURE,
                out_dir=out_dir,
                formats=("png", "svg", "pdf"),
                all_pages=True,
                scale=2,
                border=10,
                embed_diagram=True,
            )

            expected_names = [
                "01-overview.png",
                "01-overview.svg",
                "01-overview.pdf",
                "02-workers.png",
                "02-workers.svg",
                "02-workers.pdf",
            ]
            self.assertEqual([p.name for p in exported], expected_names)

            for name in ("01-overview.png", "02-workers.png"):
                png_path = out_dir / name
                drawio_export.verify_exported_artifact(png_path, "png", embed_diagram=True)
                verify_png_decode_if_pillow_installed(png_path)
                mx = extract_embedded_mxfile_from_png(png_path)
                self.assertGreaterEqual(len(mx.findall("diagram")), 1)

            svg1_path = out_dir / "01-overview.svg"
            svg2_path = out_dir / "02-workers.svg"
            drawio_export.verify_exported_artifact(svg1_path, "svg", embed_diagram=True)
            drawio_export.verify_exported_artifact(svg2_path, "svg", embed_diagram=True)
            svg1_root, svg1_mx = parse_svg_artifact(svg1_path, require_embedded=True)
            svg2_root, svg2_mx = parse_svg_artifact(svg2_path, require_embedded=True)
            self.assertIsNotNone(svg1_mx)
            self.assertIsNotNone(svg2_mx)

            svg1_text = _svg_all_text(svg1_root)
            svg2_text = _svg_all_text(svg2_root)
            self.assertIn("Overview Producer", svg1_text)
            self.assertNotIn("Worker Pool", svg1_text)
            self.assertIn("Worker Pool", svg2_text)
            self.assertNotIn("Overview Producer", svg2_text)

            for name in ("01-overview.pdf", "02-workers.pdf"):
                pdf_path = out_dir / name
                drawio_export.verify_exported_artifact(pdf_path, "pdf")
                verify_pdf_artifact(pdf_path)

    def test_editorial_light_page_exports_with_embedded_payload_and_clean_border(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            book = drawio_kit.DiagramBook()
            page = drawio_kit.DiagramPage("EditorialLight", preset="editorial-light", width=640, height=420)
            page.header("Editorial Light", "v1.1.0 smoke", eyebrow="SMOKE")
            card_a = page.card(40, 120, 240, 110, "Ingest", "Queue and fan out", role="blue")
            card_b = page.card(360, 120, 240, 110, "Workers", "Process events", role="teal")
            page.edge(card_a, card_b, label="events", exit_port=(1, 0.5), entry_port=(0, 0.5))
            page.zone(40, 270, 280, 110, "Runtime")
            page.legend(360, 270, 240, [("flow", "sync flow"), ("dash", "async hop")])
            book.add_page(page)
            src = tmp_dir / "editorial.drawio"
            book.write(src)

            out_dir = tmp_dir / "out"
            exported = drawio_export.export_drawio(
                src, out_dir=out_dir, formats=("png", "svg"), scale=2, border=15, embed_diagram=True
            )
            self.assertEqual([p.name for p in exported], ["editorial.png", "editorial.svg"])
            png_path, svg_path = exported

            drawio_export.verify_exported_artifact(png_path, "png", embed_diagram=True)
            drawio_export.verify_exported_artifact(svg_path, "svg", embed_diagram=True)

            mx_png = extract_embedded_mxfile_from_png(png_path)
            self.assertGreaterEqual(len(mx_png.findall("diagram")), 1)

            svg_root, svg_mx = parse_svg_artifact(svg_path, require_embedded=True)
            self.assertIsNotNone(svg_mx)
            self.assertIn("Ingest", _svg_all_text(svg_root))

            try:
                from PIL import Image
            except ImportError:
                self.skipTest("Pillow is required for editorial corner-pixel checks")
            with Image.open(png_path) as img:
                rgb = img.convert("RGB")
                width, height = rgb.size
                expected = (0xF8, 0xF4, 0xEC)
                for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
                    pixel = rgb.getpixel(corner)
                    for channel, target in zip(pixel, expected, strict=True):
                        self.assertLessEqual(abs(channel - target), 4, f"corner {corner} drift > 4")

    def test_editorial_dark_page_exports_with_embedded_payload_and_clean_border(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            book = drawio_kit.DiagramBook()
            page = drawio_kit.DiagramPage("EditorialDark", preset="editorial-dark", width=640, height=420)
            page.header("Editorial Dark", "v1.1.0 smoke", eyebrow="SMOKE")
            card_a = page.card(40, 120, 240, 110, "Ingest", "Queue and fan out", role="blue")
            card_b = page.card(360, 120, 240, 110, "Workers", "Process events", role="teal")
            page.edge(card_a, card_b, label="events", exit_port=(1, 0.5), entry_port=(0, 0.5))
            page.zone(40, 270, 280, 110, "Runtime")
            page.legend(360, 270, 240, [("flow", "sync flow"), ("dash", "async hop")])
            book.add_page(page)
            src = tmp_dir / "editorial.drawio"
            book.write(src)

            out_dir = tmp_dir / "out"
            exported = drawio_export.export_drawio(
                src, out_dir=out_dir, formats=("png", "svg"), scale=2, border=15, embed_diagram=True
            )
            self.assertEqual([p.name for p in exported], ["editorial.png", "editorial.svg"])
            png_path, svg_path = exported

            drawio_export.verify_exported_artifact(png_path, "png", embed_diagram=True)
            drawio_export.verify_exported_artifact(svg_path, "svg", embed_diagram=True)

            mx_png = extract_embedded_mxfile_from_png(png_path)
            self.assertGreaterEqual(len(mx_png.findall("diagram")), 1)

            svg_root, svg_mx = parse_svg_artifact(svg_path, require_embedded=True)
            self.assertIsNotNone(svg_mx)
            self.assertIn("Ingest", _svg_all_text(svg_root))

            try:
                from PIL import Image
            except ImportError:
                self.skipTest("Pillow is required for editorial corner-pixel checks")
            with Image.open(png_path) as img:
                rgb = img.convert("RGB")
                width, height = rgb.size
                expected = (0x14, 0x11, 0x22)
                for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
                    pixel = rgb.getpixel(corner)
                    for channel, target in zip(pixel, expected, strict=True):
                        self.assertLessEqual(abs(channel - target), 4, f"corner {corner} drift > 4")

    def test_single_page_index_targets_requested_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            exported = drawio_export.export_drawio(
                MULTIPAGE_FIXTURE,
                out_dir=out_dir,
                formats=("svg",),
                page_index=2,
                embed_diagram=True,
            )
            self.assertEqual([p.name for p in exported], ["multipage-p2.svg"])
            drawio_export.verify_exported_artifact(exported[0], "svg", embed_diagram=True)
            svg_root, embedded = parse_svg_artifact(exported[0], require_embedded=True)
            self.assertIsNotNone(embedded)
            svg_text = _svg_all_text(svg_root)
            self.assertIn("Worker Pool", svg_text)
            self.assertNotIn("Overview Producer", svg_text)

    def test_export_only_preserves_manual_edits_byte_for_byte(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = tmp_dir / "edited.drawio"
            shutil.copyfile(MULTIPAGE_FIXTURE, src)

            edited_xml = src.read_text(encoding="utf-8").replace("Overview Producer", "Manual Edit Producer", 1)
            src.write_text(edited_xml, encoding="utf-8")
            before_bytes = src.read_bytes()
            before_sha = hashlib.sha256(before_bytes).hexdigest()

            out_dir = tmp_dir / "out"

            def fail_if_rebuilt(_presets_file: Path | None) -> drawio_kit.DiagramBook:
                raise AssertionError("build_fn must not run when --export-only is passed")

            rc = drawio_kit.run_build_cli(
                src,
                fail_if_rebuilt,
                argv=[
                    "--export-only",
                    "--out-dir",
                    str(out_dir),
                    "--formats",
                    "png,svg",
                    "--embed-diagram",
                ],
            )
            self.assertEqual(rc, 0)
            self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), before_sha)
            self.assertEqual(src.read_bytes(), before_bytes)

            png_path = out_dir / "01-overview.png"
            svg_path = out_dir / "01-overview.svg"
            drawio_export.verify_exported_artifact(png_path, "png", embed_diagram=True)
            drawio_export.verify_exported_artifact(svg_path, "svg", embed_diagram=True)
            verify_png_decode_if_pillow_installed(png_path)
            extract_embedded_mxfile_from_png(png_path)

            svg_root, embedded = parse_svg_artifact(svg_path, require_embedded=True)
            self.assertIsNotNone(embedded)
            self.assertIn("Manual Edit Producer", _svg_all_text(svg_root))


if __name__ == "__main__":
    unittest.main()
