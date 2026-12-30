"""Simplify traced outlines for the web fonts, in plain Python so every machine gets the same numbers.

The desktop fonts keep Gray's engraving exactly as traced. A web font is read at a few hundred pixels at most, where
most of those points land on the same pixel. Each contour is flattened, specks too small to see are dropped, corners
are kept, and each run between corners is fitted again with as few cubic Beziers as the tolerance allows
(Schneider's method, Graphics Gems, 1990).

Units are SVG master units (a 1000-unit canvas): one unit is a fifth of a pixel at 200 px.
"""

from __future__ import annotations

import math

TOLERANCE = 1.1      # the furthest a fitted curve may lie from the traced one
MIN_AREA = 5.0       # a speck under this many square units covers a fifth of one pixel at 200 px
CORNER = math.cos(math.radians(38))
REACH = 3.0          # how far along the outline to look when deciding whether a point is a corner

Point = tuple[float, float]


def area(points: list[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def flatten(start: Point, segments: list[tuple], step: float = 2.0) -> list[Point]:
    """Points along a contour made of ("L", p) and ("C", c1, c2, p) segments; the closing point is not repeated."""
    out = [start]
    for segment in segments:
        a, b = out[-1], segment[-1]
        if segment[0] == "L":
            count = max(1, math.ceil(math.dist(a, b) / step))
            out.extend((a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count) for i in range(1, count + 1))
        else:
            c1, c2 = segment[1], segment[2]
            count = max(1, math.ceil((math.dist(a, c1) + math.dist(c1, c2) + math.dist(c2, b)) / step))
            for i in range(1, count + 1):
                t = i / count
                s = 1 - t
                w0, w1, w2, w3 = s * s * s, 3 * s * s * t, 3 * s * t * t, t * t * t
                out.append((w0 * a[0] + w1 * c1[0] + w2 * c2[0] + w3 * b[0], w0 * a[1] + w1 * c1[1] + w2 * c2[1] + w3 * b[1]))
    clean = [out[0]]
    for point in out[1:]:
        if math.dist(point, clean[-1]) > 0.05:
            clean.append(point)
    while len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 0.05:
        clean.pop()
    return clean


def unit(dx: float, dy: float) -> Point:
    length = math.hypot(dx, dy) or 1.0
    return dx / length, dy / length


def corners(points: list[Point]) -> list[int]:
    n = len(points)
    found = []
    for i, p in enumerate(points):
        ahead = behind = 1
        while ahead < n // 3 and math.dist(p, points[(i + ahead) % n]) < REACH:
            ahead += 1
        while behind < n // 3 and math.dist(p, points[i - behind]) < REACH:
            behind += 1
        q, r = points[i - behind], points[(i + ahead) % n]
        u, v = unit(p[0] - q[0], p[1] - q[1]), unit(r[0] - p[0], r[1] - p[1])
        turn = u[0] * v[0] + u[1] * v[1]
        if turn < CORNER:
            found.append((turn, i))
    # of neighbouring candidates keep the sharpest
    kept: list[int] = []
    for _turn, i in sorted(found):
        if all(min((i - j) % n, (j - i) % n) > 1 and math.dist(points[i], points[j]) > REACH for j in kept):
            kept.append(i)
    return sorted(kept)


def _bezier(points: list[Point], u: list[float], t1: Point, t2: Point) -> tuple[Point, Point, Point, Point]:
    p0, p3 = points[0], points[-1]
    c00 = c01 = c11 = x0 = x1 = 0.0
    dot = t1[0] * t2[0] + t1[1] * t2[1]
    for (px, py), t in zip(points, u):
        s = 1 - t
        b0, b1, b2, b3 = s * s * s, 3 * s * s * t, 3 * s * t * t, t * t * t
        c00 += b1 * b1
        c01 += b1 * b2 * dot
        c11 += b2 * b2
        rx = px - (p0[0] * (b0 + b1) + p3[0] * (b2 + b3))
        ry = py - (p0[1] * (b0 + b1) + p3[1] * (b2 + b3))
        x0 += b1 * (t1[0] * rx + t1[1] * ry)
        x1 += b2 * (t2[0] * rx + t2[1] * ry)
    chord = math.dist(p0, p3)
    det = c00 * c11 - c01 * c01
    if abs(det) > 1e-9:
        a1, a2 = (x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det
    else:
        a1 = a2 = 0.0
    if not (1e-3 * chord < a1 < 3 * chord and 1e-3 * chord < a2 < 3 * chord):
        a1 = a2 = chord / 3
    return p0, (p0[0] + t1[0] * a1, p0[1] + t1[1] * a1), (p3[0] + t2[0] * a2, p3[1] + t2[1] * a2), p3


def _at(c, t: float) -> Point:
    s = 1 - t
    w0, w1, w2, w3 = s * s * s, 3 * s * s * t, 3 * s * t * t, t * t * t
    return (w0 * c[0][0] + w1 * c[1][0] + w2 * c[2][0] + w3 * c[3][0], w0 * c[0][1] + w1 * c[1][1] + w2 * c[2][1] + w3 * c[3][1])


def _improve(c, points: list[Point], u: list[float]) -> list[float]:
    d1 = [(3 * (c[i + 1][0] - c[i][0]), 3 * (c[i + 1][1] - c[i][1])) for i in range(3)]
    d2 = [(2 * (d1[i + 1][0] - d1[i][0]), 2 * (d1[i + 1][1] - d1[i][1])) for i in range(2)]
    out = []
    for p, t in zip(points, u):
        s = 1 - t
        q = _at(c, t)
        q1 = (s * s * d1[0][0] + 2 * s * t * d1[1][0] + t * t * d1[2][0], s * s * d1[0][1] + 2 * s * t * d1[1][1] + t * t * d1[2][1])
        q2 = (s * d2[0][0] + t * d2[1][0], s * d2[0][1] + t * d2[1][1])
        ex, ey = q[0] - p[0], q[1] - p[1]
        den = q1[0] ** 2 + q1[1] ** 2 + ex * q2[0] + ey * q2[1]
        out.append(min(1.0, max(0.0, t - (ex * q1[0] + ey * q1[1]) / den)) if abs(den) > 1e-9 else t)
    return out


def fit(points: list[Point], t1: Point, t2: Point, tolerance: float) -> list[tuple]:
    if len(points) == 2:
        return [("L", points[1])]
    # a straight run stays a line
    (ax, ay), (bx, by) = points[0], points[-1]
    chord = math.dist(points[0], points[-1])
    if chord > 1e-6 and all(abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / chord < tolerance * 0.6 for x, y in points[1:-1]):
        return [("L", points[-1])]
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    u = [value / lengths[-1] for value in lengths]
    worst, split = 0.0, len(points) // 2
    for _ in range(4):
        curve = _bezier(points, u, t1, t2)
        worst, split = 0.0, len(points) // 2
        for i in range(1, len(points) - 1):
            q = _at(curve, u[i])
            d = math.dist(q, points[i])
            if d > worst:
                worst, split = d, i
        if worst <= tolerance:
            return [("C", curve[1], curve[2], curve[3])]
        if worst > tolerance * 4:
            break
        u = _improve(curve, points, u)
    before, after = points[max(0, split - 1)], points[min(len(points) - 1, split + 1)]
    middle = unit(before[0] - after[0], before[1] - after[1])
    return fit(points[: split + 1], t1, middle, tolerance) + fit(points[split:], (-middle[0], -middle[1]), t2, tolerance)


def _tangent(run: list[Point]) -> Point:
    """The direction leaving the start of a run, taken over a short stretch so tracing noise does not steer it."""
    i = 1
    while i < len(run) - 1 and math.dist(run[0], run[i]) < REACH:
        i += 1
    return unit(run[i][0] - run[0][0], run[i][1] - run[0][1])


def simplify(contours: list[tuple[Point, list[tuple]]], tolerance: float = TOLERANCE, min_area: float = MIN_AREA) -> list[tuple[Point, list[tuple]]]:
    out = []
    for start, segments in contours:
        points = flatten(start, segments)
        if len(points) < 3 or abs(area(points)) < min_area:
            continue
        cuts = corners(points)
        smooth_start = not cuts
        if smooth_start:       # a round contour: cut it anywhere, and leave the cut smooth
            cuts = [0, len(points) // 2]
        elif len(cuts) == 1:
            cuts = sorted({cuts[0], (cuts[0] + len(points) // 2) % len(points)})
        fitted: list[tuple] = []
        n = len(points)
        for a, b in zip(cuts, cuts[1:] + [cuts[0] + n]):
            run = [points[i % n] for i in range(a, b + 1)]
            if smooth_start:
                p, q = points[(a - 1) % n], points[(a + 1) % n]
                t1 = unit(q[0] - p[0], q[1] - p[1])
                p, q = points[(b - 1) % n], points[(b + 1) % n]
                t2 = unit(p[0] - q[0], p[1] - q[1])
            else:
                t1, t2 = _tangent(run), _tangent(run[::-1])
            fitted += fit(run, t1, t2, tolerance)
        out.append((points[cuts[0]], fitted))
    return out
