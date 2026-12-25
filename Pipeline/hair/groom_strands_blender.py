"""Build a strand groom (Blender hair Curves) on a head surface and export it as an Alembic groom.

Run headless:
    blender -b --factory-startup --python Pipeline/hair/groom_strands_blender.py -- --config groom.json

The config (JSON) names a source .blend opened read-only, the surface object the roots grow from, the collider
objects the strands must stay outside of (head, hat, garments), the azimuth centre of the head and the hat rim height
per azimuth, then one entry per groom group (for example "hair" and "beard"). Each group lists regions; a root sample
belongs to the first region whose constraints it meets:

    phi      [min, max] degrees around the head axis (0 = front -Y, 90 = +X, 180 = back), may wrap (e.g. [280, 80])
    z        [min, max] metres; a bound may be the string "rim+0.02" (hat rim at that azimuth plus an offset)
    x, y     [min, max] metres;  dx [min, max] on |x - face_x|
    length   [min, max] metres of strand
    comb     world vector the strand starts toward (projected on the surface); "x" component is mirrored by side
    lift     share of the surface normal in the start direction
    layer    optional per-region override of the group's random volume offset (metres)
    density  relative root density of the region

Guides grow step by step under gravity and are pushed outside every collider (nearest-face test, per-guide layer
offset for volume), then get a wave; children interpolate the nearest guides with clumping, frizz and length
variation and get one more collision pass. Output: a .blend with the surface and one Curves object per group (guides
kept hidden), an Alembic file with one ICurves object per group (UE creates one hair group per object), and a JSON
report with counts, region counts and the export settings.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def world_mesh(obj):
    m = obj.data
    co = np.empty(len(m.vertices) * 3)
    m.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    m.calc_loop_triangles()
    tri = np.empty(len(m.loop_triangles) * 3, dtype=np.int64)
    m.loop_triangles.foreach_get('vertices', tri)
    return co, tri.reshape(-1, 3)


def crop(co, tri, box):
    lo, hi = np.array(box[0]), np.array(box[1])
    c = co[tri].mean(1)
    keep = np.all((c >= lo) & (c <= hi), axis=1)
    return tri[keep]


class Colliders:
    def __init__(self, objs, box):
        cos, tris, off = [], [], 0
        for o in objs:
            co, tri = world_mesh(o)
            tri = crop(co, tri, box)
            used = np.unique(tri)
            remap = np.full(len(co), -1, dtype=np.int64)
            remap[used] = np.arange(len(used)) + off
            cos.append(co[used])
            tris.append(remap[tri])
            off += len(used)
        co = np.concatenate(cos)
        tri = np.concatenate(tris)
        self.ntri = len(tri)
        self.bvh = BVHTree.FromPolygons(co.tolist(), tri.tolist())

    def push(self, p, off, reach=0.04):
        """Return p moved outside the nearest surface by at least off."""
        for _ in range(3):
            hit = self.bvh.find_nearest(p, off + reach)
            if hit[0] is None:
                return p
            loc, nrm = hit[0], hit[1]
            d = (p - loc).dot(nrm)
            if d >= off:
                return p
            p = loc + nrm * off
        return p


def rim_at(rim, phi):
    keys = sorted(rim)
    phi = phi % 360
    for i, k in enumerate(keys):
        k2 = keys[(i + 1) % len(keys)]
        span = (k2 - k) % 360 or 360
        if (phi - k) % 360 <= span:
            t = ((phi - k) % 360) / span
            return rim[k] * (1 - t) + rim[k2] * t
    return rim[keys[0]]


def bound(v, rimz):
    if isinstance(v, str):
        assert v.startswith('rim')
        return rimz + float(v[3:] or 0)
    return v


def in_range(v, r, wrap=False):
    if r is None:
        return True
    if wrap and r[0] > r[1]:
        return v >= r[0] or v <= r[1]
    return r[0] <= v <= r[1]


def classify(p, cfg, regions, excludes):
    phi = math.degrees(math.atan2(p[0] - cfg['axis'][0], -(p[1] - cfg['axis'][1]))) % 360
    rimz = rim_at(cfg['rim'], phi)
    for ex in excludes:
        if all(in_range(p[i], ex.get(k)) for i, k in enumerate('xyz')):
            return None
    for ri, r in enumerate(regions):
        if not in_range(phi, r.get('phi'), wrap=True):
            continue
        z = r.get('z')
        if z is not None and not (bound(z[0], rimz) <= p[2] <= bound(z[1], rimz)):
            continue
        if not in_range(p[0], r.get('x')) or not in_range(p[1], r.get('y')):
            continue
        if not in_range(abs(p[0] - cfg.get('face_x', 0.0)), r.get('dx')):
            continue
        return ri
    return None


def sample_surface(co, tri, n, rng, zmin):
    keep = co[tri][:, :, 2].max(1) > zmin
    tri = tri[keep]
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    cr = np.cross(b - a, c - a)
    area = np.linalg.norm(cr, axis=1)
    nrm = cr / np.maximum(area[:, None], 1e-12)
    idx = rng.choice(len(tri), n, p=area / area.sum())
    u, v = rng.random(n), rng.random(n)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    pts = a[idx] + (b[idx] - a[idx]) * u[:, None] + (c[idx] - a[idx]) * v[:, None]
    return pts, nrm[idx]


def roots_for(group, cfg, co, tri, count, rng):
    regions, excludes = group['regions'], group.get('exclude', [])
    pts, nrm = sample_surface(co, tri, count * 12, rng, cfg.get('surface_zmin', -1e9))
    out = []
    for p, n in zip(pts, nrm):
        ri = classify(p, cfg, regions, excludes)
        if ri is None:
            continue
        if rng.random() > regions[ri].get('density', 1.0):
            continue
        out.append((p, n, ri))
        if len(out) >= count:
            break
    return out


def frame(t):
    up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
    b1 = t.cross(up).normalized()
    return b1, t.cross(b1).normalized()


def resample(poly, npts):
    seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], npts)
    return np.stack([np.interp(t, s, poly[:, k]) for k in range(3)], 1)


def grow_guide(root, n, region, group, col, rng, sign):
    npts = group['points']
    length = rng.uniform(*region['length'])
    seg = length / (npts - 1)
    off = group['offset'] + region.get('layer', group.get('layer', 0.0)) * rng.random() ** 1.5
    comb = Vector(region['comb'])
    comb.x *= sign
    nv = Vector(n)
    t = comb - nv * comb.dot(nv)
    if t.length < 1e-6:
        t = Vector((0, 0, -1)) - nv * (-nv.z)
    d = (t.normalized() + nv * region.get('lift', 0.3)).normalized()
    jitter = group.get('jitter', 0.15)
    d = (d + Vector(rng.normal(0, jitter, 3))).normalized()
    g = Vector((0, 0, -region.get('gravity', group.get('gravity', 0.25))))
    p = Vector(root)
    pts = [p.copy()]
    for i in range(1, npts):
        d = (d + g * (seg / 0.01)).normalized()
        q = col.push(p + d * seg, off * min(1.0, 0.35 + i / 4)) if col else p + d * seg
        step = q - p
        if step.length < 1e-6:
            step = d * seg
        d = step.normalized()
        p = p + d * seg
        if col:
            p = col.push(p, off * min(1.0, 0.35 + i / 4))
        pts.append(p.copy())
    return np.array([tuple(v) for v in pts]), off


def add_wave(poly, amp, wavelength, rng, ramp=1.0):
    if amp <= 0:
        return poly
    out = poly.copy()
    seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = max(s[-1], 1e-6)
    ph = rng.uniform(0, 2 * math.pi)
    wl = wavelength * rng.uniform(0.8, 1.25)
    for i in range(1, len(poly)):
        t = Vector(poly[min(i + 1, len(poly) - 1)] - poly[i - 1]).normalized()
        b1, b2 = frame(t)
        a = amp * (s[i] / L) ** ramp
        w = 2 * math.pi * s[i] / wl + ph
        out[i] += np.array(b1 * (math.sin(w) * a) + b2 * (math.cos(w) * a * 0.35))
    return out


def build_group(group, cfg, co, tri, col, rng):
    t0 = time.time()
    regions = group['regions']
    groots = roots_for(group, cfg, co, tri, group['guides'], rng)
    guides, goffs, gregion = [], [], []
    for p, n, ri in groots:
        sign = 1.0 if p[0] >= cfg.get('face_x', 0.0) else -1.0
        poly, off = grow_guide(p, n, regions[ri], group, col, rng, sign)
        wave = group.get('wave', {})
        poly = add_wave(poly, wave.get('amp', 0), wave.get('wavelength', 0.05), rng, wave.get('ramp', 1.0))
        if col and wave.get('amp', 0) > 0:
            poly[1:] = [tuple(col.push(Vector(q), off)) for q in poly[1:]]
        guides.append(poly)
        goffs.append(off)
        gregion.append(ri)
    guides = np.array(guides)
    kd = KDTree(len(guides))
    for i, g in enumerate(guides):
        kd.insert(Vector(g[0]), i)
    kd.balance()
    croots = roots_for(group, cfg, co, tri, group['children'], rng)
    npts = group['points']
    s = np.linspace(0, 1, npts)[:, None]
    clump = group.get('clump', 0.5)
    frizz = group.get('frizz', 0.0)
    strands, regcount = [], {}
    for p, n, ri in croots:
        near = kd.find_n(Vector(p), 4)
        idx = [k[1] for k in near]
        dist = np.array([max(k[2], 1e-4) for k in near])
        w = (1 / dist) / (1 / dist).sum()
        disp = sum(w[j] * (guides[i] - guides[i][0]) for j, i in enumerate(idx))
        gi = idx[0]
        dn = guides[gi] - guides[gi][0]
        c = clump * rng.uniform(0.6, 1.2)
        poly = p + 0.5 * (disp + dn) - (s ** 0.8) * c * (p - guides[gi][0])
        if frizz > 0:
            poly = poly + rng.normal(0, frizz, poly.shape) * (s ** 1.2)
            poly[0] = p
        trim = rng.uniform(*group.get('trim', [0.85, 1.0]))
        seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
        cs = np.concatenate([[0], np.cumsum(seg)])
        tt = np.linspace(0, cs[-1] * trim, npts)
        poly = np.stack([np.interp(tt, cs, poly[:, k]) for k in range(3)], 1)
        if col:
            o = goffs[gi] * group.get('child_offset_share', 0.6)
            o = max(o, group.get('min_offset', 0.0008))
            for k in range(1, npts):
                poly[k] = tuple(col.push(Vector(poly[k]), o * min(1.0, 0.35 + k / 4)))
        strands.append(poly)
        name = regions[ri]['name']
        regcount[name] = regcount.get(name, 0) + 1
    strands = np.array(strands)
    inside = 0
    if col:
        for poly in strands:
            for q in poly[1:]:
                hit = col.bvh.find_nearest(Vector(q), 0.02)
                if hit[0] is not None and (Vector(q) - hit[0]).dot(hit[1]) < 0:
                    inside += 1
    regcount['_points_inside_colliders'] = inside
    regcount['_points_checked'] = int(strands.shape[0] * (strands.shape[1] - 1))
    print('GROUP', group['name'], 'guides', len(guides), 'strands', len(strands), 'inside', inside,
          'sec', round(time.time() - t0, 1))
    return guides, strands, regcount


def make_curves(name, strands, r_root, r_tip, surface, coll):
    cd = bpy.data.hair_curves.new(name)
    npts = strands.shape[1]
    cd.add_curves([npts] * len(strands))
    cd.position_data.foreach_set('vector', strands.reshape(-1).astype(np.float32))
    rad = np.tile(np.linspace(r_root, r_tip, npts), len(strands)).astype(np.float32)
    attr = cd.attributes.get('radius') or cd.attributes.new('radius', 'FLOAT', 'POINT')
    attr.data.foreach_set('value', rad)
    ob = bpy.data.objects.new(name, cd)
    coll.objects.link(ob)
    if surface is not None:
        ob.data.surface = surface
    return ob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    cfg = json.loads(Path(a.config).read_text())
    cfg['rim'] = {float(k): v for k, v in cfg['rim'].items()}
    out = Path(cfg['out_dir'])
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=cfg['source_blend'], load_ui=False)
    surf = bpy.data.objects[cfg['surface']]
    co, tri = world_mesh(surf)
    t0 = time.time()
    col = Colliders([bpy.data.objects[n] for n in cfg['colliders']], cfg['collider_box'])
    print('COLLIDERS', col.ntri, 'tris', round(time.time() - t0, 1), 's')
    face_col = Colliders([surf], cfg['collider_box'])
    rng = np.random.default_rng(cfg.get('seed', 7))
    built = {}
    for group in cfg['groups']:
        c = col if group.get('collide', 'all') == 'all' else face_col
        built[group['name']] = build_group(group, cfg, co, tri, c, rng)
    # new scene: surface copy + curves only
    keep = set(cfg.get('keep_objects', [cfg['surface']]))
    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    coll = bpy.context.scene.collection
    report = {'source_blend': cfg['source_blend'], 'surface': cfg['surface'], 'colliders': cfg['colliders'],
              'groups': {}, 'units': 'metres, Z up, front -Y (Blender)'}
    for group in cfg['groups']:
        guides, strands, regcount = built[group['name']]
        gob = make_curves(group['name'] + '_guides', guides, group['radius'][0], group['radius'][1], surf, coll)
        gob.hide_render = True
        gob.hide_set(True)
        make_curves(group['name'], strands, group['radius'][0], group['radius'][1], surf, coll)
        seglen = np.linalg.norm(np.diff(strands, axis=1), axis=2).sum(1)
        report['groups'][group['name']] = {
            'strands': int(len(strands)), 'guides': int(len(guides)), 'points_per_strand': int(strands.shape[1]),
            'length_m': {'min': round(float(seglen.min()), 4), 'median': round(float(np.median(seglen)), 4),
                         'max': round(float(seglen.max()), 4)},
            'tip_z_m': {'p10': round(float(np.percentile(strands[:, -1, 2], 10)), 4),
                        'median': round(float(np.median(strands[:, -1, 2])), 4)},
            'width_mm': {'root': group['radius'][0] * 2000, 'tip': group['radius'][1] * 2000},
            'regions': regcount}
    blend = out / cfg['blend_name']
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    abc = out / cfg['abc_name']
    for o in bpy.data.objects:
        o.hide_set(False)
        o.select_set(o.type == 'CURVES' and not o.name.endswith('_guides'))
    f = bpy.context.scene.frame_current
    exp = dict(filepath=str(abc), selected=True, start=f, end=f, export_hair=True, export_particles=False,
               global_scale=cfg.get('abc_scale', 1.0), apply_subdiv=False, curves_as_mesh=False, flatten=False,
               uvs=False, normals=False, face_sets=False, evaluation_mode='RENDER', init_scene_frame_range=False)
    bpy.ops.wm.alembic_export(**exp)
    report['alembic'] = {'path': str(abc), 'blender_operator': 'wm.alembic_export',
                         'settings': {k: v for k, v in exp.items() if k != 'filepath'},
                         'frame': bpy.context.scene.frame_current}
    report['blend'] = str(blend)
    (out / cfg['report_name']).write_text(json.dumps(report, indent=1))
    print('DONE', json.dumps(report['groups']))


if __name__ == '__main__':
    main()
