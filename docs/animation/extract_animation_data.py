"""
Extract real geometry + ML results from the thesis pipeline data and bake
them into a compact JS data file for the 3D pipeline animation.

Reads (read-only):
  data/<TILE>.city.json            LOD1.3 input + LOD2.2 ground truth
  output/<TILE>_lod22.city.json    reconstructed LOD2.2 (pipeline output)
  output/<TILE>_evaluation.json    per-building predictions + errors
  output/ml_results_revised.json   model comparison / selected features

Writes: data.js next to this script (const ANIM = {...};)
"""
import sys, json, math, os

# repo root = two levels above this script (docs/animation/ -> repo)
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(OUT_DIR, "..", ".."))
TILE = "9-560-628"
# one hero per roof type, all held-out + correctly classified, close together
HEROES = {
    "flat":   "NL.IMBAG.Pand.0307100000328285-0",   # vol err ~0.0%
    "gabled": "NL.IMBAG.Pand.0307100000379369-0",   # ridge err 0.1 cm (protagonist)
    "hipped": "NL.IMBAG.Pand.0307100000378265-0",   # only correct hipped in tile
}
ORIGIN_HERO = "gabled"     # local coordinate origin
CONTEXT_RADIUS = 420.0     # m around the heroes' centroid for the city context

sys.path.insert(0, REPO)
from cityjson_parser import CityJSONParser
import feature_extraction as fe

# ---------------------------------------------------------------- helpers

def r2(x):
    return round(float(x), 2)

