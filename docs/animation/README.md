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

## Recording a video

Open [index.html?record=1](index.html?record=1) and press **Record the take**.
The page captures itself — the browser's own compositor encodes the tab, so
no desktop screen recorder is involved and the window manager cannot drop
frames — while the animation runs on a *fixed* timestep: a frame the GPU
misses stretches the take by one frame instead of showing a jump. It starts
at stage 1, stops itself after the finale, downloads an MP4 (WebM where MP4
recording is unavailable), and reports the measured frame rate, the number of
dropped frames and the playback speed so a bad take is obvious.

Choose **this tab** in the share picker, then leave the machine alone until it
finishes. Query parameters: `fps` (default 60), `dpr` (render scale — `dpr=1`
if frames drop), `pad` / `lead` (seconds held on the last / first frame),
`chrome=full` (keep the transport buttons on screen; they are hidden by
default since they do nothing in a video).

To use an ordinary screen recorder instead, open
[index.html?smooth=1](index.html?smooth=1): that plays the animation normally
but on the same fixed timestep, so the motion cannot jump no matter what the
recorder is doing. It hides the transport buttons too. If the result looks
slower than 102 s, the machine could not hold 60 fps — use `?smooth=1&fps=30`.

## Files

- `index.html` — the whole application (inline WebGL renderer, no libraries,
  procedural soil-and-grass ground)
- `data.js` — baked geometry + results for the featured neighborhood
  (1,182 real LOD1.3 buildings, 362 reconstructed LOD2.2 roofs)
- `extract_animation_data.py` — regenerates `data.js` from the repo's
  `data/` and `output/` folders (read-only; edit `TILE` / `HEROES` at the
  top to feature different buildings)
