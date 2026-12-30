#!/usr/bin/env python3
"""Compile the BONES SVG masters into fonts.

dist/BONES.ttf, .otf              the engraving exactly as traced, one ink
dist/BONES-Color.ttf, .otf        the same ink over a paper silhouette (COLR version 0: flat layers, drawn by every
                                  engine that knows color fonts, Safari included)
dist/BONES-Small.ttf              a bold drawing for 14 to 40 px (glyphs/small/, scripts/derive_masters.py)
dist/*.woff2                      the web fonts: the same drawings with the outlines simplified (simplify_outlines.py)
dist/regions/*.woff2              the web fonts cut by body region (registry/regions.json)

A drawing is stored once. Objects that share a figure (C3 to C6), and the left and right of a pair, are components of
one outline; the color font's ink layer and its plain fallback glyph are the same outline too.
"""

from __future__ import annotations

import re
from io import BytesIO
from multiprocessing import Pool
from pathlib import Path

import yaml
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.psCharStrings import T2CharString
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.svgLib.path.parser import parse_path
from fontTools.ttLib import TTFont

from regions import region_table
from simplify_outlines import simplify

ROOT = Path(__file__).resolve().parents[1]
SVG_PATH = re.compile(r'<path\b([^>]*)\bd="([^"]+)"([^>]*)/?>')
FILL = re.compile(r'\bfill="([#A-Fa-f0-9]+)"')
UPM = 2048
DROP = 315             # how far the 1000-unit canvas sits below the baseline, so a glyph is centred on the line's text
INK, PAPER = "#17232b", "#efe3c8"
EPOCH = 2398377600     # a fixed timestamp keeps the binaries reproducible
URL = "https://github.com/LuckyMonkey/bones.otf"


# ---- the drawings ---------------------------------------------------------------------------------------------------

def ontology() -> dict:
    return yaml.safe_load((ROOT / "ontology/anatomy.yaml").read_text())


def project_version() -> str:
    return str(yaml.safe_load((ROOT / "project.yaml").read_text())["version"])


def glyph_name(item: dict) -> str:
    return "anatomy_" + item["id"].split(":", 1)[1]


def contours(data: str) -> list:
    """SVG path data as [(start, [("L", p) | ("C", c1, c2, p), ...]), ...]."""
    pen = RecordingPen()
    parse_path(data, pen)
    out = []
    for name, points in pen.value:
        if name == "moveTo":
            out.append((points[0], []))
        elif name == "lineTo":
            out[-1][1].append(("L", points[0]))
        elif name == "curveTo":
            out[-1][1].append(("C", *points))
        elif name == "qCurveTo":
            raise SystemExit("quadratic path data is not used by the masters")
    return [contour for contour in out if contour[1]]


def read_layers(path: Path) -> list:
    """[(color, contours), ...] from the back to the front; neighbouring paths of one color are one layer."""
    layers: list = []
    for match in SVG_PATH.finditer(path.read_text(encoding="utf-8")):
        fill = FILL.search(match.group(1) + match.group(3))
        color = fill.group(1) if fill else INK
        if layers and layers[-1][0] == color:
            layers[-1][1].extend(contours(match.group(2)))
        else:
            layers.append((color, contours(match.group(2))))
    if not layers:
        raise SystemExit(f"no path data in {path}")
    return layers


def shared_drawings(items: list[dict]) -> dict[str, tuple[str, bool]]:
    """object -> (the object that holds the outline, whether this one is its mirror image)."""
    figures = yaml.safe_load((ROOT / "sources/gray-plates/figures.yaml").read_text())["objects"]
    holders: dict[str, tuple[str, bool]] = {}
    out = {}
    for item in items:
        name = item["id"].split(":", 1)[1]
        spec = figures.get(name)
        if spec:
            key = yaml.safe_dump({k: v for k, v in spec.items() if k != "mirror"}, sort_keys=True)
        else:
            key = (ROOT / item["glyph"]["color"]).read_text(encoding="utf-8").split("</title>", 1)[1]
        mirrored = bool(spec and spec.get("mirror"))
        holder, holder_mirrored = holders.setdefault(key, (name, mirrored))
        out[name] = (holder, mirrored != holder_mirrored)
    return out


