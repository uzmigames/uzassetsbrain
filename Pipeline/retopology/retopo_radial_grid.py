"""Retopo of clothing around the body: a grid of rings projected onto the outer surface of the high.

Why: QuadriFlow fails on thin cloth shells — the quads alternate between the inner and outer
faces and the lapels break up (see 18-Tunica/Review/quadriflow-rejected-*). Here each grid node
(ring at z x angle around one axis per ring) gets the first outer hit of a horizontal ray
coming from outside. Openings (V, slits, armholes, above the shoulders) get no hit and become open boundaries;
an extra ray at the centre of each quad prevents bridges; the body is an occluder (bone in front = opening).
Then: boundaries snapped to the real edge, thin faces removed, boundaries smoothed and reprojected.

Usage: blender -b <piece>.blend --factory-startup --python retopo_radial_grid.py -- <high_object> <body_object> <n_theta> <low_name>
The original high is not changed. Writes <low_name> to the Low collection, with UV seams (back centre,
sides and waist ring), and the "retopo_radial_grid" section of report.json.
The ring heights and the waist seam are calibrated for the tunic (waist z ≈ 1.02 m).
"""
import bpy, bmesh, json, math, sys, time
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path


def update_report(section, data):
    """Writes/updates one section of the piece's single report.json (the .blend's folder)."""
    p = Path(bpy.data.filepath).parent / 'report.json'
    r = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    r[section] = data
    p.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding='utf-8')

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
high = bpy.data.objects[args[0]]
BODY = args[1]
N = int(args[2]) if len(args) > 2 else 72
LOW_NAME = args[3] if len(args) > 3 else f'{high.name}-Low'
t0 = time.time()

me = high.data
co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
tri_loops = me.loop_triangles
me.calc_loop_triangles()
tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int64); me.loop_triangles.foreach_get('vertices', tris)
bvh = BVHTree.FromPolygons(co.tolist(), tris.reshape(-1, 3).tolist(), all_triangles=True)
body = bpy.data.objects[BODY].data
body.calc_loop_triangles()
bco = np.empty(len(body.vertices) * 3); body.vertices.foreach_get('co', bco)
btr = np.empty(len(body.loop_triangles) * 3, dtype=np.int64); body.loop_triangles.foreach_get('vertices', btr)
bvh_body = BVHTree.FromPolygons(bco.reshape(-1, 3).tolist(), btr.reshape(-1, 3).tolist(), all_triangles=True)
t1 = time.time()

zmin, zmax = co[:, 2].min(), co[:, 2].max()
# Ring heights: 2.2 cm in the skirt, 1.8 cm from the waist up.
zs = list(np.arange(zmin + 0.004, 0.95, 0.022)) + list(np.arange(0.95, zmax + 0.0001, 0.018))
zs = np.array(zs)
# Axis per ring: centre of the cross-section bounding box, smoothed along z.
cen = []
for z in zs:
    s = co[np.abs(co[:, 2] - z) < 0.006]
    cen.append(((s[:, 0].min() + s[:, 0].max()) / 2, (s[:, 1].min() + s[:, 1].max()) / 2) if len(s) > 20 else (np.nan, np.nan))
cen = np.array(cen)
for k in range(2):
    m = np.isnan(cen[:, k])
    cen[m, k] = np.interp(np.flatnonzero(m), np.flatnonzero(~m), cen[~m, k])
    cen[:, k] = np.convolve(np.pad(cen[:, k], 3, mode='edge'), np.ones(7) / 7, mode='valid')
R = 1.0
thetas = np.pi / 2 + np.arange(N) * 2 * np.pi / N        # start at the back centre (+y) for the UV seam


def cast(z, ax, th):
    d = Vector((math.cos(th), math.sin(th), 0.0))
    origin = Vector((ax[0], ax[1], z)) + d * R
    hit, nrm, idx, dist = bvh.ray_cast(origin, -d, R - 0.01)
    if hit is None or nrm.dot(d) <= 0.05:                # no hit, or the inside of a panel seen through an opening
        return None
    bh = bvh_body.ray_cast(origin, -d, dist)[0]
    if bh is not None:                                   # bone in front of the cloth: the body shows there
        return None
    return hit


def ring_z_axis(fz):
    """Height and axis at a fractional ring index; extrapolates past the first/last ring."""
    n = len(zs)
    if fz <= 0:
        return zs[0] + fz * (zs[1] - zs[0]), cen[0]
    if fz >= n - 1:
        return zs[-1] + (fz - (n - 1)) * (zs[-1] - zs[-2]), cen[-1]
    i0 = int(math.floor(fz)); a = fz - i0
    return zs[i0] * (1 - a) + zs[i0 + 1] * a, cen[i0] * (1 - a) + cen[i0 + 1] * a


def cast_at(fz, ft):
    """Cast at a fractional ring/angle index (face centres, boundary search)."""
    z, ax = ring_z_axis(fz)
    return cast(z, ax, np.pi / 2 + ft * 2 * np.pi / N), ax


grid = [[cast(z, cen[i], th) for th in thetas] for i, z in enumerate(zs)]
t2 = time.time()

def rad(p, i):
    return math.hypot(p.x - cen[i][0], p.y - cen[i][1])

bm = bmesh.new()
verts = {}
def V(i, j):
    if (i, j) not in verts:
        verts[(i, j)] = bm.verts.new(grid[i][j])
    return verts[(i, j)]

stats = {'nodes': len(zs) * N, 'nodes_hit': sum(p is not None for row in grid for p in row),
         'faces_rejected_jump': 0, 'faces_rejected_centre': 0}
