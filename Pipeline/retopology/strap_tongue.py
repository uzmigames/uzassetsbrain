"""Strap tongue: sweep of a measured strap cross-section along a path (rings), high and low. Blender.

  import with runpy and call build(spec, level) -> (object, n_faces); or
  blender -b PIECE.blend --python Pipeline/retopology/strap_tongue.py -- SPEC.json OUT.blend

SPEC: {"tongues": [{
   "name": "fivela-meio",
   "profile": {"s": [-1 .. 1], "h": [...]},  top of the section across the width: s = -1..1 (edge to edge), h = height of
                                            the top surface above the section's top centre line, metres (edge roll,
                                            stitch grooves: whatever was measured on the strap the tongue continues)
   "thickness": 0.003,                      top centre to underside, metres
   "high": {"rings": [RING ...]},           RING = {"c": top centre [x,y,z], "w": width direction (unit), "n": up (unit),
   "low":  {"rings": [RING ...], "profile_idx": [indices of profile.s kept in the low]},          "hw": half width,
                                            optional "e": offset direction for the profile and the underside (unit,
                                            default n) and "t": thickness along e (default thickness); one fixed e for
                                            all rings (e.g. the view axis) keeps a steep bend from folding the underside}
   "hole": {"centre": [x,y,z], "n": [x,y,z], "radius": 0.0009} or null   (prong hole: centre on the top surface, n = local up; high only)
   }]}
The section is the measured top polyline (profile) plus a flat underside at -thickness, joined by the side walls; rings
are swept in order and both ends are capped (the driver shrinks hw on the last rings for a rounded tip). The low gets
seams along one underside edge and both top edges, around both caps and across the third-last ring (tip), ready for unwrapping; the section corners and cap borders are hard edges. The hole removes the top and underside
faces inside the radius and adds an open tube wall through the tongue. Nothing else in the file is changed.
"""
import bpy, bmesh, sys, json, math
from mathutils import Vector


def section(ring, prof_s, prof_h, t):
    c, w, n, hw = Vector(ring['c']), Vector(ring['w']).normalized(), Vector(ring['n']).normalized(), ring['hw']
    e = Vector(ring['e']).normalized() if 'e' in ring else n; t = ring.get('t', t)
    top = [c + w * (s * hw) + e * h for s, h in zip(prof_s, prof_h)]
    bottom = [c + w * hw - e * t, c - w * hw - e * t]
    return top + bottom                                     # top -1..1, then underside +1, -1 (closed loop)


def build(spec, level):
    q = spec[level]; P = spec['profile']; t = spec['thickness']
    idx = q.get('profile_idx') or list(range(len(P['s'])))
    ps = [P['s'][i] for i in idx]; ph = [P['h'][i] for i in idx]; m = len(ps) + 2
    me = bpy.data.meshes.new(f"{spec['name']}-Lingueta-{level.capitalize()}"); bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in section(r, ps, ph, t)] for r in q['rings']]
    faces = []
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(m):
            faces.append(bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k])))
    cap0 = bm.faces.new(list(reversed(rings[0]))); cap1 = bm.faces.new(rings[-1])
    bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    hole = spec.get('hole')
    if hole and level == 'high':
        hc, hr = Vector(hole['centre']), hole['radius']
        n0 = Vector(hole['n']).normalized()
        kill = []
        for f in bm.faces:
            if f in (cap0, cap1): continue
            d = f.calc_center_median() - hc; d_perp = d - n0 * d.dot(n0)
            if d_perp.length < hr: kill.append(f)
        bmesh.ops.delete(bm, geom=kill, context='FACES_ONLY')
        # wall: open tube through the tongue around the hole axis
        u = n0.orthogonal().normalized(); v = n0.cross(u); sides = 24; k = 8
        lv = [[bm.verts.new(hc + n0 * (-0.00005 - (t + 0.0001) * j / (k - 1)) + (u * math.cos(2 * math.pi * i / sides) + v * math.sin(2 * math.pi * i / sides)) * hr)
               for i in range(sides)] for j in range(k)]
        for j in range(k - 1):
            for i in range(sides):
                bm.faces.new((lv[j][i], lv[j + 1][i], lv[j + 1][(i + 1) % sides], lv[j][(i + 1) % sides]))
    if level == 'low':
        for a, b in zip(rings[:-1], rings[1:]):            # seams along the underside edge (s = -1) and both top edges;
            for k in (m - 1, 0, m - 3, m - 2):              # the four section corners are hard edges (split normals)
                for e in a[k].link_edges:
                    if e.other_vert(a[k]) is b[k]:
                        e.smooth = False
                        if k != m - 2: e.seam = True
        for f in (cap0, cap1):
            for e in f.edges: e.seam = True; e.smooth = False
        if len(rings) > 4:                                 # the rounded tip is its own island (no fold in the strip)
            tip = rings[-3]
            for k in range(m):
                for e in tip[k].link_edges:
                    if e.other_vert(tip[k]) is tip[(k + 1) % m]: e.seam = True
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return bpy.data.objects.new(me.name, me), len(me.polygons)


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    spec = json.load(open(a[0])); out = a[1]
    bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    rep = []
    for tg in spec['tongues']:
        for level in ('high', 'low'):
            ob, nf = build(tg, level); bpy.context.scene.collection.objects.link(ob); rep.append((ob.name, nf))
    print('STRAP_TONGUE', json.dumps(rep))
    bpy.ops.wm.save_as_mainfile(filepath=out)


if __name__ == '__main__':
    main()
