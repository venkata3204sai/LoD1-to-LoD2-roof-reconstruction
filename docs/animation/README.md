# Interactive 3D pipeline animation

A self-contained, browser-based 3D walkthrough of the LOD1.3 → LOD2.2
pipeline, told through **three real buildings — one per roof type** — in the
held-out test tile **9-560-628**:

- **flat** — `NL.IMBAG.Pand.0307100000328285` (volume error 0.0%)
- **gabled** — `NL.IMBAG.Pand.0307100000379369` (ridge height error 0.1 cm)
- **hipped** — `NL.IMBAG.Pand.0307100000378265` (ridge height error 21.6 cm,
  the rarest class, correctly classified)

Eight stages follow the thesis pipeline, run on all three buildings
**simultaneously**: the LOD1.3 tile (with a roof-type color legend) → the
three buildings fly out of the map onto a lineup (flat left, gabled middle,
hipped right) → feature extraction ×3 → roof-type classification ×3 (a trio
of candidate shapes hovers over each building) → ridge placement (none /
full-length / inset) → deterministic construction (all roofs fly in and dock
at once) → LiDAR ground-truth comparison ×3 → the three buildings return to
their streets as the whole neighborhood is reconstructed, every roof tinted
by its predicted type.

Every number and every mesh shown is a real pipeline result — extracted
from `data/`, `output/`, and `output/ml_results_revised.json`, never
hand-typed.

## Viewing

Open [index.html](index.html) in any browser (double-click works — no build,
no dependencies, no network requests), or serve the repo with GitHub Pages
and share the URL: enable Pages for the `main` branch with the `/docs`
folder, and the animation lives at `/animation/`.

Controls: auto-plays through the stages; click a stage chip to jump,
space to pause. Drag to orbit, right-drag (or shift-drag) to pan, scroll to
zoom — the scene is fully 3D at all times. The **Building layers** card
toggles the featured building's footprint, walls, and roof independently,
and the pill at the bottom maps each roof color to its type.

## Files

- `index.html` — the whole application (inline WebGL renderer, no libraries,
  procedural soil-and-grass ground)
- `data.js` — baked geometry + results for the featured neighborhood
  (1,182 real LOD1.3 buildings, 362 reconstructed LOD2.2 roofs)
- `extract_animation_data.py` — regenerates `data.js` from the repo's
  `data/` and `output/` folders (read-only; edit `TILE` / `HEROES` at the
  top to feature different buildings)
