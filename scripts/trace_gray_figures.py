#!/usr/bin/env python3
"""Trace Gray's Anatomy (1918) figures into BONES glyph masters: one bone, one figure, one glyph.

Each object uses the figure Gray drew of that bone (sources/gray-plates/figures.yaml: file, crop, mirror). The
engraving is kept as engraving - every hatch line becomes vector outlines - and only what is not the drawing is
removed:

    figure scan -> crop -> remove Gray's red attachment lines -> 4x upscale -> ink (dark, unsaturated)
                -> bone mask (close + fill + open: drops text labels and the leader lines pointing at the bone)
                -> ink inside the mask -> potrace (Bezier outlines) -> fit to the 1000-unit em, mirrored if asked

Output: glyphs/gray-trace/<object>.svg (mono ink + a paper-tint silhouette for the color font).

This is a source-art step (OpenCV + potracer):  ~/.venvs/trace/bin/python scripts/trace_gray_figures.py [names…]
"""

from __future__ import annotations

import html
import math
import sys
import types
from pathlib import Path

import cv2
import numpy as np
import potrace
import yaml

# potracer takes the square root of numbers a rounding error below zero and stops; clamp them
potrace.potrace.math = types.SimpleNamespace(**{**vars(math), "sqrt": lambda x: math.sqrt(max(0.0, x))})

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "sources/gray-plates/raw/figures"
OUT = ROOT / "glyphs/gray-trace"
INK = "#17232b"
PAPER = "#efe3c8"
SCALE = 4                      # the working resolution; a big plate can ask for less (spec "scale")


