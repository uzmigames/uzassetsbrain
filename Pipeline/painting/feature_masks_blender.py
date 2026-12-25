"""Bake 3D feature masks per texel on a low's 0-1 UV, one 16-bit grayscale PNG per mask (M_<name>.png), from a JSON spec
(paint_spec.py).

  blender -b --factory-startup --python Pipeline/painting/feature_masks_blender.py -- SPEC.json

Writes <out>/M_<name>.png, <out>/used.png (texels the UV covers) and <out>/mask-report.json (mesh extent in metres, low
and corner-UV sha256, per-mask type, mean and coverage on the used texels). A mask whose coverage is 0 or 1 is flagged
"empty" or "full": a keratin mask once selected nothing, unseen until the paint.
"""
import hashlib
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paint_spec import blender_scale, id_lookup, validate_masks  # noqa: E402

spec_path = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
spec = validate_masks(json.loads(spec_path.read_text(encoding="utf-8")))
base = spec_path.parent
out_dir = (base / spec["out"]).resolve()
out_dir.mkdir(parents=True, exist_ok=True)
res = int(spec.get("resolution", 4096))

bpy.ops.wm.open_mainfile(filepath=str((base / spec["low"]).resolve()))
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
low = next(o for o in meshes if o.name == spec["object"]) if "object" in spec else \
    next(o for o in meshes if o.name.endswith("_Low"))
for o in [o for o in bpy.data.objects if o is not low]:
    bpy.data.objects.remove(o, do_unlink=True)
if low.data.uv_layers.active is None:
    raise SystemExit(f"{low.name} has no UV")

# Retained geometry IDs (single-set lows): the low must be the exact mesh the id manifest describes, checked by the
# same signatures part_low_uv_blender.py --single-set saved, before any face is touched.
id_info = None
if any(m["type"] == "geometry_id" for m in spec["masks"]):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "retopology"))
    from single_set_contract import signatures  # noqa: E402
    man_path = (base / spec["id_manifest"]).resolve()
    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    sig = signatures(low.data)
    saved = manifest["saved_mesh"]
    for key in ("face_ids_sha256", "per_corner_uv_id_sha256"):
        if sig[key] != saved[key]:
            raise SystemExit(f"ID MANIFEST MISMATCH: {key} of {low.name} differs from {man_path.name}; "
                             "bake masks only on the low the manifest describes")
    id_info = {"id_manifest": str(man_path), "id_manifest_sha256": hashlib.sha256(man_path.read_bytes()).hexdigest(),
               "face_ids_sha256": sig["face_ids_sha256"], "per_corner_uv_id_sha256": sig["per_corner_uv_id_sha256"],
               "legend": {layer["name"]: layer["id"] for layer in manifest["layers"]}}

# Material slots as face attributes, read by "material" masks after the slots are replaced by the bake material.
slot_names = [m.name if m else "" for m in low.data.materials]
bm = bmesh.new()
bm.from_mesh(low.data)
if "materials" in spec:
    keep = {i for i, n in enumerate(slot_names) if n in spec["materials"]}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
bm.to_mesh(low.data)
bm.free()
for m in spec["masks"]:
    if m["type"] == "material":
        attr = low.data.attributes.new("mat_" + m["name"], "FLOAT", "FACE")
        idx = {i for i, n in enumerate(slot_names) if n in m["names"]}
        attr.data.foreach_set("value", [1.0 if p.material_index in idx else 0.0 for p in low.data.polygons])
    if m["type"] == "geometry_id":
        attr = low.data.attributes.new("mat_" + m["name"], "FLOAT", "FACE")
        ids = set(id_lookup(manifest, m["names"]))
        attr.data.foreach_set("value", [1.0 if int(v.value) in ids else 0.0
                                        for v in low.data.attributes["id_layer"].data])

mat = bpy.data.materials.new("FeatureMasks")
mat.use_nodes = True
nt = mat.node_tree
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL":
        nt.nodes.remove(n)
out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
N, L = nt.nodes.new, nt.links.new
geo = N("ShaderNodeNewGeometry")
sep = N("ShaderNodeSeparateXYZ")
L(geo.outputs["Position"], sep.inputs[0])


def ramp(src, a, b):
    m = N("ShaderNodeMapRange")
    m.clamp = True
    m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = a, b
    L(src, m.inputs["Value"])
    return m.outputs["Result"]


def math(op, a, b=None, clamp=True):
    m = N("ShaderNodeMath")
    m.operation, m.use_clamp = op, clamp
    L(a, m.inputs[0]) if not isinstance(a, float) else setattr(m.inputs[0], "default_value", a)
    if b is not None:
        L(b, m.inputs[1])
    return m.outputs[0]


