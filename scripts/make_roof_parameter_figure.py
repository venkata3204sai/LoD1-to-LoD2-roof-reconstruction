"""
Generate the roof-parameterisation figure (docs/figures/roof-parameterisation.svg).

Top row    : plan view of the three roof classes, showing which nodes are added.
Bottom row : isometric view with the predicted parameters dimensioned.

Geometry is projected, not drawn by hand, so the isometric row is guaranteed
consistent with the plan row and with the construction code:

  h_r  = (ridge_z - ground_z) / building_height          ml_models_revised.py
  d_in = (L - L_ridge) / (2 * L)                         ml_models_revised.py

Run:  python scripts/make_roof_parameter_figure.py
"""

import math
import os

# ---------------------------------------------------------------- parameters

SCALE = 112.0
COS30 = math.cos(math.radians(30))
SIN30 = math.sin(math.radians(30))

L = 2.00        # long-axis length of the footprint
W = 1.15        # short-axis width
H = 0.95        # building_height: ground -> eave (the LOD1.3 top face)
HR = 1.60       # ridge height ratio used for drawing (exaggerated)
DIN = 0.20      # ridge inset ratio used for drawing

Z_RIDGE = HR * H
X_R1 = DIN * L          # near ridge endpoint (hipped)
X_R2 = L - DIN * L      # far ridge endpoint (hipped)

# d_in is dimensioned in the vertical plane through the ridge (y = W/2). That
# is the only plane where raising z moves the dimension line straight up the
# screen: any other y shifts it sideways by (dy)·cos30 as well, and it lands
# back on top of the roof. Screen lengths along x do not depend on y, so these
# dimensions stay directly comparable with L, drawn below in the y = W plane.
Z_DIM = Z_RIDGE + 0.36

# The roof pitch must be steeper than the isometric camera elevation (35.26 deg)
# or the far slope stays visible and the drawing reads as a degenerate mess.
_PITCH = math.degrees(math.atan(((HR - 1) * H) / (W / 2)))
assert _PITCH > 38.0, f"roof pitch {_PITCH:.1f} deg is too shallow to draw cleanly"

CANVAS_W = 1560
CANVAS_H = 1124
COL_X = (260, 780, 1300)
ISO_BASE_Y = 716        # screen y of the footprint centre at ground level

# ---------------------------------------------------------------- palette

INK = "#3f4448"
FACE_TOP = "#f2f4f5"
FACE_LEFT = "#e4e8ea"
FACE_RIGHT = "#d3d9dc"
FACE_HIDDEN = "#f7f8f9"
EAVE_FILL = "#bfe9e9"
EAVE_EDGE = "#2e8b8b"
RIDGE_FILL = "#f5a623"
RIDGE_EDGE = "#a8690a"
ORANGE = "#e8940c"
BLUE = "#1f5fd0"
GREEN = "#12833f"
MUTED = "#8b9296"

SANS = "Segoe UI, Helvetica Neue, Arial, sans-serif"
SERIF = "Cambria, Georgia, Times New Roman, serif"

out = []


def add(s):
    out.append(s)


# ---------------------------------------------------------------- text helpers

def sym(name, sub=None, italic=True):
    """Render a math symbol with an optional subscript."""
    style = ' font-style="italic"' if italic else ""
    s = f'<tspan font-family="{SERIF}"{style}>{name}</tspan>'
    if sub:
        s += (f'<tspan font-family="{SERIF}" font-size="72%" dy="0.30em"'
              f' font-style="italic">{sub}</tspan>'
              f'<tspan dy="-0.30em">&#8203;</tspan>')
    return s


def text(x, y, content, size=17, fill=INK, anchor="middle", weight="400",
         family=SANS, style="normal"):
    add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" '
        f'font-size="{size}" font-weight="{weight}" font-style="{style}" '
        f'fill="{fill}" text-anchor="{anchor}">{content}</text>')


# ---------------------------------------------------------------- projection

def iso(p, cx):
    """Project a 3D point onto screen coordinates for the column at cx."""
    x, y, z = p
    sx = (x - y) * COS30
    sy = (x + y) * SIN30 - z
    ax = (L / 2 - W / 2) * COS30
    ay = (L / 2 + W / 2) * SIN30
    return (cx + (sx - ax) * SCALE, ISO_BASE_Y + (sy - ay) * SCALE)


