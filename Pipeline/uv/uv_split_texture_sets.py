"""Split a low into texture-set objects by UV island (whole islands, no new seams), one material per set.

  blender -b PIECE.blend --python Pipeline/uv/uv_split_texture_sets.py -- CONFIG_JSON OUT.blend
CONFIG: {"low": "00-Corpo-Low", "sets": [{"name": "Cranio", "rules": [{"zmin": 1.555, "absx_max": 0.11}]}, ...,
         {"name": "Tronco", "rules": []}]}   (an island goes to the first set whose any rule matches its 3D centroid;
         a set with no rules is the fallback). Rule keys: zmin, zmax, xmin, xmax (signed x), absx_min, absx_max.
Writes objects "<low>__<set>" (single material "<low>-<set>") and removes the original low from OUT.
Then, per object: normalize_uv_islands.py -> uv_fold_repair_pack.py --mode pack -> validate_uv_mesh.py (each set in its
own 0-1 tile at its own resolution), bake_normal_pair.py per object, garment_blender_io extract/fields + material masks per
object, and uv_join_texture_sets.py to rebuild one low with one material (texture set) per set.
Why: one 4K for the whole skeleton gave the skull 19 px/cm and a blurry close-up; three sets
(skull, trunk, limbs) gave 80 / 33 / 34 px/cm with the same islands and geometry (no new seams).
"""
import bpy, bmesh, sys, json
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]; C = json.loads(a[0]); out = a[1]
bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
low = bpy.data.objects[C["low"]]; me = low.data
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); uv = bm.loops.layers.uv.active
parent = list(range(len(bm.faces)))
def find(i):
    while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
    return i
for e in bm.edges:
    lf = e.link_loops
    if len(lf) != 2: continue
    l1, l2 = lf[0], lf[1]
    # same UV on both ends -> same island
    a1, b1 = l1[uv].uv, l1.link_loop_next[uv].uv
    a2, b2 = l2.link_loop_next[uv].uv, l2[uv].uv
    if (a1 - a2).length < 1e-6 and (b1 - b2).length < 1e-6:
        r1, r2 = find(l1.face.index), find(l2.face.index)
        if r1 != r2: parent[r1] = r2
M = low.matrix_world
isl = {}
for f in bm.faces:
    r = find(f.index); c = M @ f.calc_center_median(); A = f.calc_area()
    d = isl.setdefault(r, [np.zeros(3), 0.0, []]); d[0] += np.array(c) * A; d[1] += A; d[2].append(f.index)
def match(rule, c):
    x, y, z = c
    if "zmin" in rule and z < rule["zmin"]: return False
    if "zmax" in rule and z > rule["zmax"]: return False
    if "xmin" in rule and x < rule["xmin"]: return False
    if "xmax" in rule and x > rule["xmax"]: return False
    if "absx_min" in rule and abs(x) < rule["absx_min"]: return False
    if "absx_max" in rule and abs(x) > rule["absx_max"]: return False
    return True
face_set = np.zeros(len(bm.faces), int); stats = {s["name"]: [0, 0.0] for s in C["sets"]}
fallback = next(i for i, s in enumerate(C["sets"]) if not s["rules"])
for r, (cs, A, faces) in isl.items():
    c = cs / max(A, 1e-12); k = fallback
    for i, s in enumerate(C["sets"]):
        if s["rules"] and any(match(rr, c) for rr in s["rules"]): k = i; break
    face_set[faces] = k; stats[C["sets"][k]["name"]][0] += 1; stats[C["sets"][k]["name"]][1] += A
bm.free()
mats = []
for s in C["sets"]:
    m = bpy.data.materials.get(C["low"] + "-" + s["name"]) or bpy.data.materials.new(C["low"] + "-" + s["name"]); mats.append(m)
me.materials.clear()
for m in mats: me.materials.append(m)
me.polygons.foreach_set("material_index", face_set.astype(np.int32)); me.update()
for o in bpy.context.view_layer.objects: o.select_set(o == low)
bpy.context.view_layer.objects.active = low
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
parts = [o for o in bpy.context.selected_objects]
names = []
for o in parts:
    used = sorted({p.material_index for p in o.data.polygons})
    m = o.data.materials[used[0]]
    k = [mm.name for mm in mats].index(m.name)                          # separate() may drop unused slots: name by material
    o.data.materials.clear(); o.data.materials.append(m)
    for p in o.data.polygons: p.material_index = 0
    o.name = o.data.name = C["low"] + "__" + C["sets"][k]["name"]; names.append(o.name)
print("SPLIT", json.dumps({"islands_and_area_cm2": {k: [v[0], round(v[1] * 1e4, 1)] for k, v in stats.items()}, "objects": names}))
bpy.ops.wm.save_as_mainfile(filepath=out)
