"""Unit tests for validate_drawio.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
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
                  </root>
                </mxGraphModel>
              </diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("DUPLICATE_ID", codes)
        self.assertIn("DANGLING_TARGET", codes)

    def test_detects_overlap_out_of_bounds_secret_and_yo(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="false">
              <diagram id="AbCdEfGhIjKlMnOpQrSt" name="Problems">
                <mxGraphModel page="1" pageWidth="400" pageHeight="300">
                  <root>
                    <mxCell id="0"/>
                    <mxCell id="1" parent="0"/>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-1" value="Отчёт" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#000000;">
                      <mxGeometry x="20" y="20" width="140" height="60" as="geometry"/>
                    </mxCell>
                    <mxCell id="AbCdEfGhIjKlMnOpQrSt-2" value="AKIAIOSFODNN7EXAMPLE" vertex="1" parent="1" style="rounded=1;fillColor=#FFFFFF;strokeColor=#000000;">
                      <mxGeometry x="80" y="40" width="360" height="60" as="geometry"/>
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

    def test_detects_compressed_xml_and_synthetic_ids(self) -> None:
        path = self._write_temp(
            """<?xml version="1.0" encoding="utf-8"?>
            <mxfile host="Electron" compressed="true">
              <diagram id="p1" name="Page 1">eJzLSM3JyQcAAscBGA==</diagram>
            </mxfile>"""
        )
        codes = {i.code for i in validate_drawio.validate_file(path)}
        self.assertIn("COMPRESSED_XML", codes)
        self.assertIn("COMPRESSED_DIAGRAM", codes)

    def test_diagram_tab_yo_and_swimlane_no_false_overlap(self) -> None:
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


if __name__ == "__main__":
    unittest.main()