def face(pts, cx, fill, stroke=INK, width=1.6, opacity=1.0):
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in (iso(p, cx) for p in pts))
    add(f'<polygon points="{d}" fill="{fill}" fill-opacity="{opacity}" '
        f'stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round"/>')


def line3(p1, p2, cx, stroke=INK, width=1.6, dash=None, cap="round"):
    x1, y1 = iso(p1, cx)
    x2, y2 = iso(p2, cx)
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width}" stroke-linecap="{cap}"{d}/>')


def node(p, cx, kind="eave", r=8.5):
    x, y = iso(p, cx)
    fill, edge = (EAVE_FILL, EAVE_EDGE) if kind == "eave" else (RIDGE_FILL, RIDGE_EDGE)
    add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" '
        f'stroke="{edge}" stroke-width="2"/>')


# ---------------------------------------------------------------- dimensions

def arrowhead(tip, direction, color, size=8.0):
    """Filled triangle at `tip` pointing along `direction` (screen space)."""
    dx, dy = direction
    n = math.hypot(dx, dy) or 1.0
    dx, dy = dx / n, dy / n
    px, py = -dy, dx
    b = (tip[0] - dx * size, tip[1] - dy * size)
    p1 = (b[0] + px * size * 0.36, b[1] + py * size * 0.36)
    p2 = (b[0] - px * size * 0.36, b[1] - py * size * 0.36)
    add(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} '
        f'{p2[0]:.1f},{p2[1]:.1f}" fill="{color}"/>')


def dim(a, b, color, width=1.7, ticks=True):
    """Double-headed dimension line between two screen points."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    add(f'<line x1="{a[0] + ux * 2:.1f}" y1="{a[1] + uy * 2:.1f}" '
        f'x2="{b[0] - ux * 2:.1f}" y2="{b[1] - uy * 2:.1f}" '
        f'stroke="{color}" stroke-width="{width}"/>')
    arrowhead(a, (-ux, -uy), color)
    arrowhead(b, (ux, uy), color)
    if ticks:
        px, py = -uy, ux
        for q in (a, b):
            add(f'<line x1="{q[0] - px * 5:.1f}" y1="{q[1] - py * 5:.1f}" '
                f'x2="{q[0] + px * 5:.1f}" y2="{q[1] + py * 5:.1f}" '
                f'stroke="{color}" stroke-width="{width}"/>')


def label_on(a, b, s, color, size=17, above=True, d=27):
    """Centre a label clear of a slanted dimension line, offset perpendicular."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    nx, ny = dy / n, -dx / n
    if not above:
        nx, ny = -nx, -ny
    text((a[0] + b[0]) / 2 + nx * d, (a[1] + b[1]) / 2 + ny * d + 6,
         s, size, color, "middle")


def witness(a, b, color):
    add(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
        f'stroke="{color}" stroke-width="1" stroke-dasharray="3 3" opacity="0.75"/>')


# ---------------------------------------------------------------- solids

def walls(cx):
    """The two LOD1.3 wall faces the camera can see."""
    face([(0, W, 0), (L, W, 0), (L, W, H), (0, W, H)], cx, FACE_LEFT)
    face([(L, 0, 0), (L, W, 0), (L, W, H), (L, 0, H)], cx, FACE_RIGHT)


# The camera looks down the (1, 1, 1) direction, so the faces at y = 0 and
# x = 0 are always hidden; only the eave nodes on visible faces are drawn.
VISIBLE_EAVES = [(L, 0, H), (L, W, H), (0, W, H)]


def solid_flat(cx):
    walls(cx)
    face([(0, 0, H), (L, 0, H), (L, W, H), (0, W, H)], cx, FACE_TOP)
    for p in VISIBLE_EAVES + [(0, 0, H)]:      # flat: the far corner is visible
        node(p, cx, "eave")


def solid_gabled(cx):
    r1, r2 = (0, W / 2, Z_RIDGE), (L, W / 2, Z_RIDGE)
    walls(cx)
    face([(0, W, H), (L, W, H), r2, r1], cx, FACE_TOP)     # near slope
    face([(L, 0, H), (L, W, H), r2], cx, FACE_RIGHT)       # gable end at x = L
    line3(r1, r2, cx, ORANGE, 3.4)
    line3(r1, (0, W, H), cx, ORANGE, 3.0)
    line3(r2, (L, 0, H), cx, ORANGE, 3.0)
    line3(r2, (L, W, H), cx, ORANGE, 3.0)
    for p in VISIBLE_EAVES:
        node(p, cx, "eave")
    node(r1, cx, "ridge")
    node(r2, cx, "ridge")