def check_shared(name: str, holder: str, flip: bool, layers: dict) -> None:
    """The two SVG masters must really be the same drawing, or the font would show the wrong one."""
    for (_c1, mine), (_c2, theirs) in zip(layers[name], layers[holder], strict=True):
        for (start, segments), (start2, segments2) in zip(mine, theirs, strict=True):
            for p, q in zip([start] + [x for s in segments for x in s[1:]], [start2] + [x for s in segments2 for x in s[1:]], strict=True):
                x = 1000 - q[0] if flip else q[0]
                if abs(p[0] - x) > 0.11 or abs(p[1] - q[1]) > 0.11:
                    raise SystemExit(f"{name} and {holder} share a figure but not a drawing: retrace both")


def _simplify(job):
    name, layers = job
    return name, [(color, simplify(outline)) for color, outline in layers]


# ---- glyph building -------------------------------------------------------------------------------------------------

def draw(outline: list, pen) -> None:
    for start, segments in outline:
        pen.moveTo(start)
        for segment in segments:
            if segment[0] == "L":
                pen.lineTo(segment[1])
            else:
                pen.curveTo(*segment[1:])
        pen.closePath()


def placed(pen, flip: bool = False):
    k = UPM / 1000
    return TransformPen(pen, (-k if flip else k, 0, 0, -k, UPM if flip else 0, UPM - DROP))


class Grid:
    """Rounds to a coarser grid: the web outlines need no more than a tenth of a pixel at 200 px."""

    def __init__(self, pen, step):
        self.pen, self.step = pen, step

    def _r(self, points):
        return [p if p is None else (round(p[0] / self.step) * self.step, round(p[1] / self.step) * self.step) for p in points]

    def moveTo(self, p):
        self.pen.moveTo(*self._r([p]))

    def lineTo(self, p):
        self.pen.lineTo(*self._r([p]))

    def qCurveTo(self, *points):
        self.pen.qCurveTo(*self._r(points))

    def closePath(self):
        self.pen.closePath()

    endPath = closePath


def tt_outline(outline: list, grid: int):
    for error in (1.0, 2.5, 6.0, 15.0):          # TrueType holds 65,535 points a glyph; a denser plate is fitted looser
        pen = TTGlyphPen(None)
        draw(outline, placed(Cu2QuPen(Grid(pen, grid) if grid > 1 else pen, max_err=error * UPM / 1000, reverse_direction=False)))
        glyph = pen.glyph()
        if glyph.numberOfContours <= 0 or len(glyph.coordinates) < 60000:
            return glyph
    raise SystemExit("an outline does not fit in a TrueType glyph")


class _AnyGlyph:
    """Components are named before the outline they point to is added."""

    def __contains__(self, _name) -> bool:
        return True


def tt_component(parts: list[tuple[str, bool]]):
    pen = TTGlyphPen(_AnyGlyph())
    for name, flip in parts:
        pen.addComponent(name, (-1, 0, 0, 1, UPM, 0) if flip else (1, 0, 0, 1, 0, 0))
    return pen.glyph()