def mapped(stretch):
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    L(geo.outputs["Position"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def build(m, done):
    t = m["type"]
    if t == "height_band":
        return ramp(sep.outputs[m["axis"].upper()], m["from"], m["to"])
    if t == "band":
        axis = sep.outputs[m["axis"].upper()]
        return math("MULTIPLY", ramp(axis, *m["lo"]), ramp(axis, *m["hi"]))
    if t == "noise":
        tex = N("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = blender_scale(m["size_cm"])
        tex.inputs["Detail"].default_value = m.get("detail", 4.0)
        L(mapped(m.get("stretch", (1, 1, 1))), tex.inputs["Vector"])
        return ramp(tex.outputs["Fac"], m["lo"], m["hi"])
    if t == "spots":
        v = N("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = blender_scale(m["size_cm"])
        L(geo.outputs["Position"], v.inputs["Vector"])
        return ramp(v.outputs["Distance"], m["radius"], m["radius"] * 0.35)
    if t == "cell_edges":
        v = N("ShaderNodeTexVoronoi")
        v.feature = "DISTANCE_TO_EDGE"
        v.inputs["Scale"].default_value = blender_scale(m["size_cm"])
        L(mapped(m.get("stretch", (1, 1, 1))), v.inputs["Vector"])
        return ramp(v.outputs["Distance"], *m["width"])
    if t in ("material", "geometry_id"):
        a = N("ShaderNodeAttribute")
        a.attribute_type, a.attribute_name = "GEOMETRY", "mat_" + m["name"]
        return a.outputs["Fac"]
    ops = {"multiply": "MULTIPLY", "max": "MAXIMUM", "min": "MINIMUM", "subtract": "SUBTRACT"}
    acc = done[m["inputs"][0]]
    for name in m["inputs"][1:]:
        acc = math(ops[m["op"]], acc, done[name])
    return acc


done = {}
for m in spec["masks"]:
    sock = build(m, done)
    done[m["name"]] = math("SUBTRACT", 1.0, sock) if m.get("invert") else sock

em = N("ShaderNodeEmission")
L(em.outputs["Emission"], out.inputs["Surface"])
tex = N("ShaderNodeTexImage")
nt.nodes.active = tex
low.data.materials.clear()
low.data.materials.append(mat)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 1
scene.view_settings.view_transform = "Standard"
scene.render.bake.margin = int(spec.get("margin", 16))
settings = scene.render.image_settings
settings.file_format, settings.color_mode, settings.color_depth = "PNG", "BW", "16"
bpy.context.view_layer.objects.active = low
low.select_set(True)



def bake(name):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    tex.image = img
    bpy.ops.object.bake(type="EMIT")
    px = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return img, px.reshape(-1, 4)[:, 0]


# Texels the UV actually covers (constant white, no margin), so coverage is measured on the surface and not on the
# atlas: Cycles fills alpha everywhere, so alpha cannot tell them apart.
em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
scene.render.bake.margin = 0
used_img, used_px = bake("used")
used = used_px > 0.5
used_img.save_render(str(out_dir / "used.png"), scene=scene)
scene.render.bake.margin = int(spec.get("margin", 16))
# Evidence that later steps (dye packing, reuse on another form) work on the same UV: hash of the corner UVs as baked.
uv = np.empty(len(low.data.loops) * 2, dtype=np.float32)
low.data.uv_layers.active.data.foreach_get("uv", uv)
low_file = (base / spec["low"]).resolve()
report = {"spec": str(spec_path), "low": str(low_file), "low_sha256": hashlib.sha256(low_file.read_bytes()).hexdigest(),
          "object": low.name, "uv_sha256": hashlib.sha256(uv.tobytes()).hexdigest(), "used_file": "used.png",
          "extent_m": [round(v, 4) for v in low.dimensions], "resolution": res, "masks": {}}
if id_info:
    report["geometry_ids"] = id_info
for m in spec["masks"]:
    if not m.get("export", True):
        continue
    L(done[m["name"]], em.inputs["Color"])
    img, px = bake("M_" + m["name"])
    vals = px[used]
    mean, cover = float(vals.mean()), float((vals > 0.5).mean())
    flag = "empty" if cover == 0.0 else "full" if cover == 1.0 else "ok"
    path = out_dir / f"M_{m['name']}.png"
    img.save_render(str(path), scene=scene)
    report["masks"][m["name"]] = {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                  "type": m["type"], "mean": round(mean, 4), "coverage": round(cover, 4), "flag": flag}
    print("MASK", m["name"], flag, round(cover, 4), flush=True)
report["used_texels"] = int(used.sum())
(out_dir / "mask-report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
print("MASKS_DONE", out_dir)