def load(spec: dict) -> np.ndarray:
    img = cv2.imread(str(FIG / spec["file"]), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise SystemExit(f"cannot read {spec['file']}")
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:                                   # transparent PNG: composite on white
        a = img[:, :, 3:4] / 255.0
        img = (img[:, :, :3] * a + 255 * (1 - a)).astype(np.uint8)
    if "crop" in spec:
        x0, y0, x1, y1 = spec["crop"]
        img = img[y0:y1, x0:x1]
    if spec.get("prescale"):  # a big plate (the pelvis, 1000 px wide) needs no 4x: trace it at a lower working size
        img = cv2.resize(img, None, fx=spec["prescale"], fy=spec["prescale"], interpolation=cv2.INTER_AREA)
    return img


def text_boxes(gray: np.ndarray, spec: dict) -> list:
    """Gray's figures are labelled; the labels are not the bone. Tesseract finds the words (upright and sideways);
    only confident, word-like finds count. Returns boxes in source pixels."""
    import subprocess
    import tempfile
    boxes = []
    k = 2
    Ho, Wo = gray.shape
    for rot in (None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE):
        view = gray if rot is None else cv2.rotate(gray, rot)
        big = cv2.resize(view, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            cv2.imwrite(f.name, big)
            tsv = subprocess.run(["tesseract", f.name, "stdout", "--psm", "11", "tsv"], capture_output=True, text=True,
                                 env={**__import__("os").environ, "OMP_THREAD_LIMIT": "1"}).stdout   # the pool already uses every core
        H, W = view.shape
        for row in tsv.splitlines()[1:]:
            c = row.split("\t")
            if len(c) < 12 or not c[11].strip():
                continue
            word, conf = c[11].strip(), float(c[10])
            if conf < spec.get("ocr_conf", 25) or sum(ch.isalpha() for ch in word) < 2:
                continue
            x, y, w, h = (int(v) // k for v in c[6:10])
            if h > 40 or w > W * 0.5:
                continue
            pad = 2
            x0, y0, x1, y1 = x - pad, y - pad, x + w + pad, y + h + pad
            if rot is None:
                boxes.append((x0, y0, x1, y1))
            elif rot == cv2.ROTATE_90_CLOCKWISE:            # view(x, y) = src(y, Ho - 1 - x)
                boxes.append((y0, Ho - x1, y1, Ho - x0))
            else:                                            # view(x, y) = src(Wo - 1 - y, x)
                boxes.append((Wo - y1, x0, Wo - y0, x1))
    return boxes


def drop_letters(ink: np.ndarray, boxes: list) -> np.ndarray:
    """Inside a word's box, the pieces of ink that fit entirely in it are its letters: remove those, keep any line
    that runs through."""
    if not boxes:
        return ink
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink)
    out = ink.copy()
    for i in range(1, n):
        x, y, w, h = stats[i, :4]
        for (bx0, by0, bx1, by1) in boxes:
            if x >= bx0 * SCALE and y >= by0 * SCALE and x + w <= bx1 * SCALE and y + h <= by1 * SCALE:
                out[labels == i] = 0
                break
    return out


def ink_of(img: np.ndarray, spec: dict) -> np.ndarray:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    # darkness = the brightest channel (HSV value): a pastel tint on a coloured plate stays bright in some channel,
    # engraved ink is dark in all of them (for a black-and-white plate this is just the grey level)
    gray = hsv[:, :, 2].copy()
    b, g, r = [c.astype(int) for c in cv2.split(img)]
    red = (r - np.maximum(g, b) > 45)                        # Gray's red attachment outlines: not the bone
    gray = gray.copy()
    gray[red] = 255
    boxes = text_boxes(gray, spec) if spec.get("ocr", True) else []
    big = cv2.resize(gray, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    sat = cv2.resize(hsv[:, :, 1], None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_LINEAR)
    big = cv2.GaussianBlur(big, (3, 3), 0)
    t = spec.get("threshold") or min(170, cv2.threshold(big, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    ink = (big < t) & ((sat < spec.get("sat", 45)) | (big < t - 70))   # tinted fills (a coloured plate) are not ink
    ink = drop_letters(ink.astype(np.uint8) * 255, boxes)
    if spec.get("thin"):     # a small figure's lines are a pixel or two wide; at 4x they read as heavy outlines
        k = int(spec["thin"])
        ink = cv2.erode(ink, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    return ink


def bone_mask(ink: np.ndarray, spec: dict) -> np.ndarray:
    k = spec.get("close", 10) * SCALE
    closed = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    # fill enclosed holes: whatever the border cannot reach is inside the bone
    flood = cv2.copyMakeBorder(closed, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)     # a margin, so every side is outside
    cv2.floodFill(flood, None, (0, 0), 255)
    flood = flood[1:-1, 1:-1]
    filled = closed | cv2.bitwise_not(flood)
    o = spec.get("open", 5) * SCALE
    opened = cv2.morphologyEx(filled, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (o, o)))
    n, labels, stats, cent = cv2.connectedComponentsWithStats(opened)
    if n <= 1:
        return filled
    if "segment" in spec:    # a column of bones (a toe): the pieces split at the joints, counted from the top
        big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 0.12 * stats[1:, cv2.CC_STAT_AREA].max()]
        big.sort(key=lambda i: cent[i][1])
        pick = big[min(spec["segment"], len(big) - 1)]
        d = spec.get("grow", 3) * SCALE
        return cv2.dilate((labels == pick).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d)))
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = spec.get("keep", 0.2)
    mask = np.zeros_like(opened)
    for i, a in enumerate(areas, start=1):
        if a >= keep * areas.max():
            mask[labels == i] = 255
    if spec.get("hull"):     # an open plate (the frontal's broad surface): the bone is the hull of its outline
        pts = cv2.findNonZero(mask)
        hull = cv2.convexHull(pts)
        mask = np.zeros_like(mask)
        cv2.fillConvexPoly(mask, hull, 255)
    d = spec.get("grow", 3) * SCALE
    return cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d)))


POINT_BUDGET = 30000   # a TrueType glyph holds at most 65,535 points; stay well clear (the color font adds a layer)


def points(path) -> int:
    return sum(1 + sum(2 if seg.is_corner else 3 for seg in curve.segments) for curve in path)


def trace(bitmap: np.ndarray, turd: int, budget: int = POINT_BUDGET) -> list:
    """Bezier outlines of the ink. A dense plate (Gray stippled the cancellous bone dot by dot) over the point budget
    is traced again with a coarser speck filter and a looser curve fit: the finest stipple goes first, the line
    engraving stays."""
    bm = potrace.Bitmap(bitmap == 0)                 # potracer traces the zero pixels: hand it the ink as zeros
    tol = 0.25
    for _ in range(6):
        path = bm.trace(turdsize=turd, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY, alphamax=1.0, opticurve=True, opttolerance=tol)
        if points(path) <= budget:
            return path
        turd, tol = int(turd * 2.2), tol + 0.15
    return path


