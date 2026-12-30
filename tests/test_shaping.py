import unittest
from pathlib import Path

import uharfbuzz as hb
import yaml


ROOT = Path(__file__).resolve().parents[1]
FILES = ("BONES.ttf", "BONES.otf", "BONES.woff2", "BONES-Color.ttf", "BONES-Color.otf", "BONES-Color.woff2", "BONES-Small.ttf", "BONES-Small.woff2")


class ShapingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = yaml.safe_load((ROOT / "ontology/anatomy.yaml").read_text())["objects"]
        cls.fonts = {}

    def names(self, text, file="BONES.ttf"):
        if file not in self.fonts:
            data = (ROOT / "dist" / file).read_bytes()
            if file.endswith(".woff2"):
                from io import BytesIO

                from fontTools.ttLib import TTFont
                font, out = TTFont(BytesIO(data)), BytesIO()
                font.flavor = None
                font.save(out)
                data = out.getvalue()
            self.fonts[file] = hb.Font(hb.Face(data))
        font = self.fonts[file]
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(font, buffer)
        return [font.glyph_to_string(info.codepoint) for info in buffer.glyph_infos]

    def test_every_shortcode_becomes_its_object_in_every_font(self):
        for file in FILES:
            for item in self.items:
                self.assertEqual(self.names(item["shortcode"], file), ["anatomy_" + item["id"].split(":", 1)[1]], file)

    def test_shortcodes_that_contain_each_other(self):
        self.assertEqual(self.names(":left_rib_1:"), ["anatomy_left_rib_1"])
        self.assertEqual(self.names(":left_rib_10:"), ["anatomy_left_rib_10"])
        self.assertEqual(self.names(":left_rib_1::left_rib_10:"), ["anatomy_left_rib_1", "anatomy_left_rib_10"])
        self.assertEqual(self.names(":femur::left_femur:"), ["anatomy_femur", "anatomy_left_femur"])

    def test_punctuation_around_a_shortcode(self):
        for before, after in (("(", ")"), ('"', '".'), ("a", "b"), (":", ":"), ("- ", ", "), ("::", "")):
            names = self.names(f"{before}:femur:{after}")
            self.assertEqual(names.count("anatomy_femur"), 1, (before, after))
            self.assertEqual(len(names), len(before) + 1 + len(after), (before, after))

    def test_what_is_not_a_shortcode_stays_text(self):
        for text in ("femur", ":femur", "femur:", ": femur:", ":FEMUR:", ":Femur:", ":not_a_thing:", "10:30:15"):
            names = self.names(text)
            self.assertFalse([name for name in names if name.startswith("anatomy_")], text)
            self.assertEqual(len(names), len(text), text)
            self.assertNotIn(".notdef", names, text)

    def test_region_fonts_shape_their_own_objects(self):
        from fontTools.ttLib import TTFont

        seen = []
        for path in sorted((ROOT / "dist/regions").glob("*.woff2")):
            points = [point for point in TTFont(str(path)).getBestCmap() if point >= 0xE000]
            seen += points
            for item in self.items:
                if int(str(item["unicode_pua"]), 16) in points:
                    self.assertEqual(self.names(item["shortcode"], "regions/" + path.name), ["anatomy_" + item["id"].split(":", 1)[1]])
        self.assertEqual(len(seen), 2 * len(self.items))          # each object once per style


if __name__ == "__main__":
    unittest.main()