def solid_hipped(cx):
    r1, r2 = (X_R1, W / 2, Z_RIDGE), (X_R2, W / 2, Z_RIDGE)
    walls(cx)
    face([(0, W, H), (L, W, H), r2, r1], cx, FACE_TOP)     # near slope
    face([(L, 0, H), (L, W, H), r2], cx, FACE_RIGHT)       # hip end at x = L
    line3(r1, r2, cx, ORANGE, 3.4)
    for corner, r in (((0, W, H), r1), ((L, 0, H), r2), ((L, W, H), r2)):
        line3(corner, r, cx, ORANGE, 3.0)
    for p in VISIBLE_EAVES:
        node(p, cx, "eave")
    node(r1, cx, "ridge")
    node(r2, cx, "ridge")


# ---------------------------------------------------------------- annotation

def height_dims(cx, ridge_x=None):
    """Vertical dimensions from the ground, which is what h_r is a ratio of."""
    g = iso((0, W, 0), cx)          # ground at the near-left corner
    e = iso((0, W, H), cx)          # eave at the same corner
    x_h = g[0] - 34
    witness((g[0] - 4, g[1]), (x_h - 8, g[1]), MUTED)
    witness((e[0] - 4, e[1]), (x_h - 8, e[1]), MUTED)
    dim((x_h, g[1]), (x_h, e[1]), BLUE)
    text(x_h - 12, (g[1] + e[1]) / 2 + 6, sym("H"), 20, BLUE, "end")

    if ridge_x is None:
        return

    # transfer the ridge level to the corner along two constant-height legs
    aux = (0, W, Z_RIDGE)
    line3((ridge_x, W / 2, Z_RIDGE), (0, W / 2, Z_RIDGE), cx, BLUE, 1.2, dash="5 4")
    line3((0, W / 2, Z_RIDGE), aux, cx, BLUE, 1.2, dash="5 4")
    a = iso(aux, cx)
    x_r = g[0] - 78
    witness((g[0] - 4, g[1]), (x_r - 8, g[1]), MUTED)
    witness((a[0] - 4, a[1]), (x_r - 8, a[1]), MUTED)
    dim((x_r, g[1]), (x_r, a[1]), BLUE)
    text(x_r - 12, (g[1] + a[1]) / 2 + 6, sym("H", "ridge"), 20, BLUE, "end")


def long_axis_dim(cx, color):
    """The long-axis length L, offset below the near wall."""
    g1 = iso((0, W, 0), cx)
    g2 = iso((L, W, 0), cx)
    off = 34
    witness((g1[0], g1[1] + 4), (g1[0], g1[1] + off + 4), MUTED)
    witness((g2[0], g2[1] + 4), (g2[0], g2[1] + off + 4), MUTED)
    a, b = (g1[0], g1[1] + off), (g2[0], g2[1] + off)
    dim(a, b, color, width=1.6)
    label_on(a, b, sym("L") + " (long axis)", color, above=False, d=30)


def ridge_leader(x, cx, color):
    """Carry a ridge endpoint straight up to the dimension line."""
    line3((x, W / 2, Z_RIDGE), (x, W / 2, Z_DIM), cx, color, 1.2, dash="4 4")


def edge_leader(x, cx, color):
    """Carry a short edge up to the dimension line, via its visible corner."""
    line3((x, W, H), (x, W / 2, H), cx, color, 1.2, dash="4 4")
    line3((x, W / 2, H), (x, W / 2, Z_DIM), cx, color, 1.2, dash="4 4")


def inset_dims(cx):
    """d_in is measured along the long axis, inwards from each short edge.

    Everything is dimensioned in the plane of the near wall (y = W), the same
    plane as L, so the two measurements are directly comparable. The dimension
    line sits above the roof so no arrow ever runs along the ridge itself.
    """
    a, b = (0, W / 2, Z_DIM), (X_R1, W / 2, Z_DIM)
    c, d = (X_R2, W / 2, Z_DIM), (L, W / 2, Z_DIM)

    edge_leader(0, cx, GREEN)
    edge_leader(L, cx, GREEN)
    ridge_leader(X_R1, cx, GREEN)
    ridge_leader(X_R2, cx, GREEN)

    # the full-span ridge a gabled roof would have: the d_in = 0 reference
    line3(a, d, cx, GREEN, 1.2, dash="7 5")

    dim(iso(a, cx), iso(b, cx), GREEN)
    dim(iso(c, cx), iso(d, cx), GREEN)

    m1 = iso((X_R1 / 2, W / 2, Z_DIM), cx)
    m2 = iso(((X_R2 + L) / 2, W / 2, Z_DIM), cx)
    label = sym("d", "in") + " · " + sym("L")
    text(m1[0] - 16, m1[1] - 16, label, 18, GREEN, "end")
    text(m2[0] + 16, m2[1] - 16, label, 18, GREEN, "start")

    long_axis_dim(cx, GREEN)