class Builder:
    """Adds the object glyphs to a copy of the prose font, as TrueType or as CFF."""

    def __init__(self, items: list[dict], layers: dict, shared: dict, family: str, color: bool, cff: bool = False, grid: int = 1):
        self.items, self.layers, self.shared, self.family, self.color, self.cff, self.grid = items, layers, shared, family, color, cff, grid
        self.font = prose_font(family)
        self.order = self.font.getGlyphOrder()
        self.char_strings: dict = {}
        self.subrs: list = []

    def add(self, name: str, glyph) -> None:
        self.order.append(name)
        self.font["hmtx"].metrics[name] = (UPM, 0)      # the left side bearing is set from the outline in finish()
        self.font["glyf"].glyphs[name] = glyph

    def outline(self, name: str, outline: list, flip: bool = False) -> None:
        if not self.cff:
            self.add(name, tt_outline(outline, self.grid))
            return
        pen = T2CharStringPen(UPM, None)
        draw(outline, placed(pen, flip))
        self.subrs.append(pen.getCharString())
        self.reuse(name, len(self.subrs) - 1)

    def reuse(self, name: str, index: int) -> None:
        self.char_strings[name] = index
        self.add(name, TTGlyphPen(None).glyph())

    def build(self) -> TTFont:
        layer_table: dict[str, list] = {}
        palette: list[str] = []
        index_of: dict = {}
        # in glyph-id order: the objects first, then the outlines the color layers are made of
        parts: list = []
        for item in self.items:
            name = glyph_name(item)
            holder, flip = self.shared[item["id"].split(":", 1)[1]]
            held = "anatomy_" + holder
            mine = self.layers[holder]
            if not self.color:
                ink = [contour for color, outline in mine if color != PAPER for contour in outline]
                if self.cff:
                    key = (holder, flip)
                    if key in index_of:
                        self.reuse(name, index_of[key])
                    else:
                        self.outline(name, ink, flip)
                        index_of[key] = len(self.subrs) - 1
                elif held == name:
                    self.outline(name, ink)
                else:
                    self.add(name, tt_component([(held, flip)]))
                continue
            entries = []
            for index, (color, outline) in enumerate(mine):
                if color not in palette:
                    palette.append(color)
                entries.append((f"{held}.{index}", color, outline))
            inks = [entry for entry in entries if entry[1] != PAPER]
            table = []
            if self.cff:
                for index, (_n, color, outline) in enumerate(entries):
                    parts.append((f"{name}.{index}", outline, flip, (holder, index, flip)))
                    table.append((f"{name}.{index}", color))
                # the plain glyph: the ink alone (an organ's red accents are ink too)
                self.outline(name, [c for entry in inks for c in entry[2]], flip) if len(inks) > 1 else parts.append((name, inks[0][2], flip, (holder, entries.index(inks[0]), flip)))
            else:
                self.add(name, tt_component([(entry[0], flip) for entry in inks]))
                for index, (part, color, outline) in enumerate(entries):
                    if held == name:
                        parts.append((part, outline, False, None))
                        table.append((part, color))
                    elif flip:
                        parts.append((f"{name}.{index}", None, part, None))
                        table.append((f"{name}.{index}", color))
                    else:
                        table.append((part, color))
            layer_table[name] = table
        for part, outline, flip, key in parts:
            if outline is None:
                self.add(part, tt_component([(flip, True)]))
            elif key is not None and key in index_of:
                self.reuse(part, index_of[key])
            else:
                self.outline(part, outline, flip)
                if key is not None:
                    index_of[key] = len(self.subrs) - 1
        self.font.setGlyphOrder(self.order)
        update_cmap(self.font, self.items)
        add_ligatures(self.font, self.items)
        if self.color:
            table = {base: [(part, palette.index(color)) for part, color in entries] for base, entries in layer_table.items()}
            self.font["COLR"] = buildCOLR(table, version=0, glyphMap=self.font.getReverseGlyphMap())
            self.font["CPAL"] = buildCPAL([[rgba(color) for color in palette]])
        return self.to_cff() if self.cff else self.finish()

    def finish(self) -> TTFont:
        """Side bearings from the outlines. A bearing that disagrees with the outline moves the glyph sideways in every
        TrueType rasterizer - and moves each layer of a color glyph by a different amount."""
        glyf, metrics = self.font["glyf"], self.font["hmtx"].metrics
        for name in self.order:
            glyph = glyf.glyphs[name]
            if name.startswith("anatomy_"):
                glyph.recalcBounds(glyf)
                metrics[name] = (metrics[name][0], getattr(glyph, "xMin", 0) if glyph.numberOfContours else 0)
        return self.font

    def to_cff(self) -> TTFont:
        font = self.font
        glyph_set = font.getGlyphSet()
        bias = 107 if len(self.subrs) < 1240 else 1131
        char_strings = {}
        for name in self.order:
            if name in self.char_strings:
                char_strings[name] = T2CharString(program=[self.char_strings[name] - bias, "callsubr"])
            else:
                pen = T2CharStringPen(font["hmtx"].metrics[name][0], glyph_set)
                glyph_set[name].draw(pen)
                char_strings[name] = pen.getCharString()
        for tag in ("glyf", "loca", "fpgm", "prep", "cvt ", "gasp"):
            if tag in font:
                del font[tag]
        font["maxp"].tableVersion = 0x00005000
        builder = FontBuilder(UPM, isTTF=False)
        builder.font = font
        ps_name = postscript_name(self.family)
        builder.setupCFF(ps_name, {"FullName": self.family, "FamilyName": self.family, "Weight": "Regular"}, char_strings, {})
        private = font["CFF "].cff.topDictIndex[0].Private
        from fontTools.cffLib import SubrsIndex
        private.Subrs = SubrsIndex()
        for subr in self.subrs:
            subr.private = private
            private.Subrs.append(subr)
        for name in self.char_strings:
            char_strings[name].private = private
        font.sfntVersion = "OTTO"
        # bearings come from the outlines; the charstrings above are the only outlines left
        buffer = BytesIO()
        font.save(buffer)
        buffer.seek(0)
        out = TTFont(buffer, recalcTimestamp=False)
        strings = out["CFF "].cff.topDictIndex[0].CharStrings
        boxes: dict = {}
        for name, index in self.char_strings.items():
            if index not in boxes:
                boxes[index] = strings[name].calcBounds(None)
            box = boxes[index]
            out["hmtx"].metrics[name] = (UPM, int(box[0]) if box else 0)
        return out


