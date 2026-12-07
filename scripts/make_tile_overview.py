"""
Generate the tile overview figures (docs/figures/*-9-564-628-annotated.png).

The whole tile from above, ground truth and reconstruction, with every roof
coloured by roof type using the same palette as the animation and the
per-building close-ups:

    flat  #3987e5      gabled  #d95926      hipped  #199e70

A roof only gets a class colour when the geometry shows that form; anything
else — multi-pitched roofs, and labels the RoofSurface count produced without
a single pitched plane — is drawn in neutral slate. The rule is shared with
make_example_closeups.classify, so a colour means the same thing in every
figure of the thesis.

Both images use one camera, one scale and one extent, so they overlay
building for building: whatever is missing from the reconstruction is missing
in place, and the gaps are the scope filters at work.

Run:  python scripts/make_tile_overview.py [tile] [--svg]
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cityjson_parser import CityJSONParser                        # noqa: E402
from scripts.make_example_closeups import (                       # noqa: E402
    Canvas, Camera, ROOF_COLOR, ROOF_OTHER, INK, MUTED, LIT_FLOOR,
    classify, normal, shade,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "docs", "figures")

TILE = "9-564-628"

# Near-plan oblique: enough elevation to read the roof shapes, enough
# obliquity to keep the walls (and so the heights) visible. az = -90 puts
# world x to the right and y up, i.e. north up, which is how the tile was
# framed before and what makes the street grid legible.
CAM_AZ, CAM_EL = -90.0, 68.0

# The canvas width is fixed and the height follows the tile's own aspect, so
# the map fills the frame instead of floating in it. Title and legend live in
# a strip above the map, never on top of it.
W = 1760
MARGIN = 32
TOP = 116                      # title / legend strip
# Neutral ground, not the original pale blue: flat roofs are blue now, and a
# blue field competes with them. This stays light but carries no hue of its own.
BG = "#eef1f4"
WALL = "#a9b2ba"

ORDER = ["flat", "gabled", "hipped", None]
NAME = {"flat": "flat", "gabled": "gabled", "hipped": "hipped",
        None: "outside the 3 classes"}


def load_tile(path):
    """Every BuildingPart's LOD2.2 shell, as rings of world coordinates."""
    parser = CityJSONParser(path)
    parts = []
    for pid, part in parser.get_building_parts().items():
        geom = parser.get_geometry_by_lod(part, "2.2")
        if geom is None:
            continue
        faces = parser.get_shell_faces(geom)
        labels = parser.get_semantic_labels(geom) or [None] * len(faces)
        rings = [[tuple(parser.vertices[i]) for i in f] for f in faces]
        if not rings:
            continue
        parts.append({"id": pid, "rings": rings, "labels": labels,
                      "type": classify(rings, labels)})
    return parts


def draw(parts, cam, to_screen, cv):
    """One painter's pass over every face in the tile, farthest first."""
    faces = []
    for b in parts:
        color = ROOF_COLOR.get(b["type"], ROOF_OTHER)
        for ring, lab in zip(b["rings"], b["labels"]):
            nrm = normal(ring)
            if sum(nrm[i] * cam.v[i] for i in range(3)) <= 1e-9:
                continue                                   # facing away
            base = color if lab == "RoofSurface" else WALL
            lam = max(0.0, sum(nrm[i] * cam.light[i] for i in range(3)))
            faces.append((min(cam.project(p)[2] for p in ring),
                          [to_screen(p) for p in ring],
                          shade(base, LIT_FLOOR + (1.0 - LIT_FLOOR) * lam),
                          shade(base, 0.44 + 0.26 * lam)))

    faces.sort(key=lambda t: t[0])
    for _, pts, fill, edge in faces:
        cv.poly(pts, fill=fill, stroke=edge, width=0.6)
    return len(faces)


def _tw(s, size):
    """Rough advance width; the legend only needs to lay itself out."""
    return 0.52 * size * len(s)


def legend(cv, right, y, counts):
    """One horizontal row in the title strip, right-aligned at `right`."""
    size, chip, gap, pad = 20, 18, 9, 30
    items = [(k, NAME[k], f"{counts.get(k, 0):,}") for k in ORDER]
    widths = [chip + gap + _tw(n, size) + gap + _tw(c, size) for _, n, c in items]
    x = right - (sum(widths) + pad * (len(items) - 1))
    for (key, name, count), w in zip(items, widths):
        color = ROOF_COLOR.get(key, ROOF_OTHER)
        cv.rect(x, y - 15, chip, chip, fill=color, stroke=shade(color, 0.7),
                width=1.2)
        cv.text(x + chip + gap, y, name, size, INK, "start")
        cv.text(x + chip + gap + _tw(name, size) + gap, y, count, size, MUTED,
                "start")
        x += w + pad


def render(tile, want_svg=False):
    gt = load_tile(os.path.join(ROOT, "data", f"{tile}.city.json"))
    rc = load_tile(os.path.join(ROOT, "output", f"{tile}_lod22.city.json"))

    cam = Camera(math.radians(CAM_AZ), math.radians(CAM_EL))

    # one extent for both images, taken from the ground truth; the map fills
    # the width and the canvas height follows from the tile's own aspect
    pts = [cam.project(p) for b in gt for ring in b["rings"] for p in ring]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    scale = (W - 2 * MARGIN) / (max(xs) - min(xs))
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    height = int(round(TOP + (max(ys) - min(ys)) * scale + MARGIN))

    def to_screen(p):
        sx, sy, _ = cam.project(p)
        return (W / 2 + (sx - mx) * scale,
                (TOP + height - MARGIN) / 2 + (sy - my) * scale)

    for key, title, parts in (("groundtruth", "Ground truth", gt),
                              ("output", "Reconstructed", rc)):
        counts = {}
        for b in parts:
            counts[b["type"]] = counts.get(b["type"], 0) + 1

        cv = Canvas(W, height)
        cv.rect(0, 0, W, height, fill=BG)
        cv.text(MARGIN + 22, 56, title, 34, INK, "start", True)
        cv.text(MARGIN + 22, 86, f"tile {tile}  ·  {len(parts):,} building parts",
                19, MUTED, "start")
        legend(cv, W - MARGIN - 22, 74, counts)
        n = draw(parts, cam, to_screen, cv)

        png = os.path.join(FIGS, f"example-{key}-annotated.png")
        cv.to_png(png)
        print(f"wrote {os.path.relpath(png, ROOT)}  "
              f"({len(parts):,} parts, {n:,} visible faces)")
        if want_svg:
            svg = os.path.join(FIGS, f"example-{key}-annotated.svg")
            cv.to_svg(svg)
            print(f"wrote {os.path.relpath(svg, ROOT)}  "
                  f"({os.path.getsize(svg) / 1e6:.1f} MB)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    render(args[0] if args else TILE, want_svg="--svg" in sys.argv)