def ridge_span_note(cx):
    """Gabled: the ridge spans the full long axis, i.e. d_in = 0."""
    long_axis_dim(cx, MUTED)
    a, d = (0, W / 2, Z_DIM), (L, W / 2, Z_DIM)
    ridge_leader(0, cx, MUTED)
    ridge_leader(L, cx, MUTED)
    dim(iso(a, cx), iso(d, cx), MUTED, width=1.5)
    # the label is horizontal but the line is slanted, so it needs enough
    # perpendicular clearance for its own half-width to stay off the line
    label_on(iso(a, cx), iso(d, cx), sym("L", "ridge") + " = " + sym("L"),
             MUTED, above=True, d=48)


# ---------------------------------------------------------------- plan views

PW = 300
PH = PW * W / L         # plan aspect matches the isometric footprint
PLAN_TOP = 100


def plan_rect(cx):
    x0, y0 = cx - PW / 2, PLAN_TOP
    add(f'<rect x="{x0}" y="{y0}" width="{PW}" height="{PH}" fill="#ffffff" '
        f'stroke="{INK}" stroke-width="2"/>')
    return x0, y0, x0 + PW, y0 + PH


def pnode(x, y, kind="eave", r=13):
    fill, edge = (EAVE_FILL, EAVE_EDGE) if kind == "eave" else (RIDGE_FILL, RIDGE_EDGE)
    add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" '
        f'stroke="{edge}" stroke-width="2.4"/>')


def pline(x1, y1, x2, y2, stroke=ORANGE, width=3.4):
    add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width}" stroke-linecap="round"/>')


def plan_flat(cx):
    x0, y0, x1, y1 = plan_rect(cx)
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        pnode(*p)


def plan_gabled(cx):
    x0, y0, x1, y1 = plan_rect(cx)
    ym = (y0 + y1) / 2
    pline(x0, y0, x0, y1)            # short edges split by the ridge nodes
    pline(x1, y0, x1, y1)
    pline(x0, ym, x1, ym)            # ridge, along the long axis
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        pnode(*p)
    pnode(x0, ym, "ridge")
    pnode(x1, ym, "ridge")


def plan_hipped(cx):
    x0, y0, x1, y1 = plan_rect(cx)
    ym = (y0 + y1) / 2
    rx0, rx1 = x0 + DIN * PW, x1 - DIN * PW
    for corner, rx in (((x0, y0), rx0), ((x0, y1), rx0),
                       ((x1, y0), rx1), ((x1, y1), rx1)):
        pline(corner[0], corner[1], rx, ym)
    pline(rx0, ym, rx1, ym)
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        pnode(*p)
    pnode(rx0, ym, "ridge")
    pnode(rx1, ym, "ridge")

    # d_in shown where it is actually defined: in plan, along the long axis
    yd = y1 + 48
    witness((x0, y1 + 16), (x0, yd + 6), MUTED)
    witness((rx0, ym), (rx0, yd + 6), MUTED)
    witness((rx1, ym), (rx1, yd + 6), MUTED)
    witness((x1, y1 + 16), (x1, yd + 6), MUTED)
    dim((x0, yd), (rx0, yd), GREEN, width=1.5)
    dim((rx1, yd), (x1, yd), GREEN, width=1.5)
    dim((rx0, yd), (rx1, yd), MUTED, width=1.3, ticks=False)
    text((x0 + rx0) / 2, yd - 9, sym("d", "in") + " · " + sym("L"), 15, GREEN)
    text((rx1 + x1) / 2, yd - 9, sym("d", "in") + " · " + sym("L"), 15, GREEN)
    text((rx0 + rx1) / 2, yd - 9, sym("L", "ridge"), 15, MUTED)


# ---------------------------------------------------------------- assembly

add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" '
    f'height="{CANVAS_H}" viewBox="0 0 {CANVAS_W} {CANVAS_H}">')
