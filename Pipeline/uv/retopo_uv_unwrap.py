"""UV of a low poly along the seams already marked, with validation measurements and checker views.

Usage: blender -b <piece>.blend --factory-startup --python retopo_uv_unwrap.py -- <low_object> <texture_px> [padding_px] [method]
- Unwraps (angle based) along the existing seams, packs with a margin and saves the file.
- Measures: occupancy, texel density (px/cm) at the given texture and the texture needed for 10.24 px/cm,
  per-face stretch (normalized area ratio), angular distortion, flipped faces and overlaps.
- Writes uv-layout.png and uv-checker-{front,back,side}.png to <piece folder>/Review/ and the "uv" section of report.json.
"""
import bpy, bmesh, json, math, sys
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
import numpy as np
from pathlib import Path


def update_report(section, data):
    """Writes/updates one section of the single report.json of the piece (folder of the .blend)."""
    p = Path(bpy.data.filepath).parent / 'report.json'
    r = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    r[section] = data
    p.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding='utf-8')
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
LOW, TEX = args[0], int(args[1])
REVIEW = Path(bpy.data.filepath).parent / 'Review'; REVIEW.mkdir(parents=True, exist_ok=True)
PAD = int(args[2]) if len(args) > 2 else 16
METHOD = args[3] if len(args) > 3 else 'MINIMUM_STRETCH'
TARGET_TD = 10.24  # px/cm, agreed in the log

low = bpy.data.objects[LOW]
vl = bpy.context.view_layer
for o in vl.objects:
    o.select_set(False)
vl.objects.active = low
low.select_set(True)
if not low.data.uv_layers:
    low.data.uv_layers.new(name='UVMap')

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, correct_aspect=True, margin=0.0)
if METHOD != 'ANGLE_BASED':
    bpy.ops.uv.unwrap(method=METHOD, fill_holes=True, correct_aspect=True, margin=0.0, no_flip=True, iterations=100)
bpy.ops.uv.average_islands_scale()

