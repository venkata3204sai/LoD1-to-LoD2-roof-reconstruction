"""
Generate the per-building close-up figures (docs/figures/example-*-annotated).

Ground truth vs reconstruction, side by side, with the roof surfaces coloured
by roof type using the same palette as the pipeline animation
(docs/animation/index.html):

    flat  #3987e5      gabled  #d95926      hipped  #199e70

Ground truth that falls outside the three supported classes is drawn in a
neutral slate, so the figure never implies a class the pipeline does not model.

Every number is measured from the CityJSON geometry the pipeline actually
wrote, not typed in by hand:

  footprint area   shoelace over the GroundSurface ring
  volume           divergence theorem  (evaluation.compute_solid_volume)
  H                highest roof vertex above the ground plane

Both panels share one camera and one scale, so the two solids are directly
comparable on screen.

Run:  python scripts/make_example_closeups.py
"""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cityjson_parser import CityJSONParser          # noqa: E402
from evaluation import compute_solid_volume         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "docs", "figures")

# ---------------------------------------------------------------- the examples

# Camera, in degrees. az/el place the camera; az = 45 reproduces the viewer the
# original screenshots came from (world X to the lower left, Y to the lower
# right), so every figure keeps the same orientation and the same axis gizmo.
# Override "az" per case if a building ends up edge-on.
CAM_AZ, CAM_EL = 45.0, 30.0

# "align": "ridge" keeps the elevation at 30 degrees and only turns the camera
# in plan, so the ridge always runs diagonally across the screen instead of
# ending up edge-on. It is the building that rotates under an unchanged 3/4
# view — the azimuth stays inside one quadrant and the gizmo turns with it, so
# the reader can still see exactly where north is.
RIDGE_ON_SCREEN = -45.0        # where the ridge points, relative to the camera
AZ_BAND = (25.0, 65.0)         # keep the azimuth near the 45 deg of the others

CASES = [
    {
        "key": "example-flat-roof",
        "tile": "9-572-624",
        "part": "NL.IMBAG.Pand.0307100000314197-0",
    },
    {
        "key": "example-near-flat-gabled",
        "tile": "9-572-624",
        "part": "NL.IMBAG.Pand.0307100000587119-0",
    },
    {
        "key": "example-multipitch-hipped",
        "tile": "10-574-642",
        "part": "NL.IMBAG.Pand.0307100000356551-0",
    },

    # -- agreement cases: correct class *and* a matching solid ----------------
    # Picked by searching every evaluated tile for correctly classified
    # buildings whose reconstructed roof surface sits where the ground-truth
    # roof surface sits (RMS of the vertical gap over a raster of the
    # footprint), not merely by small volume / ridge-height error.
    {
        "key": "example-match-flat",
        "tile": "9-576-640",
        "part": "NL.IMBAG.Pand.0307100000332172-0",
        "align": "ridge",
    },
    {
        "key": "example-match-gabled",
        "tile": "9-576-640",
        "part": "NL.IMBAG.Pand.0307100000585490-0",
        "align": "ridge",
    },
    {
        "key": "example-match-gabled-row",
        "tile": "9-560-628",
        "part": "NL.IMBAG.Pand.0307100000322161-0",
        "align": "ridge",
    },
    {
        "key": "example-match-hipped",
        "tile": "9-580-644",
        "part": "NL.IMBAG.Pand.0267100000008231-0",
        "align": "ridge",
    },
    # There is no second hipped agreement case. Only 10 buildings in the whole
    # dataset are classified hipped while the ground truth really is a pitched
    # hip; of the nine not used above, every one has a dormer, a cross-gable, a
    # stepped volume, or walls carried up to the ridge, so the two solids never
    # read as the same shape however the camera is turned.
]

# ---------------------------------------------------------------- palette

ROOF_COLOR = {                 # identical to --flat / --gabled / --hipped
    "flat": "#3987e5",
    "gabled": "#d95926",
    "hipped": "#199e70",
}
ROOF_OTHER = "#8d9aa4"         # ground truth outside the three classes

