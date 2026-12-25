"""Inside Blender (headless): UV anisotropy and texel density of a quadruped low's skull regions, for review evidence.

  blender -b --factory-startup LOW.blend --python Pipeline/uv/uv_region_metrics_blender.py -- [--resolution 4096] [--floor 30]

The low is in the importer's frame (metres, head toward -Y). The skull is every non-hair triangle in front of the poll
(Pipeline/generation/quadruped_hair.py landmarks); along its length L from the muzzle tip: muzzle = the front 30 %, cheek =
30-70 % below the skull's mid height and off the midline, orbit rim = 55-85 % above it and off the midline. Per region:
triangles, area-weighted anisotropy p50/p90/p99 (ratio of the singular values of the 3D-to-texel map), density
p10/p50/p90 in px/cm, the area fraction with anisotropy over 1.5 and the area fraction under the density floor
(--floor, default 30 px/cm). Prints REGION_METRICS {json}; the low is only read."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'generation'))
import quadruped_hair  # noqa: E402


def weighted(x, w, qs):
    order = np.argsort(x)
    cum = np.cumsum(w[order]) / w.sum()
    return [round(float(x[order][min(np.searchsorted(cum, q), len(x) - 1)]), 4) for q in qs]


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    res = int(argv[argv.index('--resolution') + 1]) if '--resolution' in argv else 4096
    floor = float(argv[argv.index('--floor') + 1]) if '--floor' in argv else 30.0
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    me = low.data
    me.calc_loop_triangles()
    uv = me.uv_layers.active.data
    hair = {i for i, m in enumerate(me.materials) if m and m.name in ('Hair', 'Mane')}
    hair_v = {v for f in me.polygons if f.material_index in hair for v in f.vertices}
    V = np.array([(low.matrix_world @ v.co)[:] for v in me.vertices])
    bone = np.array(sorted(set(range(len(V))) - hair_v))
    poll_y = quadruped_hair.landmarks(V[bone])['poll'][1]
    rows = []
    for t in me.loop_triangles:
        if me.polygons[t.polygon_index].material_index in hair:
            continue
        p = V[list(t.vertices)]
        c = p.mean(0)
        if c[1] > poll_y + 0.05:
            continue
        q = np.array([uv[li].uv[:] for li in t.loops])
        q = q - np.floor(q.mean(0))                    # tile-local UV
        e1, e2 = p[1] - p[0], p[2] - p[0]
        n = np.cross(e1, e2)
        area = np.linalg.norm(n) / 2
        if area < 1e-10:
            continue
        ax = e1 / np.linalg.norm(e1)
        ay = np.cross(n / np.linalg.norm(n), ax)
        P = np.array([[e1 @ ax, e2 @ ax], [e1 @ ay, e2 @ ay]])
        if abs(np.linalg.det(P)) < 1e-14:
            continue
        J = (np.array([q[1] - q[0], q[2] - q[0]]).T * res) @ np.linalg.inv(P)
        s = np.linalg.svd(J, compute_uv=False)
        rows.append((*c, area, s[0] / max(s[1], 1e-9), np.sqrt(s[0] * s[1]) / 100))
    r = np.array(rows)
    x, y, z, area, aniso, dens = r.T
    front, length = y.min(), (poll_y + 0.05) - y.min()
    u = (y - front) / length
    mid = (z.min() + z.max()) / 2
    side = np.abs(x) > 0.04
    regions = {'skull': np.ones(len(r), bool), 'muzzle': u < 0.3,
               'cheek': (u >= 0.3) & (u < 0.7) & (z < mid) & side,
               'orbit_rim': (u >= 0.55) & (u < 0.85) & (z >= mid) & side}
    out = {}
    for name, m in regions.items():
        if not m.any():
            continue
        out[name] = {'triangles': int(m.sum()),
                     'anisotropy_area_weighted_p50_p90_p99': weighted(aniso[m], area[m], (0.5, 0.9, 0.99)),
                     'density_px_cm_area_weighted_p10_p50_p90': weighted(dens[m], area[m], (0.1, 0.5, 0.9)),
                     'area_fraction_anisotropy_over_1_5': round(float(area[m][aniso[m] > 1.5].sum() / area[m].sum()), 4),
                     'area_fraction_density_under_floor': round(float(area[m][dens[m] < floor].sum() / area[m].sum()), 4)}
    print('REGION_METRICS ' + json.dumps(out))


main()
