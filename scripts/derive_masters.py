#!/usr/bin/env python3
"""Second source-art step, after trace_gray_figures.py: three drawings made from the traced ones.

  organs   the 0.1 organ traces: drop the plate's captions and leader dashes standing outside the organ
  paper    the paper silhouettes that had spilled into a corner of the frame: computed again from the ink
  small    glyphs/small/: a bold drawing of every object for 14 to 40 px - its outline, and its shadows as solid shapes

Nothing here adds anatomy: every edge comes from the traced figure. Needs OpenCV, potracer and rsvg-convert, like the
tracer:  python scripts/derive_masters.py organs paper small
"""

from __future__ import annotations

import re
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_font import SVG_PATH, contours, ontology, shared_drawings
from simplify_outlines import flatten
from trace_gray_figures import INK, OUT, ROOT, to_d, trace

SMALL = ROOT / "glyphs/small"
SIZE, PAD = 500, 30            # the working raster: half a pixel a unit
K = SIZE / 1000
SPILLED = ("skull", "l1", "l2", "l3", "l4", "l5", "vertebra", "sacrum", "left_metatarsal_5", "right_metatarsal_5")

# organs whose traced edge is too broken to follow: their outline on the plate, drawn by hand in canvas units
OUTLINES = {
    "brain": "500,90 560,60 620,55 665,80 672,200 670,400 672,600 668,780 660,880 625,935 570,942 500,910 440,830 390,740 350,650 325,520 328,440 350,340 385,250 430,160",
    "left_kidney": "400,190 430,110 520,75 640,55 700,90 705,200 690,250 640,260 640,420 600,480 640,540 700,610 735,700 738,930 700,930 690,760 660,720 650,800 600,870 500,925 420,910 340,830 290,720 255,560 265,430 310,330 360,260",
    "urinary_bladder": "490,110 560,190 650,270 700,390 750,480 745,640 690,770 610,860 500,940 380,860 270,780 190,690 170,590 110,640 100,610 180,540 175,430 210,320 290,230 400,170",
    "thyroid": "215,85 655,80 650,350 630,650 760,640 765,690 600,770 450,820 400,880 390,940 295,940 290,820 250,740 160,700 170,655 245,665 225,400",
    "trachea": "490,50 580,90 590,200 560,300 640,320 670,370 640,480 640,740 665,830 665,945 455,945 440,800 400,620 350,500 320,420 290,360 300,290 380,290 420,380 470,250",
    "skin": "110,385 290,385 310,365 800,350 830,380 800,640 560,625 430,580 330,480 180,430 120,415",
    "esophagus": "375,65 620,55 618,820 560,850 590,920 520,940 450,910 470,860 378,900",
}
OUTLINES["right_kidney"] = OUTLINES["left_kidney"]
LINE_ART = {"brain", "left_kidney", "right_kidney"}
SELF_CLEAN = ("heart", "liver", "gallbladder", "spleen", "stomach", "large_intestine")      # captions stand clear of a solid drawing


def outline_mask(name: str) -> np.ndarray:
    points = [[round(float(v) * K) + PAD for v in pair.split(",")] for pair in OUTLINES[name].split()]
    mask = np.zeros((SIZE + 2 * PAD, SIZE + 2 * PAD), np.uint8)
    cv2.fillPoly(mask, [np.array(points, np.int32)], 255)
    return mask


def disk(units: float) -> np.ndarray:
    r = max(1, round(units * K))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def raster(svg: str, drop: str) -> np.ndarray:
    """The SVG in black, without the layer named."""
    svg = "\n".join(line for line in svg.splitlines() if f'data-layer="{drop}"' not in line)
    svg = re.sub(r'fill="#[0-9a-f]+"', 'fill="#000000"', svg)
    png = subprocess.run(["rsvg-convert", "-w", str(SIZE), "-h", str(SIZE), "-b", "white"], input=svg.encode(), capture_output=True, check=True).stdout
    gray = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    return cv2.copyMakeBorder((gray < 150).astype(np.uint8) * 255, PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT)


def largest(mask: np.ndarray, share: float = 0.15) -> np.ndarray:
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n <= 2:
        return mask
    big = stats[:, cv2.CC_STAT_AREA] > share * stats[1:, cv2.CC_STAT_AREA].max()
    big[0] = False
    return big[labels].astype(np.uint8) * 255


def silhouette(ink: np.ndarray, opening: float = 6, full: float = 0.88) -> np.ndarray:
    """What the outside cannot reach past the ink, with the smallest gap closed that seals the outline."""
    fills = []
    for gap in (4, 8, 14, 22, 32, 45):
        closed = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, disk(gap))
        flood = closed.copy()
        cv2.floodFill(flood, None, (0, 0), 255)
        fills.append(largest(cv2.morphologyEx(closed | cv2.bitwise_not(flood), cv2.MORPH_OPEN, disk(opening))))
    return next(fill for fill in fills if cv2.countNonZero(fill) >= full * cv2.countNonZero(fills[-1]))


def path_of(mask: np.ndarray, speck: int, flip: bool = False) -> str:
    def fit(x, y):
        X, Y = (x - PAD) / K, (y - PAD) / K
        return (1000 - X if flip else X), Y
    return to_d(trace(mask, speck), fit)


