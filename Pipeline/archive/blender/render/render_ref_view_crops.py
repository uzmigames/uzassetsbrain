"""Renders the open scene through the calibrated orthographic cameras of the reference views, cropping the piece's region,
under the ref_match standard. It is the render for the "same as the reference" gate (compare with board_ref_vs_render.py).
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "render-ref-view-crops-blender",
  "stages": ["render", "qa", "fit", "painting"],
  "status": "candidate",
  "runtime": "Blender 5.2 in the background; Cycles; Pipeline/render/blender_render_standard.py",
  "inputs": {
    "blend": "scene with the piece and its support (body/clothing) in world coordinates",
    "views": "one or more calibrated views JSON (place_by_reference_views.py format), one per piece; the file name gives the output prefix"
  },
  "outputs": {"png": "<OUT>/<prefix>_<view>.png, only the view's 'crop' region, at the reference resolution x --scale"},
  "effects": {"files": "writes only PNGs to --out; does not save the .blend", "shared_app": false},
  "usage": "blender -b SCENE.blend --python Pipeline/render/render_ref_view_crops.py -- --out DIR --views V19.json:19 V20.json:20 [--samples 24 --scale 1 --exclude ref_26]",
  "archetypes": [],
  "limits": ["The camera reproduces the calibration; perspective views (ref_26) are left out", "Low samples are enough for fit; for tone/painting use >= 64"]
}
CATALOG_JSON_END
"""
import argparse
import json
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, "Pipeline/render")
import blender_render_standard as std  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--views", nargs="+", required=True, help="file.json:prefix")
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--exclude", default="ref_26")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
excl = set(x for x in a.exclude.split(",") if x)
sc = bpy.context.scene
std.apply("Pipeline/render/Render-Comparison-Standard.json", sc, preset="ref_match")
sc.cycles.samples = a.samples
cam = bpy.data.objects.new("ref-view-cam", bpy.data.cameras.new("ref-view-cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
n = 0
for spec in a.views:
    path, prefix = spec.rsplit(":", 1) if ":" in spec[2:] else (spec, "")
    for v in json.load(open(path, encoding="utf-8")):
        if v.get("kind") != "ref" or v["name"] in excl:
            continue
        Wd, H, s = v["W"], v["H"], v["px_per_m"]
        right, d = Vector(v["right"]), Vector(v["dir"])
        cc = right * ((Wd / 2 - v["col0"]) / s) + Vector((0, 0, v["z0"] - (H / 2 - v["row0"]) / s + v.get("z_offset", 0.0)))
        sc.render.resolution_x, sc.render.resolution_y = int(Wd * a.scale), int(H * a.scale)
        cam.data.ortho_scale = max(Wd, H) / s
        cam.location = cc - d * 3
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        x0, y0, x1, y1 = v["crop"]
        sc.render.use_border = True
        sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = x0 / Wd, x1 / Wd
        sc.render.border_min_y, sc.render.border_max_y = 1 - y1 / H, 1 - y0 / H
        sc.render.filepath = f"{a.out}/{prefix + '_' if prefix else ''}{v['name']}.png"
        bpy.ops.render.render(write_still=True)
        n += 1
print("REF_VIEW_CROPS_DONE", n)
