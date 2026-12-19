"""Unit tests for validate_drawio.py."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills/drawio-diagrams/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import validate_drawio


class ValidateDrawioTests(unittest.TestCase):
    def _write_temp(self, xml: str) -> Path:
        with tempfile.NamedTemporaryFile("w", suffix=".drawio", delete=False, encoding="utf-8") as tmp:
            tmp.write(xml)
            path = Path(tmp.name)
        self.addCleanup(lambda: path.unlink(missing_ok=True))
        return path

    def test_examples_pass_strict_validation(self) -> None:
        example_files = sorted((REPO / "examples").glob("*.drawio"))
        self.assertGreaterEqual(len(example_files), 3)
        for path in example_files:
            issues = validate_drawio.validate_file(path, check_no_yo=True)
            self.assertEqual(issues, [], f"Unexpected issues in {path.name}: {[i.format() for i in issues]}")

    def test_detects_duplicate_ids_and_dangling_edge(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQrSt" name="Broken">
                <mxGraphModel page="1" pageWidth="500" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="A" vertex="1" parent="1" style="rounded=1;">
                      <mxGeometry x="20" y="20" width="100" height="50" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="Dup" vertex="1" parent="1" style="rounded=1;">
                      <mxGeometry x="200" y="20" width="100" height="50" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-2" value="" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQrSt-1" target="missing-id" style="edgeStyle=orthogonalEdgeStyle;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-3" value="" edge="1" parent="1" style="edgeStyle=orthogonalEdgeStyle;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("DUPLICATE_ID", codes)
        self.assertIn("DANGLING_TARGET", codes)
        self.assertIn("UNANCHORED_EDGE", codes)

    def test_detects_overlap_out_of_bounds_secrets_and_yo(self) -> None:
        fake_aws = "AKIA" + "IOSFODNN7EXAMPLE"
        fake_pg = "postgres://admin:" + "SuperSecret99@db.internal/app"
        path = self._write_temp(
            f"""<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQrSt" name="Problems">
                <mxGraphModel page="1" pageWidth="400" pageHeight="300">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="Отчёт" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#000000;">
                      <mxGeometry x="20" y="20" width="140" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-2" value="{fake_aws}" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#000000;">
                      <mxGeometry x="80" y="40" width="360" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-3" value="{fake_pg}" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#000000;">
                      <mxGeometry x="20" y="140" width="320" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        issues = validate_drawio.validate_file(path, check_no_yo=True)
        by_code = {i.code: i.severity for i in issues}
        self.assertEqual(by_code.get("NODE_OVERLAP"), "ERROR")
        self.assertEqual(by_code.get("OUT_OF_BOUNDS"), "ERROR")
        self.assertEqual(by_code.get("SECRET_DETECTED"), "ERROR")
        self.assertEqual(by_code.get("CYRILLIC_YO"), "ERROR")

    def test_legitimate_auth_doc_labels_do_not_trigger_secret_false_positive(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQrSt" name="Auth Architecture">
                <mxGraphModel page="1" pageWidth="600" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="Header: api_key: X-API-KEY&lt;br&gt;password: hashed with bcrypt&lt;br&gt;secret: vault://prod/auth" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                      <mxGeometry x="20" y="20" width="320" height="100" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertNotIn("SECRET_DETECTED", codes)

    def test_detects_compressed_xml_synthetic_ids_and_external_image(self) -> None:
        compressed_path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="true">
              <diagram id="p1" name="Page 1">eJzLSM3JyQcAAscBGA==</diagram>
            </mxfile>"""
        )
        c_codes = {i.code for i in validate_drawio.validate_file(compressed_path)}
        self.assertIn("COMPRESSED_XML", c_codes)
        self.assertIn("COMPRESSED_DIAGRAM", c_codes)
        self.assertIn("NON_NATIVE_DIAGRAM_ID", c_codes)

        synth_path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="app.diagrams.net">
              <diagram id="architecture" name="HandCoded">
                <mxGraphModel page="1" pageWidth="500" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="gateway" value="Gateway" vertex="1" parent="1" style="shape=image;image=https://example.com/icon.png;">
                      <mxGeometry x="20" y="20" width="120" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-9" value="BrokenIcon" vertex="1" parent="1" style="shape=image;image=data:image/png;base64,AAAA;">
                      <mxGeometry x="180" y="20" width="80" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        s_codes = {i.code for i in validate_drawio.validate_file(synth_path)}
        self.assertIn("SYNTHETIC_IDS", s_codes)
        self.assertIn("NON_NATIVE_DIAGRAM_ID", s_codes)
        self.assertIn("NON_NATIVE_HOST", s_codes)
        self.assertIn("MISSING_COMPRESSED_ATTR", s_codes)
        self.assertIn("EXTERNAL_IMAGE", s_codes)
        self.assertIn("BROKEN_IMAGE_DATA_URI", s_codes)

    def test_handles_invalid_geometry_relative_ports_and_html_font_tags(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQrSt" name="DesktopEdited">
                <mxGraphModel page="1" pageWidth="500" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="BadGeo" vertex="1" parent="1" style="rounded=1;">
                      <mxGeometry x="20" y="20" width="800px" height="50" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-2" value="Port" vertex="1" parent="AbCdEfGhIjKlMnOpQrSt-1" style="rounded=1;">
                      <mxGeometry x="0.5" y="0" width="0.5" height="0.5" relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-3" value="&lt;font style=&quot;font-size: 28px;&quot;&gt;&lt;b&gt;SuperLongUnbreakableHeadingToken&lt;/b&gt;&lt;/font&gt;" vertex="1" parent="1" style="rounded=1;whiteSpace=wrap;spacing=10;spacingLeft=10;spacingRight=10;">
                      <mxGeometry x="20" y="120" width="120" height="40" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        issues = validate_drawio.validate_file(path)
        codes_by_cell = {(i.cell_id, i.code) for i in issues}
        self.assertIn(("AbCdEfGhIjKlMnOpQrSt-1", "INVALID_GEOMETRY"), codes_by_cell)
        # Relative child port must not produce false TEXT_HEIGHT_OVERFLOW or TEXT_WIDTH_OVERFLOW.
        self.assertNotIn(("AbCdEfGhIjKlMnOpQrSt-2", "TEXT_HEIGHT_OVERFLOW"), codes_by_cell)
        self.assertNotIn(("AbCdEfGhIjKlMnOpQrSt-2", "TEXT_WIDTH_OVERFLOW"), codes_by_cell)
        # <font style="font-size: 28px"><b>...</b></font> inside narrow padded box must flag overflow.
        self.assertIn(("AbCdEfGhIjKlMnOpQrSt-3", "TEXT_WIDTH_OVERFLOW"), codes_by_cell)

    def test_diagram_tab_yo_swimlane_and_cli_json_strict(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQrSt" name="Отчёт">
                <mxGraphModel page="1" pageWidth="500" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="Lane" vertex="1" parent="1" style="swimlane=1;fillColor=#F8FAFC;strokeColor=#CBD5E1;">
                      <mxGeometry x="20" y="20" width="300" height="200" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-2" value="Worker" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#000000;">
                      <mxGeometry x="60" y="80" width="120" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        issues = validate_drawio.validate_file(path, check_no_yo=True)
        codes = {i.code for i in issues}
        self.assertIn("CYRILLIC_YO", codes)
        self.assertNotIn("NODE_OVERLAP", codes)

        # CLI --strict-warnings --json returns exit code 1 on WARNING (without --check-no-yo) and emits valid JSON.
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = validate_drawio.main(["--strict-warnings", "--json", str(path)])
        self.assertEqual(rc, 1)
        payload = json.loads(buf.getvalue())
        self.assertIn(str(path), payload)
        self.assertEqual(payload[str(path)][0]["code"], "CYRILLIC_YO")

    def test_detects_edge_crossing_through_node_and_z_order(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr12" name="Routing">
                <mxGraphModel page="1" pageWidth="700" pageHeight="500">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-1" value="A" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                      <mxGeometry x="40" y="60" width="120" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-2" value="B" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                      <mxGeometry x="40" y="260" width="120" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-3" value="Blocker" vertex="1" parent="1" style="rounded=1;fillColor=#FFFBEB;strokeColor=#E9C879;">
                      <mxGeometry x="260" y="160" width="140" height="80" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-4" value="C" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                      <mxGeometry x="500" y="60" width="120" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-5" value="D" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                      <mxGeometry x="500" y="260" width="120" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-6" value="cross1" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr12-1" target="AbCdEfGhIjKlMnOpQr12-5" style="html=1;endArrow=block;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr12-7" value="cross2" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr12-2" target="AbCdEfGhIjKlMnOpQr12-4" style="html=1;endArrow=block;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("EDGE_CROSSING", codes)
        self.assertIn("EDGE_THROUGH_NODE", codes)
        self.assertIn("Z_ORDER_VIOLATION", codes)

    def test_notation_specific_checks_c4_sequence_and_er(self) -> None:
        c4_path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr34" name="C4">
                <mxGraphModel page="1" pageWidth="600" pageHeight="300">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr34-3" value="" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr34-1" target="AbCdEfGhIjKlMnOpQr34-2" style="edgeStyle=orthogonalEdgeStyle;endArrow=block;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr34-1" value="API" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                      <mxGeometry x="40" y="80" width="140" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr34-2" value="DB" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                      <mxGeometry x="340" y="80" width="140" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        self.assertIn(
            "C4_UNLABELED_RELATIONSHIP", {i.code for i in validate_drawio.validate_file(c4_path, notation="c4")}
        )
        self.assertIn("ER_MISSING_CARDINALITY", {i.code for i in validate_drawio.validate_file(c4_path, notation="er")})

        seq_path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr56" name="Seq">
                <mxGraphModel page="1" pageWidth="600" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr56-1" value="" edge="1" parent="1" style="dashed=1;startArrow=none;endArrow=none;">
                      <mxGeometry relative="1" as="geometry">
                        <mxPoint x="120" y="90" as="sourcePoint"/>
                        <mxPoint x="120" y="340" as="targetPoint"/>
                      </mxGeometry>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr56-2" value="second first" edge="1" parent="1" style="endArrow=block;">
                      <mxGeometry relative="1" as="geometry">
                        <mxPoint x="120" y="220" as="sourcePoint"/>
                        <mxPoint x="380" y="220" as="targetPoint"/>
                      </mxGeometry>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr56-3" value="" edge="1" parent="1" style="endArrow=block;">
                      <mxGeometry relative="1" as="geometry">
                        <mxPoint x="380" y="150" as="sourcePoint"/>
                        <mxPoint x="120" y="150" as="targetPoint"/>
                      </mxGeometry>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        seq_codes = {i.code for i in validate_drawio.validate_file(seq_path, notation="sequence")}
        self.assertIn("SEQ_UNLABELED_MESSAGE", seq_codes)
        self.assertIn("SEQ_NON_MONOTONIC_Y", seq_codes)
        self.assertNotIn("EDGE_CROSSING", seq_codes)

    def test_exact_rect_segment_distance_and_attached_edge_through_node(self) -> None:
        # Exact distance from vertical segment (200,50)-(200,99) to wide rect (100,100,400,20) is 1.0px.
        dist = validate_drawio._dist_rect_to_segment((100.0, 100.0, 400.0, 20.0), (200.0, 50.0), (200.0, 99.0))
        self.assertAlmostEqual(dist, 1.0, places=6)

        # Attached A -> C passes right through B (only 2px gap between A and B).
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr77" name="TightPass">
                <mxGraphModel page="1" pageWidth="600" pageHeight="240">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr77-4" value="direct" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr77-1" target="AbCdEfGhIjKlMnOpQr77-3" style="html=1;endArrow=block;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr77-1" value="A" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                      <mxGeometry x="40" y="80" width="100" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr77-2" value="B" vertex="1" parent="1" style="rounded=1;fillColor=#FFFBEB;strokeColor=#E9C879;">
                      <mxGeometry x="142" y="80" width="100" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr77-3" value="C" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                      <mxGeometry x="360" y="80" width="100" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("EDGE_THROUGH_NODE", codes)

    def test_notation_guards_do_not_hide_unlabeled_edges_inside_zones_or_near_headers(self) -> None:
        # Solid zone (container=1) with an unlabeled edge inside and a nearby subtitle must still flag C4.
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr88" name="C4Zone">
                <mxGraphModel page="1" pageWidth="700" pageHeight="400">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-10" value="" vertex="1" parent="1" style="rounded=1;container=1;fillColor=#F8FAFC;strokeColor=#CBD5E1;">
                      <mxGeometry x="30" y="60" width="520" height="240" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-11" value="System Title" vertex="1" parent="1" style="text;html=1;fontSize=20;fontStyle=1;strokeColor=none;fillColor=none;">
                      <mxGeometry x="140" y="100" width="240" height="30" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-12" value="" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr88-1" target="AbCdEfGhIjKlMnOpQr88-2" style="edgeStyle=orthogonalEdgeStyle;endArrow=block;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-13" value="" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr88-1" target="AbCdEfGhIjKlMnOpQr88-3" style="dashed=1;startArrow=none;endArrow=none;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-1" value="API" vertex="1" parent="1" style="rounded=1;fillColor=#EFF6FF;strokeColor=#93B4ED;">
                      <mxGeometry x="60" y="100" width="100" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-2" value="DB" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                      <mxGeometry x="380" y="100" width="100" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr88-3" value="Worker" vertex="1" parent="1" style="rounded=1;fillColor=#ECFDF5;strokeColor=#82C7B4;">
                      <mxGeometry x="60" y="220" width="100" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        issues = validate_drawio.validate_file(path, notation="c4")
        c4_cells = {i.cell_id for i in issues if i.code == "C4_UNLABELED_RELATIONSHIP"}
        self.assertIn("AbCdEfGhIjKlMnOpQr88-12", c4_cells)
        # Vertical dashed arrowless edge between attached nodes must NOT be treated as a lifeline.
        self.assertIn("AbCdEfGhIjKlMnOpQr88-13", c4_cells)

    def test_detects_dark_fallback_font_color_and_low_nontext_contrast(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr99" name="ContrastCheck">
                <mxGraphModel page="1" pageWidth="600" pageHeight="300" background="#FFFFFF">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr99-3" value="faint" edge="1" parent="1" source="AbCdEfGhIjKlMnOpQr99-1" target="AbCdEfGhIjKlMnOpQr99-2" style="edgeStyle=orthogonalEdgeStyle;strokeColor=#CBD5E1;endArrow=block;">
                      <mxGeometry relative="1" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr99-1" value="&lt;font color=&quot;#FFFFFF&quot;&gt;DarkCard&lt;/font&gt;" vertex="1" parent="1" style="rounded=1;fillColor=#1C243D;strokeColor=#4F83DB;">
                      <mxGeometry x="40" y="80" width="140" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr99-2" value="FaintBox" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#CFCFCF;fontColor=#111111;">
                      <mxGeometry x="340" y="80" width="140" height="60" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        default_codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("DARK_FALLBACK_FONT_COLOR", default_codes)
        self.assertNotIn("LOW_NONTEXT_CONTRAST", default_codes)

        contrast_issues = validate_drawio.validate_file(path, check_contrast=True)
        low_ids = {i.cell_id for i in contrast_issues if i.code == "LOW_NONTEXT_CONTRAST"}
        self.assertIn("AbCdEfGhIjKlMnOpQr99-2", low_ids)
        self.assertIn("AbCdEfGhIjKlMnOpQr99-3", low_ids)

    def test_detects_label_on_zone_border(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQr91" name="ZoneOverlap">
                <mxGraphModel page="1" pageWidth="600" pageHeight="300" background="#FFFFFF">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQr91-1" value="" vertex="1" parent="1" style="rounded=1;container=1;dashed=1;fillColor=#F8FAFC;strokeColor=#7C8EA3;">
                      <mxGeometry x="240" y="40" width="260" height="200" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQr91-2" value="crossing border label" vertex="1" parent="1" style="text;html=1;fontSize=12;fillColor=#FFFFFF;strokeColor=none;">
                      <mxGeometry x="190" y="120" width="120" height="24" as="geometry"/>
                    </mxCell>
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("LABEL_ON_ZONE_BORDER", codes)


if __name__ == "__main__":
    unittest.main()
