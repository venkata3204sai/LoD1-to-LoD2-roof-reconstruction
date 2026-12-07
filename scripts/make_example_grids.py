"""
Generate the compact, paper-ready grids of the agreement close-ups
(docs/figures/example-grid-{flat,gabled,hipped}).

Same geometry, same camera rules, same palette and the same measured numbers as
scripts/make_example_closeups.py -- this file only re-arranges them. One figure
per roof type, with the "Ground Truth" / "Reconstructed" headings written once
at the top and every example stacked underneath as its own row:

    +---------------------------+---------------------------+
    |        Ground Truth       |       Reconstructed       |
    +---------------------------+---------------------------+
    | [] flat                   | [] flat                   |
    |        <solid>   H = ...  |        <solid>   H = ...  |
    | footprint ..  volume ..   | volume ..  d volume ..    |
    +---------------------------+---------------------------+
    | ... second example ...                                |
    +-------------------------------------------------------+

The single-row hipped figure uses the identical layout so the three figures sit
together on a page. Each row is only as tall as the building it draws (the
solid is fitted to the full column width), and the four-line statistics block
and the axis gizmo share one strip under each panel -- which is where the white
space in the original one-building-per-figure screenshots went.

Run:  python scripts/make_example_grids.py
"""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import make_example_closeups as base                     # noqa: E402
from make_example_closeups import (                       # noqa: E402
    Canvas, Camera, camera_azimuth, draw_solid, footprint, gt_presentation,
    height, load_solid, roof_faces, shade,
    INK, MUTED, RULE, DIM, ROOF_COLOR, ROOF_OTHER,
    AX_X, AX_Y, AX_Z,
)

ROOT = base.ROOT
FIGS = base.FIGS

# ---------------------------------------------------------------- the groups

# Each entry of "rows" is a case from make_example_closeups.CASES, by key, so
# there is exactly one definition of tile / part / camera per building.
GROUPS = [
    {"key": "example-grid-flat",
     "rows": ["example-flat-roof", "example-match-flat"]},
    {"key": "example-grid-gabled",
     "rows": ["example-match-gabled", "example-match-gabled-row"]},
    {"key": "example-grid-hipped",
     "rows": ["example-match-hipped"]},
]

CASE_BY_KEY = {c["key"]: c for c in base.CASES}

# ---------------------------------------------------------------- canvas

W = 1600
PANEL_W = W // 2

MARGIN = 30            # panel side padding
HEADER_H = 62          # the one "Ground Truth" / "Reconstructed" row
BADGE_H = 40           # colour chip + roof-type name, per panel
FOOT_H = 78            # axis gizmo + one-line statistics, per panel
ART_PAD = 8            # keeps strokes off the row separators

DIM_RESERVE = 158      # right-hand strip kept free for "H = 0.000 m"
DIM_GAP = 26           # dimension line, right of the silhouette
ART_MAX = 620          # a very tall building stops growing the row here

GIZ_L = 24             # compact axis gizmo, in the foot strip of the left panel
GIZ_LABEL = 13
GIZ_X = 38             # its origin, from the panel's left text margin
GIZ_Y = 39             # its origin, from the top of the foot strip


# ---------------------------------------------------------------- measuring

def measure(case):
    """Everything a row needs: both solids, both roof types, the camera."""
    tile, part = case["tile"], case["part"]
    gt = load_solid(os.path.join(ROOT, "data", f"{tile}.city.json"), part)
    rc = load_solid(os.path.join(ROOT, "output", f"{tile}_lod22.city.json"), part)

    _, gt_area = footprint(gt)

    # Same rule as make_example_closeups.render_case: the evaluation record is
    # authoritative, the RoofSurface count is the fallback for the tiles that
    # were reconstructed without one.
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
    cam = Camera(math.radians(az), math.radians(case.get("el", base.CAM_EL)))

    pts = [cam.project(v) for v in gt["verts"] + rc["verts"]]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]

    return {"case": case, "gt": gt, "rc": rc, "area": gt_area, "cam": cam,
            "az": az, "gt_type": gt_type, "pred_type": pred_type,
            "bbox": (min(xs), max(xs), min(ys), max(ys))}


# ---------------------------------------------------------------- drawing

def badge(cv, x, y, label, color):
    """Colour chip + roof-type name, right-aligned at x.

    Same right-hand placement as the one-building figures, which also keeps the
    top-left corner of the drawing free for the axis gizmo.
    """
    size = 22 if len(label) <= 16 else 19
    w = 18
    cv.text(x, y, label, size, INK, "end", True)
    cx = x - 0.60 * size * len(label) - w - 12
    cv.rect(cx, y - w, w, w, fill=color, stroke=shade(color, 0.7), width=1.4)


def small_gizmo(cv, cam, ox, oy):
    for d, name, col in (((1, 0, 0), "X", AX_X),
                         ((0, 1, 0), "Y", AX_Y),
                         ((0, 0, 1), "Z", AX_Z)):
        sx, sy, _ = cam.project(d)
        tip = (ox + sx * GIZ_L, oy + sy * GIZ_L)
        cv.line((ox, oy), tip, col, 2.2)
        cv.arrowhead(tip, (sx, sy), col, 9)
        cv.text(ox + sx * (GIZ_L + GIZ_LABEL),
                oy + sy * (GIZ_L + GIZ_LABEL) + 5, name, GIZ_LABEL, INK,
                "middle", True)


def stat(cv, x_label, x_value, y, label, value, bold=False, color=INK):
    cv.text(x_label, y, label, 17, MUTED, "start")
    cv.text(x_value, y, value, 19 if bold else 17, color, "end", bold)