def polygon_area_signed(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return a / 2.0

def ensure_ccw(pts):
    return pts if polygon_area_signed(pts) > 0 else pts[::-1]

def earclip(pts):
    """Ear-clipping triangulation of a simple 2D polygon.
    Returns list of index triples into pts. Falls back to fan."""
    n = len(pts)
    if n < 3:
        return []
    if n == 3:
        return [(0, 1, 2)]
    idx = list(range(n))
    if polygon_area_signed(pts) < 0:
        idx = idx[::-1]
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        ear_found = False
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[(k - 1) % m], idx[k], idx[(k + 1) % m]
            ax, ay = pts[i0]; bx, by = pts[i1]; cx, cy = pts[i2]
            cross = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if cross <= 1e-12:
                continue  # reflex
            # any other vertex inside?
            inside = False
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                px, py = pts[j]
                d1 = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
                d2 = (cx - bx) * (py - by) - (cy - by) * (px - bx)
                d3 = (ax - cx) * (py - cy) - (ay - cy) * (px - cx)
                if d1 >= -1e-12 and d2 >= -1e-12 and d3 >= -1e-12:
                    inside = True
                    break
            if inside:
                continue
            tris.append((i0, i1, i2))
            del idx[k]
            ear_found = True
            break
        if not ear_found:
            break
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    if not tris:  # degenerate fallback: fan
        tris = [(0, i, i + 1) for i in range(1, n - 1)]
    return tris

def newell_normal(coords):
    nx = ny = nz = 0.0
    n = len(coords)
    for i in range(n):
        x1, y1, z1 = coords[i]
        x2, y2, z2 = coords[(i + 1) % n]
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    return (nx, ny, nz)

def triangulate_face3d(coords):
    """Triangulate a planar 3D polygon: project on dominant normal axis."""
    nx, ny, nz = newell_normal(coords)
    ax_, ay_, az_ = abs(nx), abs(ny), abs(nz)
    if az_ >= ax_ and az_ >= ay_:
        proj = [(c[0], c[1]) for c in coords]
        flip = nz < 0
    elif ax_ >= ay_:
        proj = [(c[1], c[2]) for c in coords]
        flip = nx < 0
    else:
        proj = [(c[2], c[0]) for c in coords]
        flip = ny < 0
    tris = earclip(proj)
    if flip:
        tris = [(a, c, b) for (a, b, c) in tris]
    return tris

# ---------------------------------------------------------------- load

print("Loading tiles (read-only)...")
parser = CityJSONParser(os.path.join(REPO, "data", f"{TILE}.city.json"))
out_parser = CityJSONParser(os.path.join(REPO, "output", f"{TILE}_lod22.city.json"))
with open(os.path.join(REPO, "output", f"{TILE}_evaluation.json")) as f:
    ev = json.load(f)
with open(os.path.join(REPO, "output", "ml_results_revised.json")) as f:
    mlres = json.load(f)

evmap = {e["part_id"]: e for e in ev["per_building"]}
paired = parser.pair_lod13_lod22()
paired_map = {p["part_id"]: p for p in paired}
out_parts = out_parser.get_building_parts()
print(f"data tile: {len(parser.get_buildings())} buildings, "
      f"{len(paired)} LOD1.3/LOD2.2 paired parts, {len(evmap)} evaluated")

# ---------------------------------------------------------------- heroes

def features_for(part_id):
    p = paired_map.get(part_id)
    if not p:
        return None
    return fe.extract_lod13_features(parser, p["lod13"], p["attributes"])

hero_f = {}
for typ, pid in HEROES.items():
    if pid not in evmap:
        sys.exit(f"hero {pid} ({typ}) not found in evaluation data")
    f = features_for(pid)
    if f is None:
        sys.exit(f"hero {pid} ({typ}) feature extraction failed")
    if evmap[pid]["predicted_type"] != typ or not evmap[pid]["type_correct"]:
        sys.exit(f"hero {pid} is not a correctly classified {typ} building")
    hero_f[typ] = f

# local frame: origin at the gabled hero's centroid / ground
HX = hero_f[ORIGIN_HERO]["centroid_x"]
HY = hero_f[ORIGIN_HERO]["centroid_y"]
HZ = hero_f[ORIGIN_HERO]["ground_z"]

def loc(v):
    """world -> local coords (meters, z up, origin at gabled hero)"""
    return [r2(v[0] - HX), r2(v[1] - HY), r2(v[2] - HZ)]

# context is centered on the heroes' shared neighborhood
CCX = sum(f["centroid_x"] for f in hero_f.values()) / 3
CCY = sum(f["centroid_y"] for f in hero_f.values()) / 3
for typ, f in hero_f.items():
    e = evmap[HEROES[typ]]
    print(f"HERO {typ:>6}: {HEROES[typ]}  area={f['footprint_area']:.1f} "
          f"h={f['building_height']:.2f} ridge_err={e['ridge_height_abs_error']:.3f} "
          f"vol_err={e['volume_relative_error']:+.3f} "
          f"at local {r2(f['centroid_x']-HX)},{r2(f['centroid_y']-HY)}")

# ---------------------------------------------------------------- context city

hero_pid_to_type = {pid: typ for typ, pid in HEROES.items()}

def extract_lod13_prism(part_id, p):
    faces = parser.get_shell_faces(p["lod13"])
    fp_idx = fe.extract_footprint(faces, parser.vertices)
    if not fp_idx or len(fp_idx) < 3:
        return None
    fp = [(parser.vertices[i][0], parser.vertices[i][1]) for i in fp_idx]
    all_idx = set()
    for face in faces:
        all_idx.update(face)
    zs = [parser.vertices[i][2] for i in all_idx]
    gz, tz = min(zs), max(zs)
    cx = sum(x for x, _ in fp) / len(fp)
    cy = sum(y for _, y in fp) / len(fp)
    return fp, gz, tz, cx, cy

context = []
recon = []            # reconstructed LOD2.2 meshes for the finale morph
skipped = 0
for pid, p in paired_map.items():
    prism = extract_lod13_prism(pid, p)
    if prism is None:
        skipped += 1
        continue
    fp, gz, tz, cx, cy = prism
    d = math.hypot(cx - CCX, cy - CCY)
    if d > CONTEXT_RADIUS:
        continue
    fp_ccw = ensure_ccw(fp)
    entry = {
        "fp": [[r2(x - HX), r2(y - HY)] for x, y in fp_ccw],
        "g": r2(gz - HZ),
        "t": r2(tz - HZ),
        "d": r2(d),
    }
    if pid in hero_pid_to_type:
        entry["hero"] = hero_pid_to_type[pid]
    e = evmap.get(pid)
    if e:
        entry["pt"] = {"flat": 0, "gabled": 1, "hipped": 2}[e["predicted_type"]]
        entry["ok"] = 1 if e["type_correct"] else 0
    context.append(entry)

    # reconstructed mesh (predicted LOD2.2) for finale morph; heroes get
    # their own dedicated meshes, so skip them here
    if pid in hero_pid_to_type:
        continue
    op = out_parts.get(pid)
    if op is not None:
        g22 = out_parser.get_geometry_by_lod(op, "2.2") or (
            op["geometry"][0] if op.get("geometry") else None)
        if g22:
            faces22 = out_parser.get_shell_faces(g22)
            labels22 = out_parser.get_semantic_labels(g22)
            vmap = {}
            verts = []
            tris = []
            roof_flags = []
            for fi, face in enumerate(faces22):
                coords = [out_parser.vertices[i] for i in face]
                local_ids = []
                for i in face:
                    if i not in vmap:
                        vmap[i] = len(verts)
                        verts.append(loc(out_parser.vertices[i]))
                    local_ids.append(vmap[i])
                is_roof = 1 if (fi < len(labels22) and labels22[fi] == "RoofSurface") else 0
                for (a, b, c) in triangulate_face3d(coords):
                    tris.append([local_ids[a], local_ids[b], local_ids[c]])
                    roof_flags.append(is_roof)
            recon.append({
                "i": len(context) - 1,     # index into context list
                "v": verts,
                "t": tris,
                "r": roof_flags,
                "top13": r2(tz - HZ),      # morph start z for above-ground verts
            })

print(f"\ncontext buildings within {CONTEXT_RADIUS:.0f} m: {len(context)} "
      f"({sum(1 for c in context if 'pt' in c)} evaluated, "
      f"{len(recon)} with reconstructed LOD2.2), {skipped} skipped tile-wide")

# ---------------------------------------------------------------- hero detail

def mesh_from_geometry(pp, geometry):
    faces = pp.get_shell_faces(geometry)
    labels = pp.get_semantic_labels(geometry)
    vmap, verts, tris, roof_flags = {}, [], [], []
    for fi, face in enumerate(faces):
        coords = [pp.vertices[i] for i in face]
        local_ids = []
        for i in face:
            if i not in vmap:
                vmap[i] = len(verts)
                verts.append(loc(pp.vertices[i]))
            local_ids.append(vmap[i])
        is_roof = 1 if (fi < len(labels) and labels[fi] == "RoofSurface") else 0
        for (a, b, c) in triangulate_face3d(coords):
            tris.append([local_ids[a], local_ids[b], local_ids[c]])
            roof_flags.append(is_roof)
    return {"v": verts, "t": tris, "r": roof_flags}

def ridge_points(mesh):
    """Deduplicated xy of mesh vertices at max z (2 for gabled/hipped)."""
    maxz = max(v[2] for v in mesh["v"])
    pts = []
    for v in mesh["v"]:
        if abs(v[2] - maxz) < 0.05:
            if not any(math.hypot(v[0] - u[0], v[1] - u[1]) < 0.05 for u in pts):
                pts.append(v)
    return pts

heroes_out = {}
for typ, pid in HEROES.items():
    f = hero_f[typ]
    e = evmap[pid]
    pair = paired_map[pid]
    op = out_parts[pid]
    pred_geom = out_parser.get_geometry_by_lod(op, "2.2") or op["geometry"][0]
    pred_mesh = mesh_from_geometry(out_parser, pred_geom)
    gt_mesh = mesh_from_geometry(parser, pair["lod22"])
    g0 = r2(f["ground_z"] - HZ)          # hero's own ground in local frame
    bh = f["building_height"]
    ridge = None
    if typ != "flat":
        ridge = ridge_points(pred_mesh)
        if len(ridge) != 2:
            sys.exit(f"hero {pid} ({typ}): expected 2 ridge points, got {len(ridge)}")
    heroes_out[typ] = {
        "id": pid.replace("NL.IMBAG.Pand.", ""),
        "full_id": pid,
        "fp": [[r2(x - HX), r2(y - HY)] for x, y in
               ensure_ccw(list(f["_footprint_2d"]))],
        "c": [r2(f["centroid_x"] - HX), r2(f["centroid_y"] - HY)],
        "g0": g0,
        "top13": r2(f["top_z"] - HZ),
        "height13": r2(bh),
        "features": {k: round(float(f[k]), 3) for k in [
            "footprint_area", "footprint_perimeter", "n_footprint_vertices",
            "aspect_ratio", "compactness", "rectangularity",
            "mbr_length", "mbr_width", "edge_length_ratio",
            "building_height", "orientation", "longest_edge_length"]
            if f.get(k) is not None},
        "vol_lod13": r2(f["vol_lod13"]) if f.get("vol_lod13") else None,
        "eval": {
            "predicted_type": e["predicted_type"],
            "pass1_type": e["pass1_type"],
            "gt_type": e["gt_type"],
            "ridge_err": round(e["ridge_height_abs_error"], 3),
            "vol_rel_err": round(e["volume_relative_error"], 4),
            # heights displayed relative to this hero's own ground
            "pred_ridge_z": r2(e["predicted_ridge_z"] - f["ground_z"]),
            "gt_ridge_z": r2(e["gt_ridge_z"] - f["ground_z"]),
            "gt_eave_z": r2(e["gt_eave_z"] - f["ground_z"]),
        },
        "ridge_ratio_pred": round((e["predicted_ridge_z"] - f["ground_z"]) / bh, 3),
        "ridge_ratio_gt": round((e["gt_ridge_z"] - f["ground_z"]) / bh, 3),
        "ridge_pts": ridge,
        "pred_mesh": pred_mesh,
        "gt_mesh": gt_mesh,
    }
    print(f"hero {typ:>6}: top13={heroes_out[typ]['top13']} g0={g0} "
          f"ridge={ridge if ridge else '-'}")

# ---------------------------------------------------------------- tile stats

tile_stats = {
    "tile": TILE,
    "n_buildings_tile": len(parser.get_buildings()),
    "n_paired": len(paired),
    "n_evaluated": ev["n_evaluated"],
    "tile_accuracy": round(ev["metrics"]["classification"]["accuracy"], 4),
    "n_context": len(context),
    "n_recon_context": len(recon),
}

def best_regressor(family):
    d = mlres["vertex_prediction"][family]
    name = min(d, key=lambda k: d[k]["mae"])
    return name, round(d[name]["mae"], 4)

gab_best, gab_mae = best_regressor("gabled")
hip_best, hip_mae = best_regressor("hipped")
ml_out = {
    "selected_features": mlres["feature_selection"]["selected_features"],
    "best_model": mlres["best_classifier"]["model"],
    "best_f1": round(mlres["best_classifier"]["f1"], 3),
    "classifiers": {k: round(v["f1"], 3)
                    for k, v in mlres["classifier_comparison"].items()},
    "gabled_regressor": gab_best,
    "gabled_regressor_mae": gab_mae,
    "hipped_regressor": hip_best,
    "hipped_regressor_mae": hip_mae,
    "regressors_gabled": {k: round(v["mae"], 4)
                          for k, v in mlres["vertex_prediction"]["gabled"].items()},
}

ANIM = {
    "stats": tile_stats,
    "ml": ml_out,
    "heroes": heroes_out,
    "context": context,
    "recon": recon,
}

out_path = os.path.join(OUT_DIR, "data.js")
with open(out_path, "w") as f:
    f.write("const ANIM = ")
    json.dump(ANIM, f, separators=(",", ":"))
    f.write(";\n")
size = os.path.getsize(out_path)
print(f"\nwrote {out_path}  ({size/1e6:.2f} MB)")
