import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
PAGES = ("index.html", "demo.html", "docs/index.html")


class WebTest(unittest.TestCase):
    def test_every_local_reference_exists(self):
        for name in PAGES:
            page = SITE / name
            for value in re.findall(r'(?:href|src)="([^"]*)"', re.sub(r"(?s)<pre>.*?</pre>", "", page.read_text(encoding="utf-8"))):
                if not re.match(r"https?:|#|mailto:", value):
                    self.assertTrue((page.parent / value.split("#")[0]).exists(), (name, value))
        for sheet in (SITE / "dist").glob("*.css"):
            for value in re.findall(r'url\("([^"]+)"\)', sheet.read_text(encoding="utf-8")):
                self.assertTrue((sheet.parent / value).is_file(), (sheet.name, value))

    def test_nothing_is_loaded_from_another_site(self):
        for name in PAGES:
            text = (SITE / name).read_text(encoding="utf-8")
            self.assertFalse(re.findall(r'<(?:link|script|img|iframe)[^>]*(?:href|src)="(?:https?:)?//', text), name)
        for path in [*(SITE / "docs").glob("*.css"), *(SITE / "dist").glob("*.css")]:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"url\(.?https?:|@import", path.name)

    def test_the_catalog_page_is_small_on_first_load(self):
        first = ("docs/index.html", "docs/styles.css", "docs/catalog.css", "docs/catalog.js", "docs/app.js", "dist/bones.css", "dist/bones-regions.css", "dist/BONES-Small.woff2")
        self.assertLess(sum((SITE / name).stat().st_size for name in first), 250_000)

    def test_catalog_data(self):
        text = (SITE / "docs/catalog.js").read_text(encoding="utf-8")
        catalog = json.loads(text.removeprefix("window.GLYPH_CATALOG = ").rstrip().removesuffix(";"))
        registry = json.loads((SITE / "registry/bones.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["schema_version"], 1)
        self.assertEqual([item["id"] for item in catalog["objects"]], [item["id"] for item in registry["objects"]])
        for item in catalog["objects"]:
            for _label, path in item["views"]:
                self.assertTrue((SITE / path).is_file(), path)

    def test_demo_page(self):
        demo = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn("skeleton-stage", demo)
        self.assertIn('href="docs/index.html"', demo)


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class PackageTest(unittest.TestCase):
    def test_require_and_import_give_the_same_module(self):
        script = """
import { createRequire } from "node:module";
import * as module from "./packages/js/index.mjs";
const common = createRequire(import.meta.url)("./packages/js/index.js");
const out = { same: Object.keys(common).every((name) => module[name] === common[name]),
  html: module.toHTML("A <b> :femur: :nothing:"), found: module.resolveShortcode(":femur:").id };
console.log(JSON.stringify(out));
"""
        run = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, check=True, capture_output=True, text=True)
        out = json.loads(run.stdout)
        self.assertTrue(out["same"])
        self.assertEqual(out["found"], "anatomy:femur")
        self.assertEqual(out["html"], 'A &lt;b&gt; <span class="bones" role="img" aria-label="Femur">:femur:</span> :nothing:')

    def test_package_files_exist(self):
        manifest = json.loads((ROOT / "packages/js/package.json").read_text(encoding="utf-8"))
        for name in manifest["files"]:
            self.assertTrue((ROOT / "packages/js" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