def layout(row):
    """Scale and drawing height for one row: the solid fills the column, and a
    very tall building stops at ART_MAX instead of stretching the page."""
    xmin, xmax, ymin, ymax = row["bbox"]
    bw, bh = (xmax - xmin) or 1e-9, (ymax - ymin) or 1e-9
    art_w = PANEL_W - 2 * MARGIN - DIM_RESERVE
    scale = min(art_w / bw, ART_MAX / bh)
    return art_w, scale, bh * scale + 2 * ART_PAD


def draw_row(cv, row, y):
    """Draw one example, both panels, starting at canvas y. Returns its height."""
    gt, rc, cam = row["gt"], row["rc"], row["cam"]
    xmin, xmax, ymin, ymax = row["bbox"]
    art_w, scale, art_h = layout(row)

    art_top = y + BADGE_H
    art_cy = art_top + art_h / 2
    art_cx = MARGIN + art_w / 2                       # panel-relative
    mx, my = (xmin + xmax) / 2, (ymin + ymax) / 2

    gt_label, gt_color, _ = gt_presentation(row["gt_type"], gt)
    pred = row["pred_type"]
    panels = [
        (gt, gt_label, gt_color, None),
        (rc, pred or "other", ROOF_COLOR.get(pred, ROOF_OTHER), gt),
    ]

    for k, (solid, rtype, color, ref) in enumerate(panels):
        x0 = k * PANEL_W

        def to_screen(p, x0=x0):
            sx, sy, _ = cam.project(p)
            return (x0 + art_cx + (sx - mx) * scale, art_cy + (sy - my) * scale)

        badge(cv, x0 + PANEL_W - MARGIN, y + 28, rtype, color)
        draw_solid(cv, solid, cam, to_screen, color)

        # -- height dimension, just outside the right-hand silhouette
        zmin = min(v[2] for v in solid["verts"])
        zmax = max(v[2] for v in solid["verts"])
        ring, _ = footprint(solid)
        corner = max(ring, key=lambda p: to_screen(p)[0])
        foot = to_screen((corner[0], corner[1], zmin))
        top = to_screen((corner[0], corner[1], zmax))
        a, b = (foot[0] + DIM_GAP, foot[1]), (top[0] + DIM_GAP, top[1])
        cv.line((foot[0] + 6, foot[1]), (a[0] + 8, a[1]), RULE, 1.4, dash=(6, 5))
        cv.line((top[0] + 6, top[1]), (b[0] + 8, b[1]), RULE, 1.4, dash=(6, 5))
        cv.dim_line(a, b, DIM, 2.0)
        cv.text(b[0] + 14, (a[1] + b[1]) / 2 + 6,
                f"H = {zmax - zmin:.3f} m", 20, DIM, "start", True)

        # -- the numbers, one line, at fixed columns so the rows line up
        foot_top = art_top + art_h
        fy = foot_top + 46
        L = x0 + MARGIN
        if ref is None:
            # the axis gizmo shares this strip: both panels use one camera, so
            # it is drawn once, ahead of the ground-truth numbers
            small_gizmo(cv, cam, L + GIZ_X, foot_top + GIZ_Y)
            L += 100
            stat(cv, L, L + 180, fy, "footprint", f"{row['area']:,.2f} m²")
            stat(cv, L + 220, L + 440, fy, "volume",
                 f"{solid['volume']:,.3f} m³", bold=True)
        else:
            dv = solid["volume"] - ref["volume"]
            dh = height(solid) - height(ref)
            stat(cv, L, L + 190, fy, "volume",
                 f"{solid['volume']:,.3f} m³", bold=True)
            stat(cv, L + 218, L + 500, fy, "Δ volume",
                 f"{dv:+,.3f} m³  ({dv / ref['volume'] * 100:+.1f} %)",
                 color=MUTED)
            stat(cv, L + 540, L + 700, fy, "Δ H", f"{dh:+.3f} m", color=MUTED)

    return BADGE_H + art_h + FOOT_H


def render_group(group):
    rows = [measure(CASE_BY_KEY[k]) for k in group["rows"]]

    # height first: every row is only as tall as the building it draws
    heights = [BADGE_H + layout(r)[2] + FOOT_H for r in rows]
    total_h = int(round(HEADER_H + sum(heights)))

    cv = Canvas(W, total_h)
    cv.rect(0, 0, W, total_h, fill="#ffffff")

    cv.text(PANEL_W / 2, 44, "Ground Truth", 32, INK, "middle", True)
    cv.text(PANEL_W * 1.5, 44, "Reconstructed", 32, INK, "middle", True)
    cv.line((0, HEADER_H), (W, HEADER_H), RULE, 2.0)

    y = HEADER_H
    for i, r in enumerate(rows):
        y += draw_row(cv, r, y)
        if i < len(rows) - 1:
            cv.line((0, y), (W, y), RULE, 1.6)

    cv.line((PANEL_W, 0), (PANEL_W, total_h), RULE, 2.0)
    cv.rect(0.5, 0.5, W - 1, total_h - 1, stroke=RULE, width=2.0)

    svg = os.path.join(FIGS, group["key"] + ".svg")
    png = os.path.join(FIGS, group["key"] + ".png")
    cv.to_svg(svg)
    cv.to_png(png)
    detail = ", ".join(f"{r['case']['key']} [{r['gt_type'] or 'other'} -> "
                       f"{r['pred_type']}]" for r in rows)
    print(f"wrote {os.path.relpath(png, ROOT)}  {W}x{total_h}   {detail}")


if __name__ == "__main__":
    for g in GROUPS:
        render_group(g)
