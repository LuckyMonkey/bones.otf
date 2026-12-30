#!/usr/bin/env python3
"""Assemble the small, deployable GitHub Pages artifact."""

from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"


def copy_tree(source: Path, target: Path) -> None:
    shutil.copytree(source, target, dirs_exist_ok=True)


def main() -> int:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()

    # The root of Pages is the visual demo; the searchable specimen remains at /docs/.
    shutil.copy2(ROOT / "demo.html", SITE / "index.html")
    shutil.copy2(ROOT / "demo.html", SITE / "demo.html")      # its name in a checkout; the catalog used to link here and found nothing
    for filename in ("README.md", "CHANGELOG.md", "LICENSE"):
        shutil.copy2(ROOT / filename, SITE / filename)

    copy_tree(ROOT / "docs", SITE / "docs")
    # The same paths as in the repository, but the simplified drawings the web fonts are made from.
    for kind in ("color", "mono", "assembly"):
        copy_tree(ROOT / "build/web" / kind, SITE / "glyphs" / kind)
    copy_tree(ROOT / "glyphs/small", SITE / "glyphs/small")
    copy_tree(ROOT / "registry", SITE / "registry")

    dist = SITE / "dist"
    dist.mkdir()
    for path in [*(ROOT / "dist").glob("*.woff2"), *(ROOT / "dist").glob("*.css")]:
        shutil.copy2(path, dist / path.name)
    copy_tree(ROOT / "dist/regions", dist / "regions")

    print(f"wrote {SITE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