for i in range(len(zs) - 1):
    for j in range(N):
        jn = (j + 1) % N
        ps = [grid[i][j], grid[i][jn], grid[i + 1][jn], grid[i + 1][j]]
        if any(p is None for p in ps):
            continue
        rs = [rad(ps[0], i), rad(ps[1], i), rad(ps[2], i + 1), rad(ps[3], i + 1)]
        if max(rs) - min(rs) > 0.10:                      # corners on far-apart layers
            stats['faces_rejected_jump'] += 1
            continue
        c, cax = cast_at(i + 0.5, j + 0.5)
        if c is None or not (min(rs) - 0.02 <= math.hypot(c.x - cax[0], c.y - cax[1]) <= max(rs) + 0.02):
            stats['faces_rejected_centre'] += 1           # opening inside the cell: no bridge
            continue
        bm.faces.new([V(i, j), V(i, jn), V(i + 1, jn), V(i + 1, j)])

# Drop tiny islands (< 6 faces) left by noise.
bm.faces.ensure_lookup_table(); bm.faces.index_update()
seen, removed = set(), 0
for f in list(bm.faces):
    if not f.is_valid or f.index in seen:
        continue
    st, isl = [f], []
    seen.add(f.index)
    while st:
        g = st.pop(); isl.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen:
                    seen.add(h.index); st.append(h)
    if len(isl) < 6:
        removed += len(isl)
        bmesh.ops.delete(bm, geom=isl, context='FACES')
stats['island_faces_removed'] = removed
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context='VERTS')

# Snap boundary vertices toward the real cloth edge: search, in grid-parameter space,
# from the node toward its missing neighbours for the farthest point still on the same layer.
node_of = {v: k for k, v in verts.items() if v.is_valid}
moved = 0
for v in [v for v in bm.verts if v.is_boundary and v in node_of]:
    i, j = node_of[v]
    di = dj = 0
    for oi, oj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ni, nj = i + oi, (j + oj) % N
        if ni < 0 or ni >= len(zs) or grid[ni][nj] is None:
            di += oi; dj += oj
    if di > 0 and i >= len(zs) - 4:                     # no upward search on the top rings (shoulder flaps)
        di = 0
    if di == 0 and dj == 0:
        continue
    r0 = rad(v.co, i)
    lo, hi, best = 0.0, 1.0, None
    for _ in range(6):
        t = (lo + hi) / 2
        h, hax = cast_at(i + t * di, j + t * dj)
        if h is not None and abs(math.hypot(h.x - hax[0], h.y - hax[1]) - r0) < 0.02:
            lo, best = t, h
        else:
            hi = t
    if best is not None and lo > 0.05:
        v.co = best
        moved += 1
stats['boundary_verts_snapped'] = moved

skinny = 0
for _ in range(3):
    bad = []
    for f in bm.faces:
        if not any(e.is_boundary for e in f.edges):
            continue
        ls = [e.calc_length() for e in f.edges]
        if min(ls) < 0.2 * max(ls) or f.calc_area() < 0.00012:
            bad.append(f)
    if not bad:
        break
    skinny += len(bad)
    bmesh.ops.delete(bm, geom=bad, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
stats['skinny_boundary_faces_removed'] = skinny

# Smooth the open edges (hem, V, slits, armholes, top): pull each boundary vertex toward the
# mean of its two boundary neighbours, then reproject onto the high surface.
for _ in range(4):
    upd = {}
    for v in bm.verts:
        if not v.is_boundary:
            continue
        nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
        if len(nb) == 2:
            upd[v] = v.co.lerp((nb[0].co + nb[1].co) / 2, 0.5)
    for v, c in upd.items():
        loc = bvh.find_nearest(c)[0]
        v.co = loc if loc is not None else c
stats['boundary_smoothing_iterations'] = 4

i_waist = int(np.argmin(np.abs(zs - 1.02)))
# UV seams: back centre (j = 0), both side seams (j = N/4, 3N/4) and the waist ring.
seam_cols = (0, N // 4, 3 * N // 4)
seam_pairs = {frozenset((verts.get((i, j)), verts.get((i + 1, j)))) for i in range(len(zs) - 1) for j in seam_cols}
seam_pairs |= {frozenset((verts.get((i_waist, j)), verts.get((i_waist, (j + 1) % N)))) for j in range(N)}
seams = 0
for e in bm.edges:
    if frozenset(e.verts) in seam_pairs:
        e.seam = True
        seams += 1
stats['seam_edges'] = seams
stats['waist_seam_z'] = round(float(zs[i_waist]), 3)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

name = LOW_NAME
if name in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
lm = bpy.data.meshes.new(name); bm.to_mesh(lm); bm.free()
low = bpy.data.objects.new(name, lm)
bpy.context.scene.collection.children['Low'].objects.link(low)
for p in lm.polygons:
    p.use_smooth = True

b2 = bmesh.new(); b2.from_mesh(lm)
val = [len(v.link_edges) for v in b2.verts if not v.is_boundary]
report = dict(stats, object=name, n_theta=N, rings=len(zs), faces=len(lm.polygons),
              tris_after_triangulation=sum(len(p.vertices) - 2 for p in lm.polygons), verts=len(lm.vertices),
              interior_valence4_ratio=round(sum(1 for v in val if v == 4) / max(1, len(val)), 3),
              non_manifold_edges=sum(1 for e in b2.edges if not e.is_manifold and not e.is_boundary),
              boundary_edges=sum(1 for e in b2.edges if e.is_boundary),
              seconds={'bvh': round(t1 - t0, 1), 'rays': round(t2 - t1, 1)})
b2.free()
update_report('retopo_radial_grid', report)
bpy.ops.wm.save_mainfile()
print('GRID_OK', json.dumps(report))
