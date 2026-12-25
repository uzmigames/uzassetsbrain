"""Parametric buckle frame (rails swept along a rounded quad, centre bar, prong), high and low versions. Blender.

  blender -b PIECE.blend --python Pipeline/retopology/buckle_frame.py -- SPEC.json OUT.blend [REPORT.json]

SPEC: {"frames": [{
   "name": "fivela-meio",
   "corners": [[x,y,z] x4],      outer corners of the frame in world metres, in order around the quad (TL, TR, BR, BL)
   "heights": [h0, h1, h2, h3],  optional: rail centre offset along "normal" at each corner (bilinear), default 0
   "normal": [x,y,z],            frame up direction (away from the leather)
   "rail_radius": 0.0011,        rail section radius (round rail); "rail_flat": 0.0 .. 1 flattens the underside (D profile)
   "corner_radius": 0.0015,      rounding of the rail centre line at the corners
   "bar_u": 0.5,                 centre bar position along the TL->TR side (0..1); null = no bar
   "bar_lift": 0.0,              optional extra height of the centre bar over the bilinear heights (a bar riding on a strap)
   "prong": {"u0": 0.5, "u1": -0.03, "v": 0.5, "radius": 0.0007, "tip_radius": 0.0004, "lift": 0.0004, "lift0": 0.0} or null
            (u0 = root: the hinge on the centre bar, or where the prong comes out of the strap hole; u1 = tip resting on
            the rail at u = 0; lift = extra height of the tip, lift0 = extra height of the root, default = lift;
            optional "root_on_rail": true = hinge on a rail of a frame without centre bar: u0 snaps to the nearer
            rail centre line (u = inset or 1 - inset) and the root sits at the rail centre (lift0 ignored)),
   "high": {"sides": 24, "corner_segments": 8, "step": 0.0004},
   "low":  {"sides": 6,  "corner_segments": 2, "step": 1.0}}]}
u runs TL->TR, v runs TL->BL. Corner positions are rail OUTER corners; the rail centre line is inset by rail_radius.
Each frame gives two objects, <name>-Frame-High and <name>-Frame-Low, in a "Buckle frames" collection: closed rail
tube (quads), the centre bar and the prong as capped tubes (separate shells). The low gets seams that open every
tube into strips (one seam along the tube underside + one cut across), ready for unwrapping. Nothing else in the
file is changed; the frames are placed, not fitted - measuring the corners/heights is the caller's job.
"""
import bpy, bmesh, sys, json, math
from mathutils import Vector


def bilinear(C, u, v):
    return C[0] * (1 - u) * (1 - v) + C[1] * u * (1 - v) + C[2] * u * v + C[3] * (1 - u) * v


def rounded_quad_path(C, H, n, inset, rc, seg, step):
    """centre line of the rails: quad inset by `inset`, corners rounded by rc, points every `step` on straights.
    Returns list of (point, tangent)."""
    # work in (u, v) of the quad; approximate lengths from the corner distances
    W = ((C[1] - C[0]).length + (C[2] - C[3]).length) / 2; Hh = ((C[3] - C[0]).length + (C[2] - C[1]).length) / 2
    iu, iv = inset / W, inset / Hh; ru, rv = rc / W, rc / Hh
    a0, a1, b0, b1 = iu, 1 - iu, iv, 1 - iv
    pts = []
    def add_line(p, q):
        L = math.hypot((q[0] - p[0]) * W, (q[1] - p[1]) * Hh); k = max(1, int(math.ceil(L / step)))
        for i in range(k): pts.append((p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k))
    def add_arc(c, a_start):
        for i in range(seg):
            a = math.radians(a_start + 90 * i / seg)
            pts.append((c[0] + ru * math.cos(a), c[1] + rv * math.sin(a)))
    # top edge (v = b0) left->right, then right edge, bottom right->left, left edge; v grows downward
    add_line((a0 + ru, b0), (a1 - ru, b0)); add_arc((a1 - ru, b0 + rv), -90)
    add_line((a1, b0 + rv), (a1, b1 - rv)); add_arc((a1 - ru, b1 - rv), 0)
    add_line((a1 - ru, b1), (a0 + ru, b1)); add_arc((a0 + ru, b1 - rv), 90)
    add_line((a0, b1 - rv), (a0, b0 + rv)); add_arc((a0 + ru, b0 + rv), 180)
    out = []
    for (u, v) in pts:
        h = (H[0] * (1 - u) * (1 - v) + H[1] * u * (1 - v) + H[2] * u * v + H[3] * (1 - u) * v)
        out.append(bilinear(C, u, v) + n * h)
    return out


def tube(bm, path, radius, sides, n_up, closed, flat=0.0, radius_end=None, cap=True):
    """sweep a circle (optionally flattened underside) along path; returns (faces, ring vertex lists)."""
    rings = []; m = len(path)
    for i, p in enumerate(path):
        a = path[(i - 1) % m] if (closed or i > 0) else path[i]
        b = path[(i + 1) % m] if (closed or i < m - 1) else path[i]
        t = (b - a).normalized()
        side = t.cross(n_up).normalized(); up = side.cross(t).normalized()
        r = radius if radius_end is None else radius + (radius_end - radius) * i / max(m - 1, 1)
        ring = []
        for k in range(sides):
            ang = 2 * math.pi * k / sides
            y = math.sin(ang)
            if flat > 0 and y < -(1 - flat): y = -(1 - flat)
            ring.append(bm.verts.new(p + side * (r * math.cos(ang)) + up * (r * y)))
        rings.append(ring)
    faces = []
    for i in range(m if closed else m - 1):
        r0, r1 = rings[i], rings[(i + 1) % m]
        for k in range(sides):
            faces.append(bm.faces.new((r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k])))
    if not closed and cap:
        faces.append(bm.faces.new(list(reversed(rings[0])))); faces.append(bm.faces.new(rings[-1]))
    return faces, rings