def clean_organ(name: str) -> str:
    target = OUT / f"{name}.svg"
    svg = target.read_text(encoding="utf-8")
    ink = raster(svg, "none")
    if name in OUTLINES:
        body = cv2.dilate(outline_mask(name), disk(8))
    # captions are thin and loose; the organ is what survives closing small gaps and opening away anything thin
    else:
        body = largest(cv2.morphologyEx(cv2.morphologyEx(ink, cv2.MORPH_CLOSE, disk(9)), cv2.MORPH_OPEN, disk(12)), 0.08)
        body = cv2.dilate(silhouette(body | (ink & cv2.dilate(body, disk(14))), 12), disk(5))
    dropped = kept = 0

    def keep(match) -> str:
        nonlocal dropped, kept
        out = []
        for data in re.findall(r"M[^M]+", match.group(2)):
            start, segments = contours(data)[0]
            pts = flatten(start, segments)
            at = lambda value, limit: min(max(round(value * K) + PAD, 0), limit - 1)
            inside = sum(body[at(y, body.shape[0]), at(x, body.shape[1])] > 0 for x, y in pts)
            if inside * 2 >= len(pts):
                out.append(data.strip())
                kept += 1
            else:
                dropped += 1
        return match.group(0).replace(match.group(2), " ".join(out)) if out else ""

    target.write_text(SVG_PATH.sub(keep, svg), encoding="utf-8")
    return f"{name}: {dropped} caption and dash outlines dropped, {kept} kept"


def repair_paper(name: str) -> str:
    target = OUT / f"{name}.svg"
    svg = target.read_text(encoding="utf-8")
    source = OUT / f"{name.replace('right_', 'left_')}.svg"          # a pair keeps one silhouette, mirrored
    mask = silhouette(raster(source.read_text(encoding="utf-8"), "paper"), 12 if "metatarsal" in name else 6, 0.99 if name in ("skull", "sacrum") else 0.88)
    data = path_of(cv2.erode(mask, disk(2)), 60, flip=name.startswith("right_"))
    line = next(line for line in svg.splitlines() if 'data-layer="paper"' in line)
    target.write_text(svg.replace(line, re.sub(r'\bd="[^"]+"', f'd="{data}"', line)), encoding="utf-8")
    return f"{name}: paper silhouette computed again"


def small_drawing(job) -> str:
    name, users = job
    svg = (OUT / f"{name}.svg").read_text(encoding="utf-8")
    ink = raster(svg, "paper")
    if 'data-layer="paper"' in svg:
        body = raster(svg, "ink")
        body |= cv2.morphologyEx(ink, cv2.MORPH_CLOSE, disk(3)) & cv2.dilate(body, disk(5))
        body = largest(body, 0.03)
    else:
        body = outline_mask(name) if name in OUTLINES else silhouette(ink, 14)
    smooth = lambda mask, units: (cv2.GaussianBlur(mask, (0, 0), units * K) > 127).astype(np.uint8) * 255
    body = smooth(body, 7)
    tone = cv2.GaussianBlur(ink, (0, 0), 11 * K)
    shade = smooth(cv2.morphologyEx(((tone > 128) & (body > 0)).astype(np.uint8) * 255, cv2.MORPH_OPEN, disk(12)), 7)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(shade)       # a shadow smaller than a pixel at 24 px is only dirt
    shade[(stats[:, cv2.CC_STAT_AREA] < 1600 * K * K)[labels]] = 0
    if name in LINE_ART:
        shade |= cv2.dilate(cv2.morphologyEx(ink, cv2.MORPH_OPEN, disk(2)), disk(7)) & cv2.erode(body, disk(20))
    line = 32                                # half a pixel at 16 px
    art = cv2.dilate(shade, disk(5)) | (cv2.dilate(body, disk(line / 2)) & cv2.bitwise_not(cv2.erode(body, disk(line / 2))))
    # white slivers too narrow to stay open at 16 px
    holes = cv2.morphologyEx(cv2.bitwise_not(art), cv2.MORPH_OPEN, disk(9))
    art = cv2.bitwise_not(holes)
    for user, flip in users:
        path = path_of(art, 200, flip)
        (SMALL / f"{user}.svg").write_text("\n".join([
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" role="img" aria-labelledby="title" data-source="gray-anatomy" data-derived="small">',
            f'  <title id="title">{LABELS[user]}</title>', f'  <path d="{path}" fill="{INK}" data-role="body" data-layer="ink"/>', "</svg>", ""]), encoding="utf-8")
    return name


LABELS = {item["id"].split(":", 1)[1]: item["label"] for item in ontology()["objects"]}


def main(steps: list[str]) -> int:
    items = ontology()["objects"]
    with Pool() as pool:
        if "organs" in steps:
            for line in pool.imap(clean_organ, [*SELF_CLEAN, *OUTLINES]):
                print(line, flush=True)
        if "paper" in steps:
            for line in pool.imap(repair_paper, SPILLED):
                print(line, flush=True)
    if "small" in steps:
        SMALL.mkdir(exist_ok=True)
        users: dict = {}
        for name, (holder, flip) in shared_drawings(items).items():
            users.setdefault(holder, []).append((name, flip))
        with Pool() as pool:
            for count, _name in enumerate(pool.imap_unordered(small_drawing, users.items()), start=1):
                pass
        print(f"drew {count} small masters for {len(items)} objects")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or ["organs", "paper", "small"]))