# ---- the prose font and its tables ----------------------------------------------------------------------------------

def postscript_name(family: str) -> str:
    return family.replace(" ", "") + "-Regular"


_BASE: bytes | None = None


def prose_font(family: str) -> TTFont:
    global _BASE
    if _BASE is None:
        _BASE = (ROOT / "font/sources/DejaVuSans.ttf").read_bytes()
    font = TTFont(BytesIO(_BASE), recalcTimestamp=False)
    for tag in ("GSUB", "FFTM", "MATH"):
        if tag in font:
            del font[tag]
    font["head"].created = font["head"].modified = EPOCH
    font["head"].fontRevision = float(".".join(project_version().split(".")[:2]))
    upstream = {i: font["name"].getDebugName(i) for i in (0, 13)}
    name = font["name"]
    name.names = []
    version = project_version()
    for number, text in {
        0: "Anatomical glyphs: Copyright 2026 BONES.OTF contributors, traced from Gray's Anatomy (1918, public domain). "
           "Letters: DejaVu Sans. " + upstream[0],
        1: family, 2: "Regular", 3: f"{version};{postscript_name(family)}", 4: family, 5: f"Version {version}", 6: postscript_name(family),
        8: "BONES.OTF contributors", 10: "BONES anatomical symbol system", 11: URL,
        13: "Anatomical glyphs: SIL Open Font License, Version 1.1. Letters: the DejaVu license, which follows. " + upstream[13],
        14: "https://openfontlicense.org",
    }.items():
        name.setName(text, number, 3, 1, 0x409)
    return font


def ligature_features(font: TTFont, items: list[dict]) -> str:
    cmap = font.getBestCmap()
    lines = ["languagesystem DFLT dflt;", "languagesystem latn dflt;", "feature liga {"]
    for item in items:
        for character in item["ligature"]:
            if ord(character) not in cmap:
                raise SystemExit(f"base font has no component for {character!r}")
        lines.append(f"  sub {' '.join(cmap[ord(character)] for character in item['ligature'])} by {glyph_name(item)};")
    return "\n".join(lines + ["} liga;", ""])


def add_ligatures(font: TTFont, items: list[dict]) -> None:
    addOpenTypeFeaturesFromString(font, ligature_features(font, items), tables=["GSUB"])


def update_cmap(font: TTFont, items: list[dict]) -> None:
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap = {codepoint: name for codepoint, name in table.cmap.items() if not 0xE000 <= codepoint <= 0xF8FF}
            table.cmap.update({int(item["unicode_pua"], 16): glyph_name(item) for item in items})


def rgba(hex_color: str) -> tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    return tuple(int(value[index:index + 2], 16) / 255 for index in (0, 2, 4)) + (1.0,)


# ---- files ----------------------------------------------------------------------------------------------------------

def reload(font: TTFont) -> TTFont:
    buffer = BytesIO()
    font.flavor = None
    font.save(buffer)
    buffer.seek(0)
    return TTFont(buffer, recalcTimestamp=False)


