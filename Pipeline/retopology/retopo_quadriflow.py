"""QuadriFlow base for retopo: voxel remesh of a copy of the high, cleanup and Blender's QuadriFlow.

Usage: blender -b <piece>.blend --factory-startup --python retopo_quadriflow.py -- <high_object> <voxel_m> <target_faces>
The original high is not changed. Writes <high_object>-QF-<faces> to the Low collection and the "quadriflow" section of report.json.
Gotcha: Blender's QuadriFlow (object_remesh.cc) rejects edges < 0.1 mm, as well as edges with more than two
faces, loose edges and inconsistent normals; the voxel remesh produces hundreds of short edges, collapsed here.
On thin shells (cloth), the result alternates between the inner and outer faces: prefer retopo_radial_grid.py.
"""
import bpy, bmesh, json, sys, time
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
from pathlib import Path


def update_report(section, data):
    """Writes/updates one section of the piece's single report.json (the .blend's folder)."""
    p = Path(bpy.data.filepath).parent / 'report.json'
    r = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    r[section] = data
    p.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding='utf-8')

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
high = bpy.data.objects[args[0]]
VOXEL = float(args[1]) if len(args) > 1 else 0.006
TARGET = int(args[2]) if len(args) > 2 else 5500
t0 = time.time()

name = f'{high.name}-QF-{TARGET}'
if name in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
proxy = bpy.data.objects.new(name, high.data.copy())
bpy.context.scene.collection.children['Low'].objects.link(proxy)

mod = proxy.modifiers.new('voxel', 'REMESH')
mod.mode = 'VOXEL'
mod.voxel_size = VOXEL
mod.adaptivity = 0.0
mod.use_smooth_shade = False
with bpy.context.temp_override(object=proxy, active_object=proxy, selected_objects=[proxy]):
    bpy.ops.object.modifier_apply(modifier=mod.name)
voxel_faces = len(proxy.data.polygons)

# QuadriFlow needs a manifold mesh with consistent normals: drop non-manifold
# (bow-tie) vertices left by thin areas, tiny islands, then recalc normals.
bm = bmesh.new(); bm.from_mesh(proxy.data)
cleanup = {'nonmanifold_verts_removed': 0}
for _ in range(5):
    bad = [v for v in bm.verts if not v.is_manifold]
    if not bad:
        break
    cleanup['nonmanifold_verts_removed'] += len(bad)
    bmesh.ops.delete(bm, geom=bad, context='VERTS')
# Blender's QuadriFlow check also rejects edges shorter than 0.1 mm.
before = len(bm.verts)
def short(e):
    a, b = e.verts[0].co, e.verts[1].co
    return all(abs(x - y) <= 1e-4 for x, y in zip(a, b))

# Make the mesh pass Blender's QuadriFlow check (object_remesh.cc): no edge with
# more than two faces, no wire edges, no zero-length edges. Boundaries are allowed.
cleanup['short_edges_collapsed'] = 0
cleanup['bad_faces_removed'] = 0
for _ in range(6):
    s_edges = [e for e in bm.edges if short(e)]
    if s_edges:
        cleanup['short_edges_collapsed'] += len(s_edges)
        bmesh.ops.collapse(bm, edges=s_edges, uvs=False)
    bad_faces = {f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces}
    if bad_faces:
        cleanup['bad_faces_removed'] += len(bad_faces)
        bmesh.ops.delete(bm, geom=list(bad_faces), context='FACES')
    wires = [e for e in bm.edges if not e.link_faces]
    if wires:
        bmesh.ops.delete(bm, geom=wires, context='EDGES')
    loose = [v for v in bm.verts if not v.link_edges]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    if not s_edges and not bad_faces and not wires:
        break
cleanup['short_edges_left'] = sum(1 for e in bm.edges if short(e))
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(proxy.data); bm.free(); proxy.data.update()
t1 = time.time()

# QuadriFlow reads the view layer's active object, not only the context override.
vl = bpy.context.view_layer
for o in vl.objects:
    o.select_set(False)
vl.objects.active = proxy
proxy.select_set(True)
with bpy.context.temp_override(object=proxy, active_object=proxy, selected_objects=[proxy], selected_editable_objects=[proxy]):
    res = bpy.ops.object.quadriflow_remesh(target_faces=TARGET, use_mesh_symmetry=False, use_preserve_sharp=False,
                                           use_preserve_boundary=False, smooth_normals=False, mode='FACES', seed=0)
t2 = time.time()

bm = bmesh.new(); bm.from_mesh(proxy.data)
quads = sum(1 for f in bm.faces if len(f.verts) == 4)
valence = [len(v.link_edges) for v in bm.verts]
nonman = sum(1 for e in bm.edges if not e.is_manifold)
boundary = sum(1 for e in bm.edges if e.is_boundary)
tris = sum(len(f.verts) - 2 for f in bm.faces)
bm.free()
report = {
    'object': name, 'voxel_m': VOXEL, 'voxel_faces': voxel_faces, 'cleanup': cleanup, 'quadriflow_result': list(res),
    'faces': len(proxy.data.polygons), 'quads': quads, 'tris_after_triangulation': tris,
    'verts': len(proxy.data.vertices), 'valence4_ratio': round(sum(1 for v in valence if v == 4) / max(1, len(valence)), 3),
    'non_manifold_edges': nonman, 'boundary_edges': boundary,
    'seconds': {'voxel': round(t1 - t0, 1), 'quadriflow': round(t2 - t1, 1)},
}
update_report('quadriflow', report)
bpy.ops.wm.save_mainfile()
print('QF_OK', json.dumps(report))
