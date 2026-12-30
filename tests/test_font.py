import csv
import unittest
from pathlib import Path

import yaml
from fontTools.ttLib import TTFont


ROOT = Path(__file__).resolve().parents[1]
FILES = ("BONES.ttf", "BONES.otf", "BONES.woff2", "BONES-Color.ttf", "BONES-Color.otf", "BONES-Color.woff2", "BONES-Small.ttf", "BONES-Small.woff2")


class FontTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = yaml.safe_load((ROOT / "ontology/anatomy.yaml").read_text())["objects"]
        cls.expected = {int(str(item["unicode_pua"]), 16): "anatomy_" + item["id"].split(":", 1)[1] for item in cls.items}
        cls.fonts = {name: TTFont(str(ROOT / "dist" / name)) for name in FILES}

    def test_every_font_has_every_object_and_plain_letters(self):
        for name, font in self.fonts.items():
            cmap = font.getBestCmap()
            private = {point: glyph for point, glyph in cmap.items() if 0xE000 <= point <= 0xF8FF}
            self.assertEqual(private, self.expected, name)
            for point in range(0x20, 0x7F):
                self.assertIn(point, cmap, name)
                self.assertFalse(cmap[point].startswith("anatomy_"), name)

    def test_side_bearings_match_the_outlines(self):
        """A left bearing that is not xMin makes a renderer push each color layer to the left by its own amount."""
        for name, font in self.fonts.items():
            if "glyf" not in font:
                continue
            for glyph, (_advance, bearing) in font["hmtx"].metrics.items():
                outline = font["glyf"][glyph]
                if glyph.startswith("anatomy_") and outline.numberOfContours:
                    self.assertEqual(bearing, outline.xMin, (name, glyph))

    def test_symbols_are_one_em_wide(self):
        for name, font in self.fonts.items():
            for glyph in self.expected.values():
                self.assertEqual(font["hmtx"][glyph][0], font["head"].unitsPerEm, (name, glyph))
            self.assertLess(font["hmtx"]["i"][0], font["hmtx"]["m"][0], name)

    def test_symbols_stay_inside_the_line(self):
        font = self.fonts["BONES.ttf"]
        for glyph in self.expected.values():
            outline = font["glyf"][glyph]
            self.assertLessEqual(outline.yMax, font["OS/2"].usWinAscent, glyph)
            self.assertGreaterEqual(outline.yMin, -font["OS/2"].usWinDescent, glyph)

    def test_color_is_flat_layers(self):
        """COLR version 0 is enough for flat fills, and more engines draw it than version 1."""
        for name in ("BONES-Color.ttf", "BONES-Color.otf", "BONES-Color.woff2"):
            font = self.fonts[name]
            self.assertEqual(font["COLR"].version, 0, name)
            self.assertEqual(set(self.expected.values()), set(font["COLR"].ColorLayers), name)
            self.assertIn("CPAL", font, name)
        self.assertNotIn("COLR", self.fonts["BONES.ttf"])

    def test_outline_formats(self):
        for name, font in self.fonts.items():
            self.assertEqual("CFF " in font, name.endswith(".otf"), name)
            self.assertEqual("glyf" in font, not name.endswith(".otf"), name)
            self.assertEqual(font.flavor, "woff2" if name.endswith(".woff2") else None, name)

    def test_names(self):
        for name, font in self.fonts.items():
            table = font["name"]
            family = "BONES" + (" Color" if "Color" in name else " Small" if "Small" in name else "")
            self.assertEqual(table.getDebugName(1), family, name)
            self.assertRegex(table.getDebugName(6), r"^[!-~]+$", name)          # a PostScript name has no spaces
            for number in (0, 3, 5, 13, 14):
                self.assertTrue(table.getDebugName(number), (name, number))

    def test_published_ids_codepoints_and_shortcodes_are_unchanged(self):
        """tests/data/published-registry.csv is what the public site served at the end of 2026. Add rows to it, never edit."""
        now = {item["id"]: (item["shortcode"], "U+" + str(item["unicode_pua"]).upper()) for item in self.items}
        with (ROOT / "tests/data/published-registry.csv").open(newline="", encoding="utf-8") as handle:
            published = list(csv.DictReader(handle))
        self.assertGreaterEqual(len(published), 204)
        for row in published:
            self.assertEqual(now.get(row["id"]), (row["shortcode"], row["codepoint"]), row["id"])


if __name__ == "__main__":
    unittest.main()