def save_web(font: TTFont, items: list[dict], target: Path, features: str) -> None:
    """A WOFF2 with plain ASCII, these objects and their shortcodes. Shortcodes of other objects must go first: the
    subsetter keeps every glyph that a remaining ligature can reach."""
    del font["GSUB"]
    addOpenTypeFeaturesFromString(font, features, tables=["GSUB"])
    options = Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.glyph_names = True
    options.hinting = False
    options.drop_tables += ["kern"]          # GPOS has the same pairs
    subsetter = Subsetter(options=options)
    subsetter.populate(unicodes=list(range(0x20, 0x7F)) + [int(item["unicode_pua"], 16) for item in items])
    subsetter.subset(font)
    font["head"].created = font["head"].modified = EPOCH
    font.flavor = "woff2"
    target.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(target))


def web_svg(title: str, layers: list, flip: bool = False) -> str:
    def number(value: float) -> str:
        return f"{value:.1f}".removesuffix(".0")

    paths = "".join('<path fill="%s" d="%s"/>' % (color, "".join(
        "M" + " ".join(map(number, start)) + "".join(s[0] + " ".join(number(v) for p in s[1:] for v in p) for s in segments) + "Z"
        for start, segments in outline)) for color, outline in layers)
    mirror = ' transform="matrix(-1 0 0 1 1000 0)"' if flip else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" data-source="gray-anatomy"><title>{title}</title><g{mirror}>{paths}</g></svg>\n'


def write_web_svgs(items: list[dict], drawings: dict, shared: dict) -> None:
    """build/web/: the simplified drawings as SVG, for the site. A fraction of the size of the masters."""
    for kind in ("mono", "color", "assembly"):
        (ROOT / "build/web" / kind).mkdir(parents=True, exist_ok=True)
    for item in items:
        name = item["id"].split(":", 1)[1]
        holder, flip = shared[name]
        ink = [entry for entry in drawings[holder] if entry[0] != PAPER]
        (ROOT / f"build/web/mono/{name}.svg").write_text(web_svg(item["label"], ink, flip), encoding="utf-8")
        (ROOT / f"build/web/color/{name}.svg").write_text(web_svg(item["label"], drawings[holder], flip), encoding="utf-8")
    for plate in sorted((ROOT / "glyphs/assembly").glob("*.svg")):
        _name, layers = _simplify((plate.stem, read_layers(plate)))
        (ROOT / "build/web/assembly" / plate.name).write_text(web_svg(plate.stem.capitalize(), layers), encoding="utf-8")


def main() -> int:
    items = ontology()["objects"]
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    shared = shared_drawings(items)
    layers = {item["id"].split(":", 1)[1]: read_layers(ROOT / item["glyph"]["color"]) for item in items}
    for name, (holder, flip) in shared.items():
        if name != holder:
            check_shared(name, holder, flip, layers)
    held = {holder: layers[holder] for holder, _flip in shared.values()}

    Builder(items, held, shared, "BONES", color=False).build().save(str(dist / "BONES.ttf"))
    Builder(items, held, shared, "BONES", color=False, cff=True).build().save(str(dist / "BONES.otf"))
    Builder(items, held, shared, "BONES Color", color=True).build().save(str(dist / "BONES-Color.ttf"))
    Builder(items, held, shared, "BONES Color", color=True, cff=True).build().save(str(dist / "BONES-Color.otf"))

    with Pool() as pool:
        light = dict(pool.map(_simplify, sorted(held.items()), chunksize=1))
    write_web_svgs(items, light, shared)
    small = {holder: read_layers(ROOT / f"glyphs/small/{holder}.svg") for holder in held}
    regions = region_table(items)
    for family, stem, drawings, color, grid in (("BONES", "BONES", light, False, 2), ("BONES Color", "BONES-Color", light, True, 2), ("BONES Small", "BONES-Small", small, False, 1)):
        font = reload(Builder(items, drawings, shared, family, color=color, grid=grid).build())
        if stem == "BONES-Small":
            font.save(str(dist / "BONES-Small.ttf"))
        whole = dist / f"{stem}.woff2"
        save_web(font, items, whole, ligature_features(font, items))
        if stem != "BONES-Small":
            for region, ids in regions.items():
                part = TTFont(str(whole), recalcTimestamp=False)
                mine = [item for item in items if item["id"] in ids]
                save_web(part, mine, dist / f"regions/{stem}-{region}.woff2", ligature_features(part, mine))
    print(f"built {len(items)} objects from {len(held)} drawings: desktop, web, small and {len(regions)} region fonts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