# Align every island to the fabric grain: 3D up becomes +V, so weave and vertical seams stay straight.
bm = bmesh.from_edit_mesh(low.data)
uvl = bm.loops.layers.uv.active
bm.faces.ensure_lookup_table()
parent = {f.index: f.index for f in bm.faces}
def root(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for e in bm.edges:
    if e.seam or len(e.link_faces) != 2:
        continue
    a, b = e.link_faces
    parent[root(a.index)] = root(b.index)
acc = {}
for f in bm.faces:
    for l in f.loops:
        d3 = l.link_loop_next.vert.co - l.vert.co
        if d3.length > 1e-6 and abs(d3.z) > 0.8 * d3.length:
            du = l.link_loop_next[uvl].uv - l[uvl].uv
            if d3.z < 0:
                du = -du
            acc.setdefault(root(f.index), Vector((0.0, 0.0)))
            acc[root(f.index)] += du
for f in bm.faces:
    r = root(f.index)
    if r not in acc or acc[r].length < 1e-9:
        continue
    ang = math.atan2(acc[r].y, acc[r].x)
    rot = math.pi / 2 - ang
    c, s_ = math.cos(rot), math.sin(rot)
    for l in f.loops:
        u, v = l[uvl].uv
        l[uvl].uv = (u * c - v * s_, u * s_ + v * c)
bmesh.update_edit_mesh(low.data)
bpy.ops.uv.pack_islands(rotate=True, rotate_method='CARDINAL', shape_method='CONCAVE', margin_method='FRACTION', margin=PAD / TEX)
bm = bmesh.from_edit_mesh(low.data)
uvl = bm.loops.layers.uv.active

# Overlaps: UV triangles of faces that share no mesh vertex must not intersect.
from mathutils.geometry import intersect_tri_tri_2d
bm.faces.ensure_lookup_table()
tris2d = []
for f in bm.faces:
    ls = f.loops
    for k in range(1, len(ls) - 1):
        tris2d.append((f.index, {v.index for v in f.verts}, ls[0][uvl].uv.copy(), ls[k][uvl].uv.copy(), ls[k + 1][uvl].uv.copy()))
G = 256
bins = {}
for t, (fi, vs, a, b, c) in enumerate(tris2d):
    xs, ys = (a.x, b.x, c.x), (a.y, b.y, c.y)
    for gx in range(int(min(xs) * G), int(max(xs) * G) + 1):
        for gy in range(int(min(ys) * G), int(max(ys) * G) + 1):
            bins.setdefault((gx, gy), []).append(t)
overlap = set()
checked = set()
for lst in bins.values():
    for x in range(len(lst)):
        for y in range(x + 1, len(lst)):
            p, q = lst[x], lst[y]
            if (p, q) in checked:
                continue
            checked.add((p, q))
            A, B = tris2d[p], tris2d[q]
            if A[0] == B[0] or A[1] & B[1]:
                continue
            if intersect_tri_tri_2d(A[2], A[3], A[4], B[2], B[3], B[4]):
                overlap.add(A[0]); overlap.add(B[0])
overlap_faces = len(overlap)

a3, auv, flipped, ang = [], [], 0, []
for f in bm.faces:
    a3.append(f.calc_area())
    uv = [l[uvl].uv.copy() for l in f.loops]
    s = 0.0
    for k in range(len(uv)):
        s += uv[k].x * uv[(k + 1) % len(uv)].y - uv[(k + 1) % len(uv)].x * uv[k].y
    auv.append(abs(s) / 2)
    flipped += s < 0
    for k, l in enumerate(f.loops):
        p0, p1, p2 = l.link_loop_prev.vert.co, l.vert.co, l.link_loop_next.vert.co
        q0, q1, q2 = uv[k - 1], uv[k], uv[(k + 1) % len(uv)]
        a = (p0 - p1).angle(p2 - p1, 0.0)
        b = Vector((q0 - q1).to_3d()).angle(Vector((q2 - q1).to_3d()), 0.0)
        ang.append(abs(a - b))
a3, auv = np.array(a3), np.array(auv)
occupancy = float(auv.sum())
td_px_cm = math.sqrt(occupancy / a3.sum()) * TEX / 100.0
ratio = (auv / np.maximum(a3, 1e-12)) / (occupancy / a3.sum())
bpy.ops.object.mode_set(mode='OBJECT')

# Island count from UV connectivity.
me = low.data
uvs = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get('uv', uvs)
key = {}
parent = list(range(len(me.polygons)))
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for p in me.polygons:
    for li in p.loop_indices:
        k = (me.loops[li].vertex_index, round(uvs[2 * li], 6), round(uvs[2 * li + 1], 6))
        if k in key:
            parent[find(p.index)] = find(key[k])
        else:
            key[k] = p.index
island_count = len({find(i) for i in range(len(me.polygons))})

report = {
    'object': LOW, 'method': METHOD, 'texture_px': TEX, 'padding_px': PAD, 'islands': island_count, 'islands_aligned_to_grain': True, 'pack_rotation': 'cardinal (90 deg) only',
    'uv_occupancy': round(occupancy, 4),
    'area_3d_m2': round(float(a3.sum()), 4),
    'texel_density_px_per_cm_at_texture': round(td_px_cm, 2),
    'texture_px_needed_for_10_24_px_cm': int(round(TEX * TARGET_TD / td_px_cm)),
    'area_ratio_p5_p50_p95': [round(float(np.percentile(ratio, q)), 3) for q in (5, 50, 95)],
    'faces_stretched_over_2x_or_under_half': int(((ratio > 2) | (ratio < 0.5)).sum()),
    'angle_distortion_mean_deg': round(math.degrees(float(np.mean(ang))), 2),
    'angle_distortion_p95_deg': round(math.degrees(float(np.percentile(ang, 95))), 2),
    'flipped_uv_faces': int(flipped),
    'overlapping_uv_faces': overlap_faces,
}

# Checker views (Workbench, texture colour) and UV layout.
img = bpy.data.images.get('Rev checker') or bpy.data.images.new('Rev checker', 1024, 1024)
img.generated_type = 'COLOR_GRID'
mat = bpy.data.materials.new('Rev checker')
mat.use_nodes = True
tex = mat.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = img
principled = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
mat.node_tree.links.new(tex.outputs['Color'], principled.inputs['Base Color'])
original_materials = list(low.data.materials)
low.data.materials.clear(); low.data.materials.append(mat)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'TEXTURE'
sc.render.resolution_x, sc.render.resolution_y = 1000, 1200
cam = bpy.data.objects.get('RevCam') or bpy.data.objects.new('RevCam', bpy.data.cameras.new('RevCam'))
if cam.name not in sc.collection.objects:
    sc.collection.objects.link(cam)
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1.75; sc.camera = cam
for o in sc.objects:
    if o.type == 'MESH':
        o.hide_render = o is not low and not o.name.startswith('00-Corpo')
T = Vector(low.matrix_world @ (sum((Vector(c) for c in low.bound_box), Vector()) / 8))
for name, d in (('front', (0, -7, 0)), ('back', (0, 7, 0)), ('side', (7, 0, 0)), ('side-other', (-7, 0, 0)), ('below', (0, -4, -5)), ('shoulder', (3, -4, 5))):
    cam.location = T + Vector(d)
    cam.rotation_euler = (T - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = str(REVIEW / f'uv-checker-{name}.png')
    bpy.ops.render.render(write_still=True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
try:
    bpy.ops.uv.export_layout(filepath=str(REVIEW / 'uv-layout.png'), size=(TEX, TEX), opacity=0.25, export_all=True)
    report['uv_layout_png'] = True
except Exception as ex:
    report['uv_layout_png'] = f'failed: {ex}'
bpy.ops.object.mode_set(mode='OBJECT')
low.data.materials.clear()
for original_material in original_materials:
    low.data.materials.append(original_material)
bpy.data.materials.remove(mat)
bpy.ops.wm.save_mainfile()
update_report('uv', report)
print('UV_OK', json.dumps(report))
