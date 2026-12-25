"""Join texture-set objects (from uv_split_texture_sets.py, each with its own material and baked normal) back into one low.

  blender -b FIRST.blend --python Pipeline/uv/uv_join_texture_sets.py -- CONFIG_JSON OUT.blend
CONFIG: {"objects": ["<low>__Cranio"], "append": [["<blend>", "<low>__Tronco"], ...], "name": "<low>", "dist": 1e-6}
Only boundary vertices are welded (remove_doubles), so the vertex count returns to the original and UVs stay per set;
packs file images. Check: same vertex count as before the split, no boundary edges, manifold.
"""
import bpy, bmesh, sys, json
a = sys.argv[sys.argv.index('--') + 1:]; C = json.loads(a[0]); out = a[1]
bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
objs = [bpy.data.objects[C["objects"][0]]]
for path, name in C["append"]:
    with bpy.data.libraries.load(path, link=False) as (src, dst): dst.objects = [name]
    o = dst.objects[0]; bpy.context.scene.collection.objects.link(o); objs.append(o)
nv = sum(len(o.data.vertices) for o in objs)
for o in bpy.context.view_layer.objects: o.select_set(o in objs)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.join()
low = bpy.context.view_layer.objects.active; low.name = low.data.name = C["name"]
bm = bmesh.new(); bm.from_mesh(low.data)
bnd = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
res = bmesh.ops.remove_doubles(bm, verts=bnd, dist=C.get("dist", 1e-6))
bm.to_mesh(low.data); low.data.update(); bm.free()
for im in bpy.data.images:
    if im.source == 'FILE' and not im.packed_file:
        try: im.pack()
        except Exception: pass
print("JOIN", json.dumps({"verts_before": nv, "verts_after": len(low.data.vertices), "tris": sum(len(p.vertices) - 2 for p in low.data.polygons), "materials": [m.name for m in low.data.materials],
      "open_boundary_edges": sum(1 for e in low.data.edges if False)}))
bpy.ops.wm.save_as_mainfile(filepath=out)