def to_d(path, fit) -> str:
    def P(pt):
        x, y = fit(pt.x, pt.y)
        return f"{x:.1f} {y:.1f}"
    parts = []
    for curve in path:
        parts.append("M" + P(curve.start_point))
        for seg in curve.segments:
            if seg.is_corner:
                parts.append("L" + P(seg.c) + " L" + P(seg.end_point))
            else:
                parts.append("C" + P(seg.c1) + " " + P(seg.c2) + " " + P(seg.end_point))
        parts.append("Z")
    return " ".join(parts)


def region_of(spec: dict, shape: tuple) -> np.ndarray:
    """The bone's own area on the plate, in source px: a hand-drawn outline, or the yellow island of a highlighted plate."""
    region = np.zeros(shape[:2], np.uint8)
    if "region" in spec:
        cv2.fillPoly(region, [np.array(spec["region"], np.int32)], 255)
        return region
    b, g, r = [c.astype(int) for c in cv2.split(cv2.imread(str(FIG / spec["highlight"])))]
    yellow = ((r > 150) & (g > 130) & (b < 110)).astype(np.uint8)
    red = ((r - np.maximum(g, b)) > 60).astype(np.uint8)                       # an attachment mark on the bone is bone too
    yellow |= red & cv2.dilate(yellow, np.ones((9, 9), np.uint8))
    yellow = cv2.morphologyEx(yellow, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    yellow = cv2.morphologyEx(yellow, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, labels, stats, cent = cv2.connectedComponentsWithStats(yellow)
    islands = sorted([i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 700], key=lambda i: cent[i][0])
    outlines, _ = cv2.findContours((labels == islands[spec["pick"]]).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(region, [max(outlines, key=cv2.contourArea)], -1, 255, -1)
    return cv2.dilate(region, np.ones((3, 3), np.uint8), iterations=2)       # the yellow stops at the ink outline


def trace_region(spec: dict) -> tuple[np.ndarray, np.ndarray, int]:
    """Ink and silhouette of one bone cut out of a crowded plate: nothing of its neighbours, labels or leader lines."""
    img = load({"file": spec["file"]})
    region = region_of(spec, img.shape)
    b, g, r = [c.astype(int) for c in cv2.split(img)]
    red = ((r - np.maximum(g, b)) > 40).astype(np.uint8)
    marks = 2 * int(spec.get("marks", 1)) + 1
    gray = img.max(axis=2)
    gray[cv2.dilate(red, np.ones((marks, marks), np.uint8)) > 0] = 255
    for x0, y0, x1, y1 in spec.get("erase", []):
        gray[y0:y1, x0:x1] = 255
    x, y, w, h = cv2.boundingRect(region)
    pad = 8
    x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(img.shape[1], x + w + pad), min(img.shape[0], y + h + pad)
    k = int(np.clip(round(1000 / max(w, h)), 2, 14))                          # work near the size of the glyph's canvas
    big = cv2.resize(gray[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    big = cv2.copyMakeBorder(cv2.GaussianBlur(big, (0, 0), k * 0.35), k, k, k, k, cv2.BORDER_CONSTANT, value=255)
    area = cv2.resize(region[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR)
    area = cv2.copyMakeBorder((cv2.GaussianBlur(area, (0, 0), k) > 127).astype(np.uint8) * 255, k, k, k, k, cv2.BORDER_CONSTANT)
    disk = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(r) + 1, 2 * int(r) + 1))
    near = cv2.dilate(area, disk(k * 0.8))
    ink = cv2.bitwise_and((big < spec.get("threshold", 140)).astype(np.uint8) * 255, near)
    # the silhouette: what the outside cannot reach past the ink; an outline with gaps falls back to the region itself
    body = cv2.erode(area, disk(k * (1.4 if "highlight" in spec else 0.4)))
    for gap in (1.5, 3, 5):
        closed = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, disk(k * gap))
        flood = closed.copy()
        cv2.floodFill(flood, None, (0, 0), 255)
        filled = cv2.morphologyEx(closed | cv2.bitwise_not(flood), cv2.MORPH_OPEN, disk(k * 1.5))
        if cv2.countNonZero(cv2.bitwise_and(filled, area)) > 0.96 * cv2.countNonZero(area):
            body = filled
            break
    outlines, _ = cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    body = np.zeros_like(body)
    cv2.drawContours(body, [max(outlines, key=cv2.contourArea)], -1, 255, -1)
    ink = cv2.bitwise_and(ink, cv2.dilate(body, disk(k * 0.5)))
    if spec.get("drop"):          # lettering and dotted attachment lines: loose ink no longer than this many source px
        n, labels, stats, _ = cv2.connectedComponentsWithStats(ink)
        small = np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]) < spec["drop"] * k
        small[0] = False
        ink[small[labels]] = 0
    if spec.get("outline"):
        edge = np.zeros_like(ink)
        cv2.drawContours(edge, [max(outlines, key=cv2.contourArea)], -1, 255, max(2, int(k * 1.3)))
        ink = cv2.bitwise_or(ink, edge)
    return ink, body, k


def trace_figure(spec: dict) -> dict:
    """Trace one figure once; return the path data both ways round (as drawn, and mirrored)."""
    spec = dict(spec)
    if "region" in spec or "highlight" in spec:
        art, mask, k = trace_region(spec)
        speck, shrink = max(6, int(k * k * 0.5)), max(1, k // 2)
    else:
        img = load(spec)
        ink = ink_of(img, spec)
        mask = bone_mask(ink, spec)
        art = cv2.bitwise_and(ink, mask)
        speck, shrink = 6 * SCALE, 2 * SCALE
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    s = 880 / max(x1 - x0, y1 - y0)
    ox = 500 - (x0 + x1) / 2 * s
    oy = 500 - (y0 + y1) / 2 * s
    ink_path = trace(art, spec.get("turd", speck))
    sil_path = trace(cv2.erode(mask, np.ones((shrink, shrink), np.uint8)), 400)
    out = {}
    for mirror in (False, True):
        def fit(x, y, mirror=mirror):
            X, Y = x * s + ox, y * s + oy
            return (1000 - X if mirror else X), Y
        out[mirror] = (to_d(ink_path, fit), to_d(sil_path, fit))
    return out


def svg_for(label: str, figure: str, ink_d: str, sil_d: str) -> str:
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" role="img" aria-labelledby="title" data-source="gray-anatomy" data-figure="{html.escape(figure)}">',
        f'  <title id="title">Gray\'s Anatomy plate derivative: {html.escape(label)}</title>',
        '  <g fill-rule="nonzero">',
        f'  <path d="{sil_d}" fill="{PAPER}" data-role="detail" data-layer="paper"/>',
        f'  <path d="{ink_d}" fill="{INK}" data-role="body" data-layer="ink"/>',
        "  </g>",
        "</svg>",
        "",
    ])