add(f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="#ffffff"/>')

titles = ("Flat", "Gabled", "Hipped")
for cx, t in zip(COL_X, titles):
    text(cx, 62, t, 34, INK, "middle", "700")

plan_flat(COL_X[0])
plan_gabled(COL_X[1])
plan_hipped(COL_X[2])

CAP_Y = 372
text(COL_X[0], CAP_Y, "4 eave nodes, no nodes added", 18)
text(COL_X[1], CAP_Y, "ridge along the long axis,", 18)
text(COL_X[1], CAP_Y + 24, "endpoints at the short-edge midpoints", 18)
text(COL_X[2], CAP_Y, "ridge along the long axis, inset from", 18)
text(COL_X[2], CAP_Y + 24, "each short edge by " + sym("d", "in") + " · " + sym("L"), 18)

solid_flat(COL_X[0])
height_dims(COL_X[0])

solid_gabled(COL_X[1])
height_dims(COL_X[1], ridge_x=0)
ridge_span_note(COL_X[1])

solid_hipped(COL_X[2])
height_dims(COL_X[2], ridge_x=X_R1)
inset_dims(COL_X[2])

# ---- parameter boxes

BOX_Y = 884
LINE_H = 27


BOX_H = 22 + LINE_H * 4         # sized for the busiest box; all three match


def box(cx, w, stroke, lines):
    x = cx - w / 2
    add(f'<rect x="{x:.1f}" y="{BOX_Y}" width="{w}" height="{BOX_H}" rx="7" '
        f'fill="#ffffff" stroke="{stroke}" stroke-width="1.8"/>')
    top = BOX_Y + (BOX_H - LINE_H * len(lines)) / 2 + 20
    for i, (s, size, fill, weight) in enumerate(lines):
        text(cx, top + i * LINE_H, s, size, fill, "middle", weight)


H_RATIO = sym("h", "r") + " = " + sym("H", "ridge") + " / " + sym("H")

box(COL_X[0], 340, MUTED, [
    ("No parameters to predict", 18, INK, "600"),
    ("roof = the LOD1.3 top face", 16, MUTED, "400"),
    (sym("H") + " = building height above ground", 16, MUTED, "400"),
])

box(COL_X[1], 400, BLUE, [
    ("1 parameter to predict", 18, INK, "600"),
    (H_RATIO, 21, BLUE, "600"),
    ("ridge height ratio, typically 1.0 – 1.3", 16, MUTED, "400"),
])

box(COL_X[2], 460, GREEN, [
    ("2 parameters to predict", 18, INK, "600"),
    (H_RATIO, 21, BLUE, "600"),
    (sym("d", "in") + " = ( " + sym("L") + " − " + sym("L", "ridge")
     + " ) / 2" + sym("L"), 21, GREEN, "600"),
    (sym("d", "in") + " = 0 → gabled&#160;&#160;·&#160;&#160;"
     + sym("d", "in") + " = 0.5 → pyramid", 16, MUTED, "400"),
])

# ---- legend

LEG_Y = 1066
items = [
    ("circle", EAVE_FILL, EAVE_EDGE, "eave node (from LOD1.3)"),
    ("circle", RIDGE_FILL, RIDGE_EDGE, "ridge node (added)"),
    ("swatch", BLUE, BLUE, "predicted height parameter"),
    ("swatch", GREEN, GREEN, "predicted plan parameter"),
]
widths = [230, 205, 265, 250]
total = sum(widths)
x = (CANVAS_W - total) / 2
for (kind, fill, edge, label), w in zip(items, widths):
    if kind == "circle":
        add(f'<circle cx="{x + 12:.1f}" cy="{LEG_Y - 5}" r="10" fill="{fill}" '
            f'stroke="{edge}" stroke-width="2.2"/>')
    else:
        dim((x + 1, LEG_Y - 5), (x + 25, LEG_Y - 5), fill, width=1.8, ticks=False)
    text(x + 32, LEG_Y, label, 17, INK, "start")
    x += w

text(CANVAS_W / 2, LEG_Y + 34,
     "Ridge height and inset are exaggerated for legibility; both are predicted "
     "as dimensionless ratios, so the construction is scale-invariant.",
     15, MUTED, "middle", style="italic")

add("</svg>")

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dest = os.path.join(root, "docs", "figures", "roof-parameterisation.svg")
with open(dest, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print(f"wrote {dest}")
