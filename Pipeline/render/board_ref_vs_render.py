"""Builds the gate board: reference on top, render of the same view below, side by side per view, and measures the tone
(L p10/p50/p90) and the saturation in the area where the piece exists in both images.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "render-board-ref-vs-render",
  "stages": ["qa", "painting", "fit"],
  "status": "candidate",
  "runtime": "System Python 3; numpy, Pillow",
  "inputs": {
    "views": "calibrated views JSON + prefix used in render_ref_view_crops.py",
    "renders": "folder with <prefix>_<view>.png",
    "refdir": "reference images (ref_<Name> -> <ref-prefix><Name>.png)",
    "masks": "optional: folder with mask_<view>.npy (place_by_reference_views.py masks) to measure the tone"
  },
  "outputs": {"png": "board at --out", "stdout": "tone and saturation per view when --masks is given"},
  "effects": {"files": "writes only the --out PNG", "shared_app": false},
  "usage": "python Pipeline/render/board_ref_vs_render.py --views V19.json:19 --renders DIR --refdir 'Creatures/.../Model' --out board.png [--masks M19] [--height 380]",
  "archetypes": [],
  "limits": ["Measured tone is a diagnostic in the render's sRGB space, not a physical target across materials", "Background inside the mask inflates p90 when the silhouettes differ: only pixels of the piece in both images are counted"]
}
CATALOG_JSON_END
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--views", nargs="+", required=True)
ap.add_argument("--renders", required=True)
ap.add_argument("--refdir", required=True)
ap.add_argument("--ref-prefix", default="")
ap.add_argument("--masks", nargs="*", default=[])
ap.add_argument("--exclude", default="ref_26")
ap.add_argument("--height", type=int, default=380)
ap.add_argument("--out", required=True)
a = ap.parse_args()
excl = set(x for x in a.exclude.split(",") if x)
cols = []
for k, spec in enumerate(a.views):
    path, prefix = spec.rsplit(":", 1) if ":" in spec[2:] else (spec, "")
    mdir = Path(a.masks[k]) if k < len(a.masks) else None
    for v in json.load(open(path, encoding="utf-8")):
        if v.get("kind") != "ref" or v["name"] in excl:
            continue
        ref = Image.open(v.get("image") or Path(a.refdir) / f"{a.ref_prefix}{v['name'][4:]}.png").convert("RGB").crop(tuple(v["crop"]))
        ren = Image.open(Path(a.renders) / f"{prefix + '_' if prefix else ''}{v['name']}.png").convert("RGB")
        if mdir is not None and (mdir / f"mask_{v['name']}.npy").exists():
            m = np.load(mdir / f"mask_{v['name']}.npy")
            R, O = np.asarray(ref, float), np.asarray(ren.resize(ref.size), float)
            mx, mn = O.max(2), O.min(2)
            ours = (np.abs(O - O[2, 2]).sum(2) >= 18) & ((mx - mn) / np.maximum(mx, 1) < 0.3) & (O.mean(2) < 170)
            both = m & ours
            if both.sum() > 50:
                def st(x):
                    L = x.mean(1)
                    S = (x.max(1) - x.min(1)) / np.maximum(x.max(1), 1)
                    return np.percentile(L, [10, 50, 90]).round(0).tolist(), round(float(np.median(S)), 2)
                print("TOM", prefix, v["name"], "ref", st(R[both]), "render", st(O[both]), "px", int(both.sum()))
        w = int(ref.width * a.height / ref.height)
        cols.append((ref.resize((w, a.height)), ren.resize((w, a.height))))
W = sum(c[0].width + 6 for c in cols)
board = Image.new("RGB", (W, 2 * a.height + 8), (255, 255, 255))
x = 0
for r, o in cols:
    board.paste(r, (x, 0))
    board.paste(o, (x, a.height + 8))
    x += r.width + 6
board.save(a.out)
print("BOARD", a.out, len(cols), "views")