def _key(spec: dict) -> str:
    return yaml.safe_dump({k: v for k, v in spec.items() if k != "mirror"}, sort_keys=True)


def _job(args):
    key, spec = args
    return key, trace_figure(spec)


def main(argv) -> int:
    specs = yaml.safe_load((ROOT / "sources/gray-plates/figures.yaml").read_text())["objects"]
    labels = {o["id"].split(":", 1)[1]: o["label"] for o in yaml.safe_load((ROOT / "ontology/anatomy.yaml").read_text())["objects"]}
    names = argv or list(specs)
    OUT.mkdir(parents=True, exist_ok=True)
    unique = {}
    for n in names:
        unique.setdefault(_key(specs[n]), specs[n])
    from multiprocessing import Pool
    users = {}
    for n in names:
        users.setdefault(_key(specs[n]), []).append(n)
    with Pool() as pool:
        for key, result in pool.imap_unordered(_job, list(unique.items())):
            print(f"traced {yaml.safe_load(key)['file']}", flush=True)
            for n in users[key]:          # written as soon as their figure is done - a long run keeps what it finished
                write(n, specs[n], labels, result)
    return 0


def write(n: str, spec: dict, labels: dict, result: dict) -> None:
    ink_d, sil_d = result[bool(spec.get("mirror"))]
    svg = svg_for(labels.get(n, n), spec["file"].rsplit(".", 1)[0], ink_d, sil_d)
    if n.startswith("assembly_"):     # the demo's x-ray glows the ink; a paper layer would glow as a solid blob
        svg = "\n".join(line for line in svg.splitlines() if 'data-layer="paper"' not in line) + "\n"
    target = (ROOT / "glyphs/assembly" / f"{n[len('assembly_'):]}.svg") if n.startswith("assembly_") else (OUT / f"{n}.svg")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(svg, encoding="utf-8")
    print(f"{n:<34} {ink_d.count('M'):>5} contours  {len(svg) // 1024:>4} KB", flush=True)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
