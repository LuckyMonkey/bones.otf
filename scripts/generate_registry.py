#!/usr/bin/env python3
"""Generate stable CSV and JavaScript views from ontology/anatomy.yaml."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

from regions import region_of


ROOT = Path(__file__).resolve().parents[1]


def load_source() -> dict:
    return yaml.safe_load((ROOT / "ontology/anatomy.yaml").read_text())


def project_version() -> str:
    return str(yaml.safe_load((ROOT / "project.yaml").read_text())["version"])


def record(item: dict) -> dict:
    codepoint = str(item["unicode_pua"]).upper()
    return {
        "id": item["id"],
        "label": item["label"],
        "category": item["category"],
        "system": item["system"],
        "parent": item.get("parent"),
        "paired": bool(item.get("paired", False)),
        "laterality_supported": bool(item.get("laterality_supported", False)),
        "review_required": bool(item["review_required"]),
        "laterality": item.get("laterality"),
        "aliases": item.get("aliases", []),
        "codepoint": f"U+{codepoint}",
        "char": chr(int(codepoint, 16)),
        "ligature": item["ligature"],
        "shortcode": item["shortcode"],
        "glyph_name": "anatomy_" + item["id"].split(":", 1)[1],
        "glyph_base": item["glyph"]["base"],
        "region": region_of(item),
        "svg": item["glyph"]["monochrome"],
        "color_svg": item["glyph"]["color"],
        "small_svg": "glyphs/small/" + item["id"].split(":", 1)[1] + ".svg",
        "external_ids": item.get("external_ids", {}),
        "sources": item.get("sources", []),
        "accessible_label": item["label"],
    }


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_catalog(rows: list[dict]) -> None:
    """docs/catalog.js: only what the catalog page shows, so that the page stays small."""
    data = json.dumps({"css": "bones", "objects": [catalog_entry(row) for row in rows]}, ensure_ascii=False, separators=(",", ":"))
    (ROOT / "docs/catalog.js").write_text(f"window.GLYPH_CATALOG = {data};\n", encoding="utf-8")


TO_HTML = r"""function escapeHTML(text) { return String(text).replace(/[&<>"]/g, (mark) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[mark])); }
function toHTML(text, className = 'bones') { return String(text).split(/(:[a-z0-9_]+:)/g).map((part) => { const item = resolveShortcode(part); return item ? `<span class="${escapeHTML(className)}" role="img" aria-label="${escapeHTML(item.accessible_label)}">${part}</span>` : escapeHTML(part); }).join(''); }
"""


def package_manifest(description: str) -> dict:
    return {
        "name": "bones-otf", "version": project_version(), "description": description,
        "keywords": ["anatomy", "bones", "font", "icons", "uberon"], "license": "MIT", "homepage": "https://luckymonkey.github.io/bones.otf/",
        "repository": {"type": "git", "url": "git+https://github.com/LuckyMonkey/bones.otf.git", "directory": "packages/js"},
        "main": "index.js", "module": "index.mjs", "types": "index.d.ts",
        "exports": {".": {"types": "./index.d.ts", "import": "./index.mjs", "require": "./index.js"}, "./package.json": "./package.json"},
        "files": ["index.js", "index.mjs", "index.d.ts", "README.md", "LICENSE"], "sideEffects": False,
    }


def catalog_entry(row: dict) -> dict:
    name = row["id"].split(":", 1)[1]
    region = row["region"].replace("-", " ")
    facts = [["Region", region.capitalize()], ["System", row["system"].capitalize()]]
    if row["laterality"]:
        facts.append(["Side", row["laterality"].capitalize()])
    if row["external_ids"].get("uberon"):
        facts.append(["UBERON", row["external_ids"]["uberon"]])
    if row["review_required"]:
        facts.append(["Status", "Waiting for review by an anatomist"])
    return {"name": name, "id": row["id"], "label": row["label"], "shortcode": row["shortcode"], "codepoint": row["codepoint"], "group": region,
            "aliases": row["aliases"], "facts": facts, "views": [["Color", row["color_svg"]], ["Ink", row["svg"]], ["Small", row["small_svg"]]]}


def main() -> int:
    source = load_source()
    rows = [record(item) for item in source["objects"]]
    groups = source["groups"]
    write_csv(ROOT / "registry/codepoints.csv", rows, ["id", "label", "category", "system", "codepoint", "char", "glyph_name", "svg", "color_svg"])
    write_csv(ROOT / "registry/ligatures.csv", rows, ["id", "label", "ligature", "glyph_name", "codepoint"])
    aliases = []
    for row in rows:
        aliases.append({"id": row["id"], "alias": row["label"], "kind": "label"})
        aliases.append({"id": row["id"], "alias": row["shortcode"], "kind": "shortcode"})
        aliases.extend({"id": row["id"], "alias": alias, "kind": "alias"} for alias in row["aliases"])
    write_csv(ROOT / "registry/aliases.csv", aliases, ["id", "alias", "kind"])
    write_csv(ROOT / "registry/groups.csv", groups, ["id", "label", "parent"])

    package_rows = [{key: value for key, value in row.items() if key != "char"} | {"char": row["char"]} for row in rows]
    package = """/** Generated by scripts/generate_registry.py. */\nconst registry = %s;\nconst groups = %s;\nconst byId = new Map(registry.map((item) => [item.id, item]));\nconst byShortcode = new Map(registry.map((item) => [item.shortcode, item]));\nfunction get(id) { return byId.get(id) || null; }\nfunction resolveShortcode(shortcode) { return byShortcode.get(shortcode) || null; }\nfunction unicodeFor(id) { const item = get(id); return item ? item.char : null; }\n%s\nfunction search(query) { const needle = String(query || '').toLowerCase(); return registry.filter((item) => [item.id, item.label, item.shortcode, ...item.aliases, ...Object.values(item.external_ids || {})].some((value) => String(value).toLowerCase().includes(needle))); }\nmodule.exports = { registry, groups, get, resolveShortcode, unicodeFor, search, toHTML };\n""" % (json.dumps(package_rows, ensure_ascii=False, indent=2), json.dumps(groups, ensure_ascii=False, indent=2), TO_HTML.strip())
    (ROOT / "packages/js/index.js").write_text(package, encoding="utf-8")
    (ROOT / "packages/js/index.d.ts").write_text("""export interface AnatomyGroup { id: string; label: string; parent: string | null; }\nexport interface AnatomyRecord {\n  id: string; label: string; category: 'bone' | 'organ' | 'tissue'; system: string;\n  parent: string | null; paired: boolean; laterality_supported: boolean; laterality: 'left' | 'right' | null;\n  review_required: boolean; aliases: string[]; codepoint: string; char: string; ligature: string; shortcode: string; glyph_name: string;\n  glyph_base: string; region: string; svg: string; color_svg: string; small_svg: string; external_ids: Record<string, string>; sources: string[]; accessible_label: string;\n}\nexport const registry: AnatomyRecord[];\nexport const groups: AnatomyGroup[];\nexport function get(id: string): AnatomyRecord | null;\nexport function resolveShortcode(shortcode: string): AnatomyRecord | null;\nexport function unicodeFor(id: string): string | null;\nexport function search(query: string): AnatomyRecord[];\n/** The text as HTML, with every known shortcode in a labelled span. Everything else is escaped. */\nexport function toHTML(text: string, className?: string): string;\n""", encoding="utf-8")
    write_json(ROOT / "packages/js/package.json", package_manifest("Names, characters and shortcodes of the BONES.OTF anatomy font"))
    # the stable registry: fields are added, never renamed or removed, while schema_version stays 1
    write_json(ROOT / "registry/bones.json", {"schema_version": 1, "project": "BONES.OTF", "version": project_version(), "objects": rows, "groups": groups})
    write_catalog(rows)
    categories = {}
    systems = {}
    for row in rows:
        categories[row["category"]] = categories.get(row["category"], 0) + 1
        systems[row["system"]] = systems.get(row["system"], 0) + 1
    codepoints = [int(row["codepoint"][2:], 16) for row in rows]
    stats = {
        "version": project_version(),
        "object_count": len(rows),
        "category_counts": categories,
        "system_counts": systems,
        "pua": {"first": f"U+{min(codepoints):04X}", "last": f"U+{max(codepoints):04X}", "assigned": len(codepoints)},
        "shortcodes": len({row["shortcode"] for row in rows}),
        "external_id_namespace_counts": {"uberon": sum("uberon" in row["external_ids"] for row in rows)},
    }
    (ROOT / "unicode-proposal/statistics.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(f"generated registries and JS metadata for {len(rows)} objects")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
