"""Low base + baked normal versus high: paired renders and numbers for the fidelity gate (AGENTS.md).

  blender -b BAKED.blend --python Pipeline/render/render_fidelity_pairs.py -- --high HIGH --low LOW
      --out-dir DIR --tmp-dir _tmp/fid --prefix NAME [--views front,back,left,right,quarter,top,bottom,game] [--closes CLOSES.json]
      [--resolution 600] [--samples 128] [--normal-image NAME] [--json OUT.json]

Applies Render-Comparison-Standard.json (blender_render_standard.apply: the ref_match light, Standard view, Cycles,
fixed exposure), then renders every view three times with the same orthographic camera: the high, the low with the
baked normal (Normal Map node, tangent space, the low's active UV) and the low without it. All three use the same
neutral grey Principled material (linear 0.18, roughness 0.5); the objects' own materials are restored at the end
and nothing is saved. Resolution/samples override only noise and size, never light or colour; the values used go
to the JSON. The normal image is the one bake_normal_pair.py packed (name ending in "high normal OpenGL"), or
--normal-image.

Views: unit directions from the object toward the camera; left/right are world -X/+X. "game" frames the piece at
roughly the size of a 1.80 m character filling the image (ortho 1.9 m), downscaled detail as seen in play.
CLOSES.json: [{"name": "buckle", "dir": [x, y, z], "target": [x, y, z], "ortho": 0.06}, ...] in world metres.

Writes DIR/NAME-Fidelity-Views.png and DIR/NAME-Fidelity-Closes.png (rows = views; columns high | low+normal |
low without normal) and, per view, numbers between high and low+normal: mean absolute difference over the union of
both silhouettes (0-255 sRGB), its p95, the same MAE inside both silhouettes only (shading), and silhouette IoU. The
silhouettes come from extra flat Workbench renders with a transparent film (the grey material can match the grey
backdrop, so colour thresholds are not used). The numbers support the review; they do not replace
looking at the boards, and a pass is a reviewer decision recorded in report.json -> low_high_fidelity.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blender_render_standard as standard  # noqa: E402

VIEWS = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0),
         "quarter": (0.62, -0.62, 0.35), "quarter_back": (-0.62, 0.62, 0.35), "top": (0.15, -0.25, 1),
         "bottom": (0.15, -0.25, -1), "game": (0.45, -0.85, 0.2)}


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--high", required=True)
    p.add_argument("--low", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--prefix", required=True)
    p.add_argument("--views", default="front,back,left,right,quarter,top,bottom,game")
    p.add_argument("--closes")
    p.add_argument("--resolution", type=int, default=600)
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--normal-image")
    p.add_argument("--config", default=str(HERE / "Render-Comparison-Standard.json"))
    p.add_argument("--tmp-dir", required=True, help="single renders go here (_tmp/fid), boards to --out-dir")
    p.add_argument("--json")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def grey(name, normal_image=None, uv_name=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.18, 0.18, 0.18, 1)
    bsdf.inputs["Roughness"].default_value = 0.5
    bsdf.inputs["Metallic"].default_value = 0.0
    if normal_image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = normal_image
        tex.interpolation = "Linear"
        normal_image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.space = "TANGENT"
        nm.uv_map = uv_name
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def world_points(o):
    co = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", co)
    M = np.array(o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def load_rgb(path):
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = "Non-Color"   # keep the stored sRGB-encoded values (16-bit PNGs load as linear float)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
    bpy.data.images.remove(img)
    return np.clip(px * 255.0, 0, 255)


def main():
    a = arguments()
    sc = bpy.context.scene
    high, low = bpy.data.objects[a.high], bpy.data.objects[a.low]
    if a.normal_image:
        nimg = bpy.data.images[a.normal_image]
    else:
        cands = [i for i in bpy.data.images if i.name.startswith(low.name) and i.name.endswith("high normal OpenGL")]
        if len(cands) != 1:
            raise SystemExit(f"normal image not unique for {low.name}: {[i.name for i in cands]}")
        nimg = cands[0]
    uv_name = low.data.uv_layers.active.name
    evidence = standard.apply(a.config)
    sc.render.resolution_x = sc.render.resolution_y = a.resolution
    sc.cycles.samples = a.samples
    m_high, m_ln, m_l = grey("FID high"), grey("FID low+normal", nimg, uv_name), grey("FID low")
    saved = {o.name: [s.material for s in o.material_slots] for o in (high, low)}
    hidden = {o.name: o.hide_render for o in sc.objects}
    for o in sc.objects:
        o.hide_render = True

    def set_mat(o, m):
        if not o.material_slots:
            o.data.materials.append(m)
        for s in o.material_slots:
            s.link = "OBJECT"
            s.material = m

    P = world_points(high)
    c = Vector(((P.min(0) + P.max(0)) / 2).tolist())
    size = float(np.linalg.norm(P.max(0) - P.min(0)))
    cam = bpy.data.objects.new("FID cam", bpy.data.cameras.new("FID cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_start, cam.data.clip_end = 0.01, 20
    tmp = Path(a.tmp_dir)
    tmp.mkdir(parents=True, exist_ok=True)
    jobs = []
    for v in [x for x in a.views.split(",") if x]:
        jobs.append(("views", v, Vector(VIEWS[v]).normalized(), c, 1.9 if v == "game" else size * 0.95))
    if a.closes:
        for cl in json.loads(Path(a.closes).read_text(encoding="utf-8")):
            jobs.append(("closes", cl["name"], Vector(cl["dir"]).normalized(), Vector(cl["target"]), cl["ortho"]))
    def silhouette(obj, tag):
        """Exact coverage mask from a flat Workbench render (the grey object can match the grey backdrop)."""
        state = (sc.render.engine, sc.display.shading.light, sc.display.shading.color_type,
                 tuple(sc.display.shading.single_color), sc.display.shading.show_cavity, sc.render.film_transparent)
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.display.shading.light = "FLAT"
        sc.display.shading.color_type = "SINGLE"
        sc.display.shading.single_color = (1, 1, 1)
        sc.display.shading.show_cavity = False
        sc.render.film_transparent = True
        obj.hide_render = False
        sc.render.filepath = str(tmp / f"{tag}_mask.png")
        bpy.ops.render.render(write_still=True)
        obj.hide_render = True
        img = bpy.data.images.load(sc.render.filepath)
        w, h = img.size
        alpha = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, 3]
        bpy.data.images.remove(img)
        (sc.render.engine, sc.display.shading.light, sc.display.shading.color_type, single,
         sc.display.shading.show_cavity, sc.render.film_transparent) = state
        sc.display.shading.single_color = single
        return alpha > 0.5

    results, rows = {}, {"views": [], "closes": []}
    for group, name, d, target, ortho in jobs:
        cam.data.ortho_scale = ortho
        cam.location = target + d * 3.0
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        shots = []
        for tag, obj, mat in (("H", high, m_high), ("LN", low, m_ln), ("L", low, m_l)):
            obj.hide_render = False
            set_mat(obj, mat)
            sc.render.filepath = str(tmp / f"{name}_{tag}.png")
            bpy.ops.render.render(write_still=True)
            obj.hide_render = True
            shots.append(load_rgb(sc.render.filepath))
        mh, ml = silhouette(high, f"{name}_H"), silhouette(low, f"{name}_L")
        union = mh | ml
        diff = np.abs(shots[0] - shots[1]).mean(2)[union]
        inside = np.abs(shots[0] - shots[1]).mean(2)[mh & ml]
        results[name] = {"group": group, "mae_255": round(float(diff.mean()), 2) if diff.size else 0.0,
                         "mae_inside_both_255": round(float(inside.mean()), 2) if inside.size else 0.0,
                         "silhouette_high_only_px": int((mh & ~ml).sum()), "silhouette_low_only_px": int((ml & ~mh).sum()),
                         "p95_255": round(float(np.percentile(diff, 95)), 1) if diff.size else 0.0,
                         "silhouette_iou": round(float((mh & ml).sum() / max(union.sum(), 1)), 4),
                         "camera": {"dir": list(d), "target": list(target), "ortho_m": ortho}}
        rows[group].append((name, shots))
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    boards = {}
    for group, label in (("views", "Views"), ("closes", "Closes")):
        if not rows[group]:
            continue
        r = a.resolution
        board = np.zeros((r * len(rows[group]), r * 3, 3), np.float32)
        for i, (_, shots) in enumerate(rows[group]):
            for j, s in enumerate(shots):
                board[i * r:(i + 1) * r, j * r:(j + 1) * r] = s
        img = bpy.data.images.new(f"board {group}", r * 3, r * len(rows[group]), alpha=False)
        rgba = np.concatenate([board[::-1] / 255.0, np.ones(board.shape[:2] + (1,), np.float32)], axis=2)
        img.pixels.foreach_set(rgba.ravel())
        path = out / f"{a.prefix}-Fidelity-{label}.png"
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        boards[group] = {"file": str(path), "rows": [n for n, _ in rows[group]], "columns": ["high", "low+normal", "low"]}
    for o in (high, low):
        for s, m in zip(o.material_slots, saved[o.name]):
            s.material = m
            s.link = "DATA"
    for o in sc.objects:
        if o.name in hidden:
            o.hide_render = hidden[o.name]
    summary = {"high": high.name, "low": low.name, "normal_image": nimg.name, "uv_map": uv_name,
               "preset": evidence.get("preset_label"), "environment": Path(evidence["environment"]["path"]).name,
               "resolution": a.resolution, "samples": a.samples, "material": "Principled grey linear 0.18, roughness 0.5",
               "boards": boards, "per_view": results, "renders_tmp": str(tmp)}
    if a.json:
        Path(a.json).write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("FIDELITY_PAIRS", json.dumps({k: (v["mae_255"], v["p95_255"], v["mae_inside_both_255"], v["silhouette_iou"]) for k, v in results.items()}))


if __name__ == "__main__":
    main()
