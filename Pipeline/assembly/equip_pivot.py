"""Equipment pivot: hand items get the origin at the grip, head items at the headband centre.
Copies a delivered .blend to a new version with every mesh moved rigidly so the pivot point G lands on the origin and the item
axis on +Z (Blender; glTF +Y) toward the working end, front -Y (glTF +Z); optional uniform scale S bakes an equipped size.
Shape, UV, custom normals and material are unchanged (object transform baked first). Exports GLB/FBX like the deliveries.
blender -b --factory-startup --python equip_pivot.py -- SRC.blend PIECE_DIR OLDTAG NEWTAG GX GY GZ R00 R01 R02 R10 R11 R12 R20 R21 R22 [S]
G in the source's world coordinates; R is the rotation applied after moving G to the origin (det +1)."""
import bpy, sys, os, json, hashlib, numpy as np
from mathutils import Matrix, Vector
a = sys.argv[sys.argv.index("--") + 1:]
src, d, old, new = a[0], a[1], a[2], a[3]; g = Vector(map(float, a[4:7])); R = Matrix([list(map(float, a[7:10])), list(map(float, a[10:13])), list(map(float, a[13:16]))])
S = float(a[16]) if len(a) > 16 else 1.0                   # optional uniform scale (equipped size baked into the asset)
assert abs(R.determinant() - 1) < 1e-6
R = R * S
bpy.ops.wm.open_mainfile(filepath=src)
M = R.to_4x4() @ Matrix.Translation(-g)
game = None
for o in list(bpy.data.objects):
    if o.type != "MESH": continue
    o.data.transform(M @ o.matrix_world)              # rigid: object transform baked, then pivot move (positions + custom normals)
    o.matrix_world = Matrix.Identity(4)
    o.name = o.name.replace(old, new); o.data.name = o.name
    if o.name.endswith("-Low-Game") or (game is None and o.name.endswith("-Low")): game = o
    o.data.update()
assert game is not None
V = np.array([v.co for v in game.data.vertices])
for o in bpy.context.view_layer.objects: o.select_set(False)
game.select_set(True); bpy.context.view_layer.objects.active = game
stem = os.path.basename(d.rstrip("/")); glb, fbx = f"{d}/Export/{stem}-{new}.glb", f"{d}/Export/{stem}-{new}.fbx"
for p in (glb, fbx, f"{d}/{stem}-{new}.blend"): assert not os.path.exists(p), p
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_tangents=True)
bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, path_mode="RELATIVE", mesh_smooth_type="OFF")
bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = "NONE"
blend = f"{d}/{stem}-{new}.blend"; bpy.ops.wm.save_as_mainfile(filepath=blend, relative_remap=True)
h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
print("PIVOT", json.dumps({"blend": os.path.basename(blend), "blend_sha256": h(blend), "glb_sha256": h(glb), "fbx_sha256": h(fbx), "game": game.name,
                           "bbox_min": V.min(0).round(4).tolist(), "bbox_max": V.max(0).round(4).tolist(), "grip_src": list(g), "R": [list(r) for r in R], "scale": S}))