def build(spec, level):
    q = spec[level]
    C = [Vector(c) for c in spec['corners']]; n = Vector(spec['normal']).normalized()
    H = spec.get('heights', [0, 0, 0, 0]); r = spec['rail_radius']; flat = spec.get('rail_flat', 0.0)
    me = bpy.data.meshes.new(f"{spec['name']}-Frame-{level.capitalize()}"); bm = bmesh.new()
    path = rounded_quad_path(C, H, n, r, spec.get('corner_radius', 1.5 * r), q['corner_segments'], q['step'])
    rail, rings = tube(bm, path, r, q['sides'], n, True, flat)
    seams = []
    if level == 'low':
        # one seam along the rail underside (ring vertex at -90 deg) and one cut across the first ring
        k_bot = int(round(0.75 * q['sides'])) % q['sides']
        for i in range(len(rings)):
            seams.append((rings[i][k_bot], rings[(i + 1) % len(rings)][k_bot]))
        for k in range(q['sides']):
            seams.append((rings[0][k], rings[0][(k + 1) % q['sides']]))
    W = ((C[1] - C[0]).length + (C[2] - C[3]).length) / 2
    if spec.get('bar_u') is not None:
        u = spec['bar_u']; hv = lambda v: (H[0] * (1 - u) * (1 - v) + H[1] * u * (1 - v) + H[2] * u * v + H[3] * (1 - u) * v)
        Hh = ((C[3] - C[0]).length + (C[2] - C[1]).length) / 2; iv = r / Hh       # bar ends on the rail centre lines
        bl = spec.get('bar_lift', 0.0); p0 = bilinear(C, u, iv) + n * (hv(iv) + bl); p1 = bilinear(C, u, 1 - iv) + n * (hv(1 - iv) + bl)
        k = max(2, int(math.ceil((p1 - p0).length / max(q['step'], 1e-4))) + 1) if level == 'high' else 2
        bar_path = [p0 + (p1 - p0) * (i / (k - 1)) for i in range(k)]
        bf, brings = tube(bm, bar_path, r * spec.get('bar_scale', 0.85), q['sides'], n, False)
        if level == 'low':
            kb = int(round(0.75 * q['sides'])) % q['sides']
            for i in range(len(brings) - 1): seams.append((brings[i][kb], brings[i + 1][kb]))
            for ring in (brings[0], brings[-1]):
                for kk in range(q['sides']): seams.append((ring[kk], ring[(kk + 1) % q['sides']]))
    pr = spec.get('prong')
    if pr:
        v = pr['v']; hv = lambda u: (H[0] * (1 - u) * (1 - v) + H[1] * u * (1 - v) + H[2] * u * v + H[3] * (1 - u) * v)
        if pr.get('root_on_rail'):
            iu = r / W; u0 = iu if pr['u0'] < 0.5 else 1 - iu
            a = bilinear(C, u0, v) + n * hv(u0)
        else:
            a = bilinear(C, pr['u0'], v) + n * (hv(pr['u0']) + pr.get('lift0', pr.get('lift', 0.0)))
        b = bilinear(C, pr['u1'], v) + n * (hv(min(max(pr['u1'], 0), 1)) + r + pr.get('lift', 0.0))
        k = max(2, int(math.ceil((b - a).length / max(q['step'], 1e-4))) + 1) if level == 'high' else 2
        pp = [a + (b - a) * (i / (k - 1)) for i in range(k)]
        sides = max(4, q['sides'] // 2 if level == 'low' else q['sides'])
        pf, prings = tube(bm, pp, pr['radius'], sides, n, False, radius_end=pr.get('tip_radius'))
        if level == 'low':
            for i in range(len(prings) - 1): seams.append((prings[i][0], prings[i + 1][0]))
            for ring in (prings[0], prings[-1]):
                for kk in range(sides): seams.append((ring[kk], ring[(kk + 1) % sides]))
    bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    sset = {frozenset(s) for s in seams}
    for e in bm.edges:
        if frozenset(e.verts) in sset: e.seam = True
    bmesh.ops.triangulate(bm, faces=bm.faces[:]) if level == 'low' else None
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(me.name, me)
    return ob, len(me.polygons)


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    spec = json.load(open(a[0])); out = a[1]; rep_path = a[2] if len(a) > 2 else None
    bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    col = bpy.data.collections.get('Buckle frames') or bpy.data.collections.new('Buckle frames')
    if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
    rep = []
    for f in spec['frames']:
        row = {'name': f['name']}
        for level in ('high', 'low'):
            old = bpy.data.objects.get(f"{f['name']}-Frame-{level.capitalize()}")
            if old: bpy.data.objects.remove(old)
            ob, nf = build(f, level); col.objects.link(ob); row[level + '_faces'] = nf; row[level + '_object'] = ob.name
        rep.append(row)
    print('BUCKLE_FRAME', json.dumps(rep))
    if rep_path: json.dump({'frames': rep, 'spec': spec}, open(rep_path, 'w'), indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=out)


if __name__ == '__main__':
    main()