WALL = "#d6dade"
INK = "#22282c"
MUTED = "#7b858c"
RULE = "#c9cfd4"
DIM = "#22282c"

AX_X, AX_Y, AX_Z = "#f0714a", "#25c07d", "#2b3fd0"

# Lambert shading runs from LIT_FLOOR (unlit) to exactly 1.0 (fully lit), so a
# fully lit face lands on the palette colour and never brightens past it —
# scaling above 1.0 desaturates towards white and the classes wash out.
LIT_FLOOR = 0.55

SANS = "Segoe UI, Helvetica Neue, Arial, sans-serif"
PNG_FONTS = [
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
PNG_FONTS_BOLD = [
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

# ---------------------------------------------------------------- canvas

W, H = 1920, 1080
PANEL_W = W // 2

TOP = 132              # below the title / badge row
BOTTOM = 892           # above the stats row
SIDE = 96
DIM_GAP = 34           # dimension line, right of the silhouette


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def shade(color, k):
    """Multiply a hex colour by k, clamped."""
    r, g, b = _hex(color)
    f = lambda v: max(0, min(255, int(round(v * k))))   # noqa: E731
    return "#%02x%02x%02x" % (f(r), f(g), f(b))


class Canvas:
    """Draw once, write both an SVG and a PNG."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.ops = []

    # -- primitives
    def rect(self, x, y, w, h, fill=None, stroke=None, width=1.0):
        self.ops.append(("rect", x, y, w, h, fill, stroke, width))

    def poly(self, pts, fill=None, stroke=None, width=1.0):
        self.ops.append(("poly", list(pts), fill, stroke, width))

    def line(self, p1, p2, stroke, width=1.0, dash=None):
        self.ops.append(("line", p1, p2, stroke, width, dash))

    def text(self, x, y, s, size=18, fill=INK, anchor="start", bold=False):
        self.ops.append(("text", x, y, s, size, fill, anchor, bold))

    # -- composites
    def arrowhead(self, tip, direction, color, size=13.0):
        dx, dy = direction
        n = math.hypot(dx, dy) or 1.0
        dx, dy = dx / n, dy / n
        px, py = -dy, dx
        b = (tip[0] - dx * size, tip[1] - dy * size)
        self.poly([tip,
                   (b[0] + px * size * 0.38, b[1] + py * size * 0.38),
                   (b[0] - px * size * 0.38, b[1] - py * size * 0.38)],
                  fill=color)

    def dim_line(self, a, b, color, width=2.2):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        self.line((a[0] + ux * 9, a[1] + uy * 9),
                  (b[0] - ux * 9, b[1] - uy * 9), color, width)
        self.arrowhead(a, (-ux, -uy), color)
        self.arrowhead(b, (ux, uy), color)

    # -- backends
    def to_svg(self, path):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
               f'height="{self.h}" viewBox="0 0 {self.w} {self.h}">']
        for op in self.ops:
            kind = op[0]
            if kind == "rect":
                _, x, y, w, h, fill, stroke, width = op
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" '
                           f'height="{h:.1f}" fill="{fill or "none"}" '
                           f'stroke="{stroke or "none"}" stroke-width="{width}"/>')
            elif kind == "poly":
                _, pts, fill, stroke, width = op
                d = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
                out.append(f'<polygon points="{d}" fill="{fill or "none"}" '
                           f'stroke="{stroke or "none"}" stroke-width="{width}" '
                           f'stroke-linejoin="round"/>')
            elif kind == "line":
                _, p1, p2, stroke, width, dash = op
                da = f' stroke-dasharray="{dash[0]} {dash[1]}"' if dash else ""
                out.append(f'<line x1="{p1[0]:.2f}" y1="{p1[1]:.2f}" '
                           f'x2="{p2[0]:.2f}" y2="{p2[1]:.2f}" stroke="{stroke}" '
                           f'stroke-width="{width}" stroke-linecap="round"{da}/>')
            elif kind == "text":
                _, x, y, s, size, fill, anchor, bold = op
                a = {"start": "start", "middle": "middle", "end": "end"}[anchor]
                out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{SANS}" '
                           f'font-size="{size}" font-weight="{"600" if bold else "400"}" '
                           f'fill="{fill}" text-anchor="{a}">{_esc(s)}</text>')
        out.append("</svg>")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(out))

    def to_png(self, path, ss=2):
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new("RGB", (self.w * ss, self.h * ss), "white")
        d = ImageDraw.Draw(img)
        cache = {}

        def font(size, bold):
            key = (size, bold)
            if key not in cache:
                for p in (PNG_FONTS_BOLD if bold else PNG_FONTS):
                    if os.path.exists(p):
                        cache[key] = ImageFont.truetype(p, int(size * ss))
                        break
                else:
                    cache[key] = ImageFont.load_default()
            return cache[key]

        def S(v):
            return v * ss

        for op in self.ops:
            kind = op[0]
            if kind == "rect":
                _, x, y, w, h, fill, stroke, width = op
                box = [S(x), S(y), S(x + w), S(y + h)]
                d.rectangle(box, fill=fill, outline=stroke,
                            width=max(1, int(width * ss)))
            elif kind == "poly":
                _, pts, fill, stroke, width = op
                p = [(S(x), S(y)) for x, y in pts]
                if fill:
                    d.polygon(p, fill=fill)
                if stroke:
                    d.line(p + [p[0]], fill=stroke,
                           width=max(1, int(round(width * ss))), joint="curve")
            elif kind == "line":
                _, p1, p2, stroke, width, dash = op
                a, b = (S(p1[0]), S(p1[1])), (S(p2[0]), S(p2[1]))
                w = max(1, int(round(width * ss)))
                if dash:
                    on, off = dash[0] * ss, dash[1] * ss
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    ln = math.hypot(dx, dy) or 1.0
                    ux, uy = dx / ln, dy / ln
                    t = 0.0
                    while t < ln:
                        t2 = min(t + on, ln)
                        d.line([(a[0] + ux * t, a[1] + uy * t),
                                (a[0] + ux * t2, a[1] + uy * t2)], fill=stroke, width=w)
                        t = t2 + off
                else:
                    d.line([a, b], fill=stroke, width=w)
            elif kind == "text":
                _, x, y, s, size, fill, anchor, bold = op
                anc = {"start": "ls", "middle": "ms", "end": "rs"}[anchor]
                d.text((S(x), S(y)), s, font=font(size, bold), fill=fill, anchor=anc)

        img.resize((self.w, self.h), Image.LANCZOS).save(path)


def _esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


# ---------------------------------------------------------------- geometry

def load_solid(path, part_id):
    """Vertices, faces and semantic labels of one BuildingPart's LOD2.2 solid."""
    parser = CityJSONParser(path)
    part = parser.city_objects.get(part_id)
    if part is None:
        raise KeyError(f"{part_id} not in {path}")
    geom = parser.get_geometry_by_lod(part, "2.2")
    faces = parser.get_shell_faces(geom)
    labels = parser.get_semantic_labels(geom) or [None] * len(faces)

    # local, de-duplicated vertex list (CityJSON shares one array per tile)
    index, verts, local = {}, [], []
    for f in faces:
        ring = []
        for i in f:
            v = tuple(parser.vertices[i])
            if v not in index:
                index[v] = len(verts)
                verts.append(v)
            ring.append(index[v])
        local.append(ring)

    # divergence theorem needs consistent outward winding; flip if inverted
    cz = sum(v[2] for v in verts) / len(verts)
    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    shifted = [(x - cx, y - cy, z - cz) for x, y, z in verts]
    if _signed_volume(shifted, local) < 0:
        local = [list(reversed(r)) for r in local]

    return {"verts": verts, "faces": local, "labels": labels,
            "volume": compute_solid_volume(shifted, local)}


def _signed_volume(verts, faces):
    total = 0.0
    for f in faces:
        v0 = verts[f[0]]
        for i in range(1, len(f) - 1):
            v1, v2 = verts[f[i]], verts[f[i + 1]]
            total += (v0[0] * (v1[1] * v2[2] - v1[2] * v2[1])
                      + v0[1] * (v1[2] * v2[0] - v1[0] * v2[2])
                      + v0[2] * (v1[0] * v2[1] - v1[1] * v2[0])) / 6.0
    return total


def footprint(solid):
    """Ground ring and its area (shoelace)."""
    for f, lab in zip(solid["faces"], solid["labels"]):
        if lab == "GroundSurface":
            ring = [solid["verts"][i] for i in f]
            a = 0.0
            for i in range(len(ring)):
                x1, y1, _ = ring[i]
                x2, y2, _ = ring[(i + 1) % len(ring)]
                a += x1 * y2 - x2 * y1
            return ring, abs(a) / 2.0
    return [], 0.0


def height(solid):
    zs = [v[2] for v in solid["verts"]]
    return max(zs) - min(zs)


def roof_faces(solid):
    return [f for f, lab in zip(solid["faces"], solid["labels"])
            if lab == "RoofSurface"]


def ridge_angle(solid, tol=0.20, min_len=0.4):
    """World XY direction of the ridge: the longest near-horizontal roof edge
    lying at the top of the roof. None for a flat roof (or a ridge too short to
    read), where the footprint's long axis is the sensible thing to align to."""
    zs = [p[2] for f, lab in zip(solid["faces"], solid["labels"])
          if lab == "RoofSurface" for p in (solid["verts"][i] for i in f)]
    if not zs:
        return None
    zmax = max(zs)
    best = None
    for f, lab in zip(solid["faces"], solid["labels"]):
        if lab != "RoofSurface":
            continue
        ring = [solid["verts"][i] for i in f]
        for i in range(len(ring)):
            p, q = ring[i], ring[(i + 1) % len(ring)]
            if abs(p[2] - zmax) > tol or abs(q[2] - zmax) > tol:
                continue
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d >= min_len and (best is None or d > best[0]):
                best = (d, math.atan2(q[1] - p[1], q[0] - p[0]))
    return best[1] if best else None


def camera_azimuth(case, gt):
    """Azimuth for this case, in degrees.

    Explicit "az" wins; "align": "ridge" turns the camera so the ground-truth
    ridge (or, for a flat roof, the long footprint axis) runs diagonally on
    screen. The result is folded into [0, 90) — the quadrant the original
    screenshots were taken in — and then held inside AZ_BAND, so the view stays
    the familiar 3/4 one and the gizmo never collapses onto the screen axes.
    """
    if "az" in case:
        return case["az"]
    if case.get("align") != "ridge":
        return CAM_AZ
    ang = ridge_angle(gt)
    if ang is None:
        ring, _ = footprint(gt)
        ang = long_axis_angle(ring)
    az = (math.degrees(ang) - case.get("offset", RIDGE_ON_SCREEN)) % 90.0
    return min(max(az, AZ_BAND[0]), AZ_BAND[1])


def long_axis_angle(ring):
    """Direction of the longest footprint edge, in world XY radians."""
    best, ang = -1.0, 0.0
    for i in range(len(ring)):
        x1, y1, _ = ring[i]
        x2, y2, _ = ring[(i + 1) % len(ring)]
        d = math.hypot(x2 - x1, y2 - y1)
        if d > best:
            best, ang = d, math.atan2(y2 - y1, x2 - x1)
    return ang


# ---------------------------------------------------------------- camera

class Camera:
    """Orthographic 3/4 view. az/el are where the camera sits, in radians."""

    def __init__(self, az, el):
        ca, sa, ce, se = math.cos(az), math.sin(az), math.cos(el), math.sin(el)
        self.v = (ce * ca, ce * sa, se)                 # object -> camera
        self.right = (-sa, ca, 0.0)
        self.up = (-se * ca, -se * sa, ce)
        # light: above and to the left of the camera
        la, le = az - 0.72, min(el + 0.62, 1.35)
        self.light = (math.cos(le) * math.cos(la), math.cos(le) * math.sin(la),
                      math.sin(le))

    def project(self, p):
        """World point -> (screen x right, screen y down, depth toward camera)."""
        return (p[0] * self.right[0] + p[1] * self.right[1] + p[2] * self.right[2],
                -(p[0] * self.up[0] + p[1] * self.up[1] + p[2] * self.up[2]),
                p[0] * self.v[0] + p[1] * self.v[1] + p[2] * self.v[2])


def normal_area(ring):
    """Newell's method — robust for the non-planar rings CityJSON sometimes has."""
    nx = ny = nz = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1, z1 = ring[i]
        x2, y2, z2 = ring[(i + 1) % n]
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / ln, ny / ln, nz / ln), ln / 2.0


def normal(ring):
    return normal_area(ring)[0]


FLAT_TOL_DEG = 5.0          # a roof plane this shallow reads as flat


def pitched_share(rings, labels):
    """Share of the roof, in plan, made of planes that actually slope.

    The ground-truth label only counts RoofSurfaces (feature_extraction.
    derive_roof_type), so a flat block with a rooftop box scores two roof
    surfaces and comes out 'gabled' without a single pitched plane. This
    measures whether the labelled form is present in the geometry at all.
    """
    total = pitched = 0.0
    for ring, lab in zip(rings, labels):
        if lab != "RoofSurface":
            continue
        nrm, a = normal_area(ring)
        plan = a * abs(nrm[2])                  # plan-projected area
        total += plan
        if math.degrees(math.acos(min(1.0, abs(nrm[2])))) >= FLAT_TOL_DEG:
            pitched += plan
    return pitched / total if total else 0.0


def classify(rings, labels, declared=None):
    """Roof type to *draw*: the declared class only when the geometry shows it.

    `declared` defaults to the pipeline's own rule (RoofSurface count).
    Returns None for anything the three classes do not describe.
    """
    if declared is None:
        n = sum(1 for lab in labels if lab == "RoofSurface")
        declared = {1: "flat", 2: "gabled", 4: "hipped"}.get(n)
    if declared not in ("flat", "gabled", "hipped"):
        return None
    if declared in ("gabled", "hipped") and pitched_share(rings, labels) < 0.5:
        return None
    # Deliberately one-directional. A 'flat' label over a single sloping plane
    # is a mono-pitch roof, which the pipeline models as flat on purpose; only
    # a ridged label with no ridge in the geometry is demoted here.
    return declared


def pitched_fraction(solid):
    return pitched_share([[solid["verts"][i] for i in f] for f in solid["faces"]],
                         solid["labels"])


# ---------------------------------------------------------------- panel

def draw_solid(cv, solid, cam, to_screen, roof_color):
    """Painter's algorithm over back-face-culled, Lambert-shaded faces.

    Faces are ordered by their *farthest* vertex, not their centroid. A roof
    dormer sits on top of a much larger roof plane; by centroid the plane wins
    and paints over the dormer, while its far edge is always behind anything
    standing on it, so the farthest-vertex key puts the plane down first.
    """
    drawn = []
    for f, lab in zip(solid["faces"], solid["labels"]):
        ring = [solid["verts"][i] for i in f]
        nrm = normal(ring)
        if sum(nrm[i] * cam.v[i] for i in range(3)) <= 1e-9:
            continue                                    # facing away
        base = roof_color if lab == "RoofSurface" else WALL
        lam = max(0.0, sum(nrm[i] * cam.light[i] for i in range(3)))
        fill = shade(base, LIT_FLOOR + (1.0 - LIT_FLOOR) * lam)
        pts = [to_screen(p) for p in ring]
        depth = min(cam.project(p)[2] for p in ring)
        drawn.append((depth, pts, fill, shade(base, 0.45 + 0.30 * lam)))

    for _, pts, fill, edge in sorted(drawn, key=lambda t: t[0]):
        cv.poly(pts, fill=fill, stroke=edge, width=1.1)


def badge(cv, x, y, label, color, caption):
    """Colour chip + roof-type name, right-aligned at x."""
    size = 27 if len(label) <= 14 else 22
    cv.text(x, y, label, size, INK, "end", True)
    w = 21
    cx = x - 0.60 * size * len(label) - w - 14
    cv.rect(cx, y - w + 1, w, w, fill=color, stroke=shade(color, 0.7), width=1.4)
    cv.text(x, y + 28, caption, 17, MUTED, "end")


def gt_presentation(gt_type, solid):
    """How to label and colour the ground-truth roof.

    A class colour is only used when the geometry really shows that form. A
    derived label that no pitched surface supports gets the neutral slate, so
    the figure never asserts a roof shape the building does not have.
    """
    pitched = pitched_fraction(solid)
    n_roof = len(roof_faces(solid))

    if gt_type is None or gt_type == "complex":
        return ("multi-pitch", ROOF_OTHER,
                f"{n_roof} roof surfaces — outside the 3 classes")

    if gt_type in ("gabled", "hipped") and pitched < 0.5:
        return ("flat + rooftop structure", ROOF_OTHER,
                f"labelled {gt_type}: {n_roof} roof surfaces, none pitched")

    return (gt_type, ROOF_COLOR[gt_type], "ground-truth roof type")


def stats_block(cv, x, y, rows):
    """Two-column label/value rows: labels flush left, values flush right."""
    for i, (label, value, color, bold) in enumerate(rows):
        yy = y + i * 34
        cv.text(x - 336, yy, label, 18, MUTED, "start")
        cv.text(x, yy, value, 22 if bold else 19, color, "end", bold)


def gizmo(cv, cam, ox, oy, L=52):
    axes = [((1, 0, 0), "X", AX_X), ((0, 1, 0), "Y", AX_Y), ((0, 0, 1), "Z", AX_Z)]
    for d, name, col in axes:
        sx, sy, _ = cam.project(d)
        tip = (ox + sx * L, oy + sy * L)
        cv.line((ox, oy), tip, col, 2.6)
        cv.arrowhead(tip, (sx, sy), col, 11)
        cv.text(ox + sx * (L + 22), oy + sy * (L + 22) + 6, name, 19, INK, "middle", True)


def render_case(case):
    tile, part = case["tile"], case["part"]
    gt = load_solid(os.path.join(ROOT, "data", f"{tile}.city.json"), part)
    rc = load_solid(os.path.join(ROOT, "output", f"{tile}_lod22.city.json"), part)

    gt_ring, gt_area = footprint(gt)
    rc_ring, rc_area = footprint(rc)

    # roof types: the evaluation record is authoritative. Without one — the
    # tiles reconstructed by run_full_pipeline.py have no _evaluation.json —
    # both sides fall back to the RoofSurface count, which is the rule
    # feature_extraction.derive_roof_type applies to the ground truth and the
    # rule the constructor's output satisfies by construction.
    count_rule = {1: "flat", 2: "gabled", 4: "hipped"}
    gt_type = count_rule.get(len(roof_faces(gt)))
    pred_type = count_rule.get(len(roof_faces(rc)))
    ev_path = os.path.join(ROOT, "output", f"{tile}_evaluation.json")
    if os.path.exists(ev_path):
        with open(ev_path, encoding="utf-8") as fh:
            for b in json.load(fh)["per_building"]:
                if b["part_id"] == part:
                    gt_type, pred_type = b["gt_type"], b["predicted_type"]

    az = camera_azimuth(case, gt)
    cam = Camera(math.radians(az), math.radians(case.get("el", CAM_EL)))

    # one camera, one scale, one screen origin for both panels; the right-hand
    # strip is left free for the height dimension and its label
    pts = [cam.project(v) for v in gt["verts"] + rc["verts"]]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    fit_l, fit_r = SIDE - 26, PANEL_W - DIM_GAP - 214
    scale = min((fit_r - fit_l) / (max(xs) - min(xs)),
                (BOTTOM - TOP) / (max(ys) - min(ys)))
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    cxs = (fit_l + fit_r) / 2

    cv = Canvas(W, H)
    cv.rect(0, 0, W, H, fill="#ffffff")
    cv.line((PANEL_W, 0), (PANEL_W, H), RULE, 2.0)
    cv.rect(0.5, 0.5, W - 1, H - 1, stroke=RULE, width=2.0)

    gt_label, gt_color, gt_caption = gt_presentation(gt_type, gt)
    panels = [
        ("Ground Truth", gt, gt_area, gt_label, gt_caption, gt_color, None),
        ("Reconstructed", rc, rc_area, pred_type, "predicted roof type",
         ROOF_COLOR.get(pred_type, ROOF_OTHER), gt),
    ]

    for k, (title, solid, area, rtype, caption, color, ref) in enumerate(panels):
        x0 = k * PANEL_W

        def to_screen(p, x0=x0):
            sx, sy, _ = cam.project(p)
            return (x0 + cxs + (sx - mx) * scale,
                    (TOP + BOTTOM) / 2 + (sy - my) * scale)

        cv.text(x0 + 34, 60, title, 38, INK, "start", True)
        badge(cv, x0 + PANEL_W - 34, 54, rtype, color, caption)

        draw_solid(cv, solid, cam, to_screen, color)

        # -- height dimension, just outside the right-hand silhouette
        zmin = min(v[2] for v in solid["verts"])
        zmax = max(v[2] for v in solid["verts"])
        ring, _ = footprint(solid)
        corner = max(ring, key=lambda p: to_screen(p)[0])
        foot = to_screen((corner[0], corner[1], zmin))
        top = to_screen((corner[0], corner[1], zmax))
        dx = DIM_GAP
        a, b = (foot[0] + dx, foot[1]), (top[0] + dx, top[1])
        cv.line((foot[0] + 6, foot[1]), (a[0] + 10, a[1]), RULE, 1.4, dash=(6, 5))
        cv.line((top[0] + 6, top[1]), (b[0] + 10, b[1]), RULE, 1.4, dash=(6, 5))
        cv.dim_line(a, b, DIM)
        cv.text(b[0] + 16, (a[1] + b[1]) / 2 + 7,
                f"H = {zmax - zmin:.3f} m", 22, DIM, "start", True)

        # -- measured quantities
        rows = [("footprint", f"{area:,.2f} m\u00b2", INK, False),
                ("volume", f"{solid['volume']:,.3f} m\u00b3", INK, True)]
        if ref is not None:
            dv = solid["volume"] - ref["volume"]
            dh = height(solid) - height(ref)
            rows += [("\u0394 volume",
                      f"{dv:+,.3f} m\u00b3  ({dv / ref['volume'] * 100:+.1f} %)",
                      MUTED, False),
                     ("\u0394 H", f"{dh:+.3f} m", MUTED, False)]
        stats_block(cv, x0 + PANEL_W - 34, 962, rows)

        gizmo(cv, cam, x0 + 96, 1000)

    svg = os.path.join(FIGS, case["key"] + "-annotated.svg")
    png = os.path.join(FIGS, case["key"] + "-annotated.png")
    cv.to_svg(svg)
    cv.to_png(png)
    print(f"wrote {os.path.relpath(svg, ROOT)}  and  {os.path.relpath(png, ROOT)}"
          f"   [{gt_type or 'other'} -> {pred_type}, az = {az:.0f} deg]")


if __name__ == "__main__":
    for c in CASES:
        render_case(c)
