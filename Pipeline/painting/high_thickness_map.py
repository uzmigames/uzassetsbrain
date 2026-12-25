"""Per-vertex thickness of the exterior of a high: distance along -normal to the next surface hit (mm), saved as thick.npy beside OUT.blend and shown
as colours in it. A thin sheet (paper, cloth, a plate) is told from a thick body by it.

  blender -b HIGH.blend --python Pipeline/painting/high_thickness_map.py -- OUT.blend [OBJECT]      OBJECT: the first mesh by default"""
import bpy, bmesh, os, sys, numpy as np
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index("--") + 1:]; out = os.path.abspath(a[0])
o = bpy.data.objects[a[1]] if len(a) > 1 else next(q for q in bpy.context.scene.objects if q.type == "MESH"); me = o.data
bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world); bm.normal_update(); B = BVHTree.FromBMesh(bm)
t = np.full(len(bm.verts), 99.0)
for v in bm.verts:
    h = B.ray_cast(v.co - v.normal * 2e-5, -v.normal, 0.05)
    if h[0] is not None: t[v.index] = h[3] * 1000
bm.free(); np.save(os.path.join(os.path.dirname(out), "thick.npy"), t)
bands = [(0, 1.0, (0.9, 0.1, 0.1)), (1.0, 2.0, (0.95, 0.5, 0.1)), (2.0, 3.5, (0.9, 0.9, 0.2)), (3.5, 6.0, (0.2, 0.8, 0.4)), (6.0, 15.0, (0.2, 0.5, 0.9)), (15.0, 999, (0.15, 0.15, 0.55))]
cols = np.zeros((len(t), 4)); cols[:, 3] = 1
for a, b, c in bands: cols[(t >= a) & (t < b), :3] = c
ca = me.color_attributes.get("lab") or me.color_attributes.new("lab", "BYTE_COLOR", "POINT"); ca.data.foreach_set("color", cols.ravel().tolist()); me.color_attributes.active_color = ca
for p in bpy.data.objects:
    if p.type == "MESH" and p is not o: p.hide_render = True
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=out); print("THICK_DONE", np.percentile(t, [10, 50, 90]).round(1))
