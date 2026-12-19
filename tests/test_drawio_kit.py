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


def _bg_rect_count(page: drawio_kit.DiagramPage) -> int:
    cells = page.to_element().findall("mxGraphModel/root/mxCell")
    count = 0
    for c in cells:
        style = c.get("style") or ""
        if "movable=0;resizable=0" not in style or c.get("vertex") != "1":
            continue
        geo = c.find("mxGeometry")
        if geo is None:
            continue
        if (
            float(geo.get("x", "1")) == 0.0
            and float(geo.get("y", "1")) == 0.0
            and float(geo.get("width", "-1")) == float(page.width or 0)
            and float(geo.get("height", "-1")) == float(page.height or 0)
        ):
            count += 1
    return count


def _srgb_channel(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return 0.2126 * _srgb_channel(r) + 0.7152 * _srgb_channel(g) + 0.0722 * _srgb_channel(b)


def _contrast_ratio(fg: str, bg: str) -> float:
    lum_fg, lum_bg = _relative_luminance(fg), _relative_luminance(bg)
    lighter, darker = max(lum_fg, lum_bg), min(lum_fg, lum_bg)
    return (lighter + 0.05) / (darker + 0.05)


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

    def test_editorial_presets_mirror_pastel_technical_keys(self) -> None:
        presets = drawio_kit.load_presets(include_user_config=False)
        base = presets["pastel-technical"]
        for name in ("editorial-light", "editorial-dark"):
            cfg = presets[name]
            self.assertEqual(sorted(cfg["roles"]), sorted(base["roles"]), f"{name} role keys")
            self.assertEqual(sorted(cfg["edges"]), sorted(base["edges"]), f"{name} edge keys")
            for role, spec in cfg["roles"].items():
                self.assertEqual(set(spec), set(base["roles"][role]), f"{name} role '{role}' keys")
            for kind, spec in cfg["edges"].items():
                self.assertEqual(set(spec), set(base["edges"][kind]), f"{name} edge '{kind}' keys")

    def test_editorial_presets_exact_palette_anchors(self) -> None:
        presets = drawio_kit.load_presets(include_user_config=False)
        light = presets["editorial-light"]
        dark = presets["editorial-dark"]
        self.assertEqual(light["background"], "#F8F4EC")
        self.assertEqual(dark["background"], "#141122")
        self.assertEqual(light["font"], "Arial")
        self.assertEqual(dark["title_color"], "#F6F1E6")
        self.assertEqual(dark["eyebrow_color"], "#E27996")
        self.assertTrue(light["explicit_bg_rect"])
        self.assertTrue(dark["explicit_bg_rect"])
        self.assertEqual(
            light["roles"]["blue"],
            {"fill": "#EDF2F7", "stroke": "#4D729E", "accent": "#2C4D75", "font": "#241D2E"},
        )
        self.assertEqual(
            dark["roles"]["zone"],
            {"fill": "#1B1633", "stroke": "#6E63A6", "accent": "#ACA3CE", "font": "#C5BDE2", "dashed": True},
        )
        self.assertEqual(light["legend_stroke"], "#8C7D68")
        self.assertEqual(dark["legend_stroke"], "#6E63A6")
        self.assertEqual(light["roles"]["slate"]["stroke"], "#8C7D68")
        self.assertEqual(dark["roles"]["slate"]["stroke"], "#7569AD")
        self.assertEqual(light["adaptive_colors"], "none")
        self.assertEqual(dark["adaptive_colors"], "none")
        self.assertEqual(light["edges"]["flow"], {"stroke": "#6C6076", "font": "#3A3147"})
        self.assertEqual(dark["edges"]["dash"], {"stroke": "#ACA3CE", "font": "#C5BDE2", "dashed": True})

    def test_explicit_bg_rect_default_and_override(self) -> None:
        # Presets without the key keep legacy behavior: no explicit background rect.
        plain = drawio_kit.DiagramPage("Plain", preset="pastel-technical", width=220, height=160)
        self.assertEqual(_bg_rect_count(plain), 0)
        # Editorial presets enable the background rect by default.
        dark = drawio_kit.DiagramPage("Dark", preset="editorial-dark", width=220, height=160)
        self.assertEqual(_bg_rect_count(dark), 1)
        bg = next(
            c for c in dark.to_element().findall("mxGraphModel/root/mxCell") if "movable=0" in (c.get("style") or "")
        )
        self.assertIn("fillColor=#141122", bg.get("style", ""))
        self.assertIn("pointerEvents=0;deletable=0;editable=0;", bg.get("style", ""))
        for preset_name in ("editorial-light", "editorial-dark"):
            ac_page = drawio_kit.DiagramPage("AC", preset=preset_name, width=220, height=160)
            model = ac_page.to_element().find("mxGraphModel")
            assert model is not None
            self.assertEqual(model.get("adaptiveColors"), "none")
        # Explicit arguments still win over preset resolution.
        off = drawio_kit.DiagramPage("D2", preset="editorial-dark", width=220, height=160, explicit_bg_rect=False)
        on = drawio_kit.DiagramPage("P2", preset="pastel-technical", width=220, height=160, explicit_bg_rect=True)
        self.assertEqual(_bg_rect_count(off), 0)
        self.assertEqual(_bg_rect_count(on), 1)

    def test_theme_aware_defaults_for_text_edge_label_and_legend(self) -> None:
        p = drawio_kit.DiagramPage("Theme", preset="editorial-dark", width=640, height=420)
        text_id = p.text(20, 20, 200, 20, "plain note")
        edge_id = p.edge(points=[(20, 380), (300, 380)], label="events")
        edge_bg_id = p.edge(points=[(20, 400), (300, 400)], label="events", label_bg="#201B36")
        label_id = p.edge_label("hint", 300, 360)
        legend_id = p.legend(340, 20, 280, [("flow", "sync"), ("dash", "async")], footnote="note")
        by_id = {c.get("id"): c for c in p.to_element().findall("mxGraphModel/root/mxCell")}

        self.assertIn("fontColor=#F6F1E6", by_id[text_id].get("style", ""))
        self.assertIn("labelBackgroundColor=#141122;", by_id[edge_id].get("style", ""))
        self.assertIn("labelBackgroundColor=#201B36;", by_id[edge_bg_id].get("style", ""))
        label_style = by_id[label_id].get("style", "")
        self.assertIn("fontColor=#C5BDE2", label_style)  # muted_color
        self.assertIn("fillColor=#141122;", label_style)  # edge_label_bg
        frame = by_id[legend_id].get("style", "")
        self.assertIn("fillColor=#201B36", frame)
        self.assertIn("strokeColor=#6E63A6", frame)
        all_styles = " ".join(c.get("style") or "" for c in by_id.values())
        self.assertIn("fontColor=#E8E2D8", all_styles)  # legend_text_color
        self.assertIn("fontColor=#ACA3CE", all_styles)  # legend_footnote_color

    def test_pastel_technical_defaults_are_backwards_compatible(self) -> None:
        p = drawio_kit.DiagramPage("Compat", preset="pastel-technical", width=640, height=420)
        text_id = p.text(20, 20, 200, 20, "plain note")
        edge_id = p.edge(points=[(20, 380), (300, 380)], label="events")
        label_id = p.edge_label("hint", 300, 360)
        legend_id = p.legend(340, 20, 280, [("flow", "sync")], footnote="fn")
        by_id = {c.get("id"): c for c in p.to_element().findall("mxGraphModel/root/mxCell")}

        self.assertIn("fontColor=#334155", by_id[text_id].get("style", ""))
        self.assertIn("labelBackgroundColor=#FFFFFF;", by_id[edge_id].get("style", ""))
        label_style = by_id[label_id].get("style", "")
        self.assertIn("fontColor=#404040", label_style)
        self.assertIn("fillColor=#FFFFFF;", label_style)
        frame = by_id[legend_id].get("style", "")
        self.assertIn("fillColor=#FFFFFF", frame)
        self.assertIn("strokeColor=#7C8EA3", frame)
        all_styles = " ".join(c.get("style") or "" for c in by_id.values())
        self.assertIn("fontColor=#1E293B", all_styles)
        self.assertIn("fontColor=#334155", all_styles)
        self.assertIn("fontColor=#64748B", all_styles)

    def test_card_font_color_falls_back_to_preset_text_color(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            override = Path(tmp) / "tc.json"
            override.write_text(
                json.dumps(
                    {
                        "tc-brand": {
                            "font": "Arial",
                            "text_color": "#0F172A",
                            "roles": {"hero": {"fill": "#EEEEEE", "stroke": "#555555"}},
                        }
                    }
                ),
                encoding="utf-8",
            )
            p = drawio_kit.DiagramPage(
                "TC",
                preset="tc-brand",
                width=400,
                height=200,
                presets_override=override,
                include_user_config=False,
            )
            cid = p.card(20, 20, 260, 90, "Title", "Body", role="hero")
            by_id = {c.get("id"): c for c in p.to_element().findall("mxGraphModel/root/mxCell")}
            self.assertIn("color:#0F172A", by_id[cid].get("value", ""))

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
            self.assertEqual(merged["pastel-technical"]["roles"]["blue"]["stroke"], "#4F83DB")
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

    def test_edge_label_bg_none_disables_backdrop(self) -> None:
        p = drawio_kit.DiagramPage("LblBg", preset="editorial-light", width=400, height=300)
        none_id = p.edge_label("hint", 200, 150, bg=None)
        default_id = p.edge_label("hint", 200, 230)
        by_id = {c.get("id"): c for c in p.to_element().findall("mxGraphModel/root/mxCell")}
        self.assertIn("fillColor=none;", by_id[none_id].get("style", ""))
        self.assertIn("fillColor=#F8F4EC;", by_id[default_id].get("style", ""))

    def test_explicit_background_overrides_edge_label_defaults(self) -> None:
        p = drawio_kit.DiagramPage("Ovr", preset="editorial-light", width=400, height=300, background="#0A0A0A")
        self.assertEqual(p.edge_label_bg, "#0A0A0A")
        edge_id = p.edge(points=[(20, 260), (300, 260)], label="x")
        lbl_id = p.edge_label("y", 200, 230)
        by_id = {c.get("id"): c for c in p.to_element().findall("mxGraphModel/root/mxCell")}
        self.assertIn("labelBackgroundColor=#0A0A0A;", by_id[edge_id].get("style", ""))
        self.assertIn("fillColor=#0A0A0A;", by_id[lbl_id].get("style", ""))
        # Empty-string label_bg means an explicitly transparent edge label backdrop.
        p2 = drawio_kit.DiagramPage("Ovr2", preset="editorial-dark", width=400, height=300)
        e2 = p2.edge(points=[(20, 260), (300, 260)], label="a < b & c\nline 2", label_bg="")
        e3 = p2.edge(points=[(20, 220), (300, 220)], label="raw", label_padding=(0, 0))
        e4 = p2.edge(points=[(20, 180), (300, 180)], label="clamped", label_padding=(-4, 6))
        l_tight = p2.edge_label("pad", 200, 120, pad_y=1, pad_x=6)
        l_wide = p2.edge_label("pad", 200, 160, pad_y=6, pad_x=12)
        by_id2 = {c.get("id"): c for c in p2.to_element().findall("mxGraphModel/root/mxCell")}
        self.assertIn("labelBackgroundColor=none;", by_id2[e2].get("style", ""))
        self.assertEqual(by_id2[e2].get("value"), '<div style="padding:5px 8px;">a &lt; b &amp; c<br>line 2</div>')
        self.assertEqual(by_id2[e3].get("value"), "raw")
        self.assertEqual(by_id2[e4].get("value"), '<div style="padding:0px 6px;">clamped</div>')
        g_tight = by_id2[l_tight].find("mxGeometry")
        g_wide = by_id2[l_wide].find("mxGeometry")
        assert g_tight is not None and g_wide is not None
        self.assertGreater(float(g_wide.get("height", "0")), float(g_tight.get("height", "0")))
        self.assertGreater(float(g_wide.get("width", "0")), float(g_tight.get("width", "0")))

    def test_string_explicit_bg_rect_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            override = Path(tmp) / "strbg.json"
            override.write_text(
                json.dumps({"strbg": {"font": "Arial", "background": "#FFFFFF", "explicit_bg_rect": "false"}}),
                encoding="utf-8",
            )
            p = drawio_kit.DiagramPage(
                "StrBg",
                preset="strbg",
                width=220,
                height=160,
                presets_override=override,
                include_user_config=False,
            )
            self.assertEqual(_bg_rect_count(p), 0)
            p_true = drawio_kit.DiagramPage(
                "StrBgTrue",
                preset="strbg",
                width=220,
                height=160,
                explicit_bg_rect=True,
                presets_override=override,
                include_user_config=False,
            )
            self.assertEqual(_bg_rect_count(p_true), 1)

    def test_box_unknown_role_falls_back_to_preset_legend_defaults(self) -> None:
        p = drawio_kit.DiagramPage("Fb", preset="editorial-dark", width=400, height=300)
        cid = p.box(40, 40, 200, 60, "Mystery", role="nonexistent")
        by_id = {c.get("id"): c for c in p.to_element().findall("mxGraphModel/root/mxCell")}
        style = by_id[cid].get("style", "")
        self.assertIn("fillColor=#201B36", style)  # legend_fill
        self.assertIn("strokeColor=#6E63A6", style)  # legend_stroke
        self.assertIn("fontColor=#F6F1E6", style)  # text_color

    def _full_editorial_book(self, preset_name: str) -> drawio_kit.DiagramBook:
        book = drawio_kit.DiagramBook()
        p = drawio_kit.DiagramPage("Editorial", preset=preset_name, width=800, height=712, include_user_config=False)
        p.header("Editorial overview", "Factual subtitle line", "Eyebrow")
        p.zone(40, 120, 720, 300, "Processing zone")
        a = p.box(80, 170, 200, 70, "Ingest", role="blue")
        b = p.box(340, 170, 200, 70, "Transform", role="teal")
        c = p.card(80, 280, 640, 90, "Store", "Durable log and replicas", role="slate")
        p.edge(a, b, label="queue", kind="blue", exit_port=(1, 0.5), entry_port=(0, 0.5))
        p.edge(b, c, label="write", kind="teal", exit_port=(0.5, 1), entry_port=(0.5, 0))
        p.edge_label("hint", 620, 250)
        p.legend(40, 460, 340, [("flow", "sync call"), ("dash", "async hop")], footnote="note")
        book.add_page(p)
        return book

    def test_validate_drawio_full_editorial_pages_zero_issues(self) -> None:
        import validate_drawio

        for preset_name in ("editorial-light", "editorial-dark"):
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / f"{preset_name}.drawio"
                self._full_editorial_book(preset_name).write(target)
                issues = validate_drawio.validate_file(target, check_no_yo=True)
                self.assertEqual([i.format() for i in issues], [], f"{preset_name}: unexpected issues")

    def test_wcag_contrast_anchors_for_editorial_presets(self) -> None:
        presets = drawio_kit.load_presets(include_user_config=False)
        for name in ("editorial-light", "editorial-dark"):
            cfg = presets[name]
            bg = cfg["background"]
            for key in ("title_color", "subtitle_color", "eyebrow_color", "text_color", "muted_color"):
                self.assertGreaterEqual(_contrast_ratio(cfg[key], bg), 4.5, f"{name} {key}")
            for role, spec in cfg["roles"].items():
                self.assertGreaterEqual(_contrast_ratio(spec["font"], spec["fill"]), 4.5, f"{name} {role} font")
                self.assertGreaterEqual(_contrast_ratio(spec["stroke"], bg), 3.0, f"{name} {role} stroke")
            self.assertGreaterEqual(
                _contrast_ratio(cfg["legend_stroke"], cfg["legend_fill"]), 3.0, f"{name} legend stroke"
            )
            self.assertGreaterEqual(_contrast_ratio(cfg["legend_stroke"], bg), 3.0, f"{name} legend on bg")
            for kind, spec in cfg["edges"].items():
                self.assertGreaterEqual(_contrast_ratio(spec["stroke"], bg), 3.0, f"{name} edge {kind}")

    def test_deterministic_id_and_id_seed_stability(self) -> None:
        import validate_drawio

        id1 = drawio_kit.deterministic_id("order-pipeline:diagram:Main")
        id2 = drawio_kit.deterministic_id("order-pipeline:diagram:Main")
        id3 = drawio_kit.deterministic_id("order-pipeline:diagram:Other")
        self.assertEqual(id1, id2)
        self.assertNotEqual(id1, id3)
        self.assertEqual(len(id1), 20)
        self.assertTrue(validate_drawio._is_native_random_id(id1))
        with self.assertRaises(ValueError):
            drawio_kit.deterministic_id("short", length=2)

        def make_book() -> drawio_kit.DiagramBook:
            book = drawio_kit.DiagramBook()
            p = drawio_kit.DiagramPage("Main", width=600, height=300, id_seed="demo-seed", include_user_config=False)
            a = p.box(40, 40, 160, 60, "API", role="blue")
            b = p.box(320, 40, 160, 60, "DB", role="teal")
            p.edge(a, b, label="SQL", exit_port=(1, 0.5), entry_port=(0, 0.5))
            book.add_page(p)
            return book

        self.assertEqual(make_book().to_xml_bytes(), make_book().to_xml_bytes())

    def test_preserve_ids_from_and_cli_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "stable.drawio"

            def build_v1(_presets: Path | None) -> drawio_kit.DiagramBook:
                book = drawio_kit.DiagramBook()
                p1 = drawio_kit.DiagramPage("Overview", width=500, height=240, include_user_config=False)
                a = p1.box(40, 60, 140, 60, "Ingest v1", role="blue")
                b = p1.box(280, 60, 140, 60, "Store", role="teal")
                p1.edge(a, b, label="write", exit_port=(1, 0.5), entry_port=(0, 0.5))
                p2 = drawio_kit.DiagramPage("Details", width=500, height=240, include_user_config=False)
                p2.box(40, 60, 140, 60, "Worker", role="amber")
                book.add_page(p1)
                book.add_page(p2)
                return book

            def build_v2(_presets: Path | None) -> drawio_kit.DiagramBook:
                book = drawio_kit.DiagramBook()
                # Reversed order + updated label: unique name matching keeps each page's own IDs.
                p2 = drawio_kit.DiagramPage("Details", width=500, height=240, include_user_config=False)
                p2.box(40, 60, 140, 60, "Worker v2", role="amber")
                p1 = drawio_kit.DiagramPage("Overview", width=500, height=240, include_user_config=False)
                a = p1.box(40, 60, 140, 60, "Ingest v2", role="blue")
                b = p1.box(280, 60, 140, 60, "Store", role="teal")
                p1.edge(a, b, label="write", exit_port=(1, 0.5), entry_port=(0, 0.5))
                book.add_page(p2)
                book.add_page(p1)
                return book

            rc1 = drawio_kit.run_build_cli(target, build_v1, argv=["--build-only", "--preserve-ids"])
            self.assertEqual(rc1, 0)
            root1 = ET.fromstring(target.read_bytes())
            ids1 = {d.get("name"): d.get("id") for d in root1.findall("diagram")}
            pref1 = {
                d.get("name"): next(
                    c.get("id", "").rpartition("-")[0]
                    for c in d.iter("mxCell")
                    if c.get("id") not in {"0", "1"} and "-" in (c.get("id") or "")
                )
                for d in root1.findall("diagram")
            }

            rc2 = drawio_kit.run_build_cli(target, build_v2, argv=["--build-only", "--preserve-ids"])
            self.assertEqual(rc2, 0)
            root2 = ET.fromstring(target.read_bytes())
            ids2 = {d.get("name"): d.get("id") for d in root2.findall("diagram")}
            pref2 = {
                d.get("name"): next(
                    c.get("id", "").rpartition("-")[0]
                    for c in d.iter("mxCell")
                    if c.get("id") not in {"0", "1"} and "-" in (c.get("id") or "")
                )
                for d in root2.findall("diagram")
            }
            self.assertEqual(ids1, ids2)
            self.assertEqual(pref1, pref2)

    def test_auto_size_box_corridor_route_and_fan_out_zero_crossings(self) -> None:
        import validate_drawio

        w, h = drawio_kit.auto_size_box("Short label", grid=10)
        self.assertEqual(w % 10, 0)
        self.assertEqual(h % 10, 0)
        w_wrap, h_wrap = drawio_kit.auto_size_box(
            "A fairly long technical description that should wrap cleanly onto multiple lines",
            max_w=180,
            grid=10,
        )
        self.assertLessEqual(w_wrap, 180)
        self.assertGreater(h_wrap, h)

        for direction in ("right", "left", "down", "up"):
            book = drawio_kit.DiagramBook()
            p = drawio_kit.DiagramPage(
                f"Fan-{direction}", width=900, height=700, id_seed=f"fan-{direction}", include_user_config=False
            )
            if direction == "right":
                src = p.box(60, 260, 150, 120, "Router", role="purple")
                targets = [
                    p.box(460, 80, 160, 60, "Top", role="blue"),
                    p.box(460, 290, 160, 60, "Mid", role="teal"),
                    p.box(460, 500, 160, 60, "Bot", role="amber"),
                ]
            elif direction == "left":
                src = p.box(620, 260, 150, 120, "Router", role="purple")
                targets = [
                    p.box(120, 80, 160, 60, "Top", role="blue"),
                    p.box(120, 290, 160, 60, "Mid", role="teal"),
                    p.box(120, 500, 160, 60, "Bot", role="amber"),
                ]
            elif direction == "down":
                src = p.box(340, 60, 200, 80, "Router", role="purple")
                targets = [
                    p.box(80, 380, 160, 60, "Left", role="blue"),
                    p.box(360, 380, 160, 60, "Center", role="teal"),
                    p.box(640, 380, 160, 60, "Right", role="amber"),
                ]
            else:
                src = p.box(340, 520, 200, 80, "Router", role="purple")
                targets = [
                    p.box(80, 120, 160, 60, "Left", role="blue"),
                    p.box(360, 120, 160, 60, "Center", role="teal"),
                    p.box(640, 120, 160, 60, "Right", role="amber"),
                ]
            eids = p.fan_out(src, targets, direction=direction, labels=["first", "second", "third"])
            self.assertEqual(len(eids), 3)
            book.add_page(p)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / f"fan-{direction}.drawio"
                book.write(path)
                issues = validate_drawio.validate_file(path)
                self.assertEqual(issues, [], f"{direction}: {[i.format() for i in issues]}")

        p_cor = drawio_kit.DiagramPage("Corridor", width=600, height=400, include_user_config=False)
        n1 = p_cor.box(40, 60, 140, 60, "A", role="blue")
        n2 = p_cor.box(360, 220, 140, 60, "B", role="teal")
        p_cor.corridor_route(n1, n2, corridor_x=270, label="hop")
        with self.assertRaises(ValueError):
            p_cor.corridor_route(n1, n2)
        with self.assertRaises(ValueError):
            p_cor.corridor_route(n1, n2, corridor_x=200, corridor_y=150)

    def test_card_explicit_font_color_and_zone_aware_edge_label_bg(self) -> None:
        # Dark cards must emit explicit light fontColor in style (no #000000 fallback).
        dark = drawio_kit.DiagramPage(
            "DarkCards", preset="editorial-dark", width=700, height=300, include_user_config=False
        )
        cid = dark.card(40, 40, 300, 100, "Service", "Body text", role="blue")
        by_id = {c.get("id"): c for c in dark.to_element().findall("mxGraphModel/root/mxCell")}
        self.assertIn("fontColor=#F6F1E6;", by_id[cid].get("style", ""))

        # Edges and edge_labels inside a tinted zone inherit the zone's fillColor as backdrop.
        light = drawio_kit.DiagramPage(
            "ZoneBg", preset="editorial-light", width=700, height=340, include_user_config=False
        )
        light.zone(40, 40, 620, 260, "Boundary", role="zone")
        n1 = light.card(70, 100, 180, 90, "A", "Left", role="blue")
        n2 = light.card(430, 100, 180, 90, "B", "Right", role="teal")
        eid = light.edge(n1, n2, label="inside", exit_port=(1, 0.5), entry_port=(0, 0.5))
        lid = light.edge_label("note", 340, 220)
        by_id_l = {c.get("id"): c for c in light.to_element().findall("mxGraphModel/root/mxCell")}
        self.assertIn("labelBackgroundColor=#F2ECE0;", by_id_l[eid].get("style", ""))
        self.assertIn("fillColor=#F2ECE0;", by_id_l[lid].get("style", ""))

    def test_all_builtin_presets_meet_wcag_1411_non_text_contrast(self) -> None:
        presets = drawio_kit.load_presets(include_user_config=False)
        for name, cfg in presets.items():
            bg = cfg.get("background", "#FFFFFF")
            for role, spec in (cfg.get("roles") or {}).items():
                stroke = spec.get("stroke", "none")
                if stroke and stroke != "none":
                    self.assertGreaterEqual(
                        _contrast_ratio(stroke, bg),
                        3.0,
                        f"{name}.roles.{role}.stroke={stroke} vs bg={bg} < 3.0:1",
                    )
            for kind, spec in (cfg.get("edges") or {}).items():
                stroke = spec.get("stroke", "none")
                if stroke and stroke != "none":
                    self.assertGreaterEqual(
                        _contrast_ratio(stroke, bg),
                        3.0,
                        f"{name}.edges.{kind}.stroke={stroke} vs bg={bg} < 3.0:1",
                    )


if __name__ == "__main__":
    unittest.main()
