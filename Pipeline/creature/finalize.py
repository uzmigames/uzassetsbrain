"""python Pipeline/creature/finalize.py PACKED.npz HIGH HIGH_OBJECT LEGEND.json STAGE_DIR NAME MATERIAL VIEWS.json [SHIFT_Z] [TRIM.npz]
Writes low/low.blend, low/low.uzsource (the scene document it is made from), low/report.json (fields of the automatic low/UV stage), low/id-map.png and the review images. The audit of the UV (`uv_validation` in the report) is only reported here: a gate that fails does not stop the step.
PACKED.npz: co, tri, part, names, mat, uv, report (uz_uv.py). HIGH: arrays (.npz with V and T, or co and tri; metres, in place), a .uzsource, or a .blend, which UzToolbox reads first; HIGH_OBJECT is looked for in the last two.
VIEWS.json: the table of check_views.py; its views with a centre are added to the turnaround. SHIFT_Z: metres the low moves up to lie on the high.
TRIM.npz (co, tri, src): the high without loose hair strands no UV can open, its holes closed; src is the face of the high, -1 for a closing face. The two distances and the
counts are then taken against it, and the report keeps, beside them, the same numbers against the full high and the area taken off.
The low is written by export.blend, the distances are geometry.distance, the audit is uv.audit, all of UzToolbox; counts, layout and pictures are numpy on the processor."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / 'Pipeline/scene'), str(ROOT / 'Pipeline/qa'), str(ROOT)]
import eyes  # noqa: E402
import fbx  # noqa: E402
import low_from_packed  # noqa: E402
import mesh_check  # noqa: E402
import toolbox  # noqa: E402
from construction_counts import counts  # noqa: E402
from Pipeline.qa.construction_counts import VIEWS, count_drops  # noqa: E402

SAMPLES = 40000                                         # points of the high that are measured to the low
LAYOUT = 2048                                           # side of the two layout pictures
PIXELS, FINE, EDGE = 1024, 2, .3                        # side of a check picture; it is drawn FINE times larger and made smaller, with edges softened by EDGE pixels, as Workbench has them
# Lamps of the check pictures, seen from the camera (right, up, toward it): direction, strength, strength of the glint, how far the light reaches round the form. Fitted to pictures of the studio light of Workbench.
DARK, LAMPS = -.034, (((.513, -.3, -.534), .13, .007, 1.024), ((-1.505, 1.797, 2.353), .033, .006, -.34), ((-.416, .371, .856), .482, .132, .004))
SHOWN = (low_from_packed.srgb(np.arange(65536) / 65535) * 255).round().astype(np.uint8)       # linear light in 16 bits -> the byte of the picture


def save(path, rgb):
    path.write_bytes(cv2.imencode('.png', rgb[..., ::-1])[1].tobytes())


# ---- what is measured

def high_arrays(path, node, work):
    """Points (metres, in the world) and triangles of the high."""
    if Path(path).suffix == '.npz':
        z = np.load(path)
        v, t = (z['V'], z['T']) if 'V' in z.files else (z['co'], z['tri'])
    else:
        mesh = fbx.pick(fbx.load(path, work, node), node)['meshes'][0]
        if (np.asarray(mesh.get('face_sizes', 3)) != 3).any():
            raise SystemExit(f'{path}: {node} has faces that are no triangles')
        v, t = mesh['positions'], mesh['corners']
    return np.asarray(v, np.float32).astype(float), np.asarray(t, np.int64).reshape(-1, 3)


def distance(work, name, points, corners, surface):
    """Millimetres from every point to the nearest place of `surface` (points, triangles)."""
    folder = work / name
    folder.mkdir()
    out, _ = toolbox.call('geometry.distance', folder, 'measured.uzsource', input=toolbox.triangles('Points', points, corners), against=toolbox.triangles('Surface', *surface))
    return next(np.asarray(a['values'], float) for a in out['meshes'][0]['attributes'] if a['name'] == 'distance') * 1000


def against(work, name, high, low, low_counts):
    """The two distances in mm and the counts of the low against one mesh."""
    picked = np.random.default_rng(0).choice(len(high[0]), min(SAMPLES, len(high[0])), replace=False)
    with ThreadPoolExecutor(3) as pool:
        there = pool.submit(distance, work, f'{name}-low-to-high', *low, high)
        back = pool.submit(distance, work, f'{name}-high-to-low', high[0][picked], np.array([[0, 1, 2]]), low)
        c = {'high': pool.submit(counts, *high).result(), 'low': low_counts}
        c['slices_dropped'] = count_drops(c['high'], c['low'])
        c['slices_with_fewer_sections'] = len(c['slices_dropped'])
        return there.result()[np.unique(low[1])], back.result(), c               # only the points a face uses: those of parts left out of the baked low (the cards of a plume) have no high and made the p95 of a whole set 65 mm


def trimmed_high(path, high):
    """The mesh of TRIM.npz, and what it leaves out of the high."""
    z = np.load(path)
    source, co, tri = z['src'].astype(int), z['co'].astype(np.float32).astype(float), z['tri'].astype(np.int64)
    kept = source >= 0
    middle = high[0][high[1]].mean(1)
    if np.abs(co[tri[kept]].mean(1) - middle[source[kept]]).max() > 1e-4 or len(np.unique(source[kept])) != kept.sum():
        raise SystemExit('TRIM is not this high: a kept face is not where the high has it')

    def area(v, t):
        return np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1) / 2

    whole, closing = area(*high), area(co, tri[~kept]).sum()
    off = np.ones(len(whole), bool)
    off[source[kept]] = False
    return (co, tri), {'file': Path(path).name, 'faces_off': int(off.sum()), 'area_off_cm2': round(float(whole[off].sum()) * 1e4, 1), 'area_off_share': round(float(whole[off].sum() / whole.sum()), 4),
                       'closing_faces': int((~kept).sum()), 'closing_area_cm2': round(float(closing) * 1e4, 1)}


# ---- the layout

def audit(work, name, co, tri, uv):
    """(some of the overlaps, the audit of the UV), at 4096 and against 20 px/cm."""
    document = toolbox.triangles(name, co, tri, uv=[{'name': 'UVMap', 'values': uv.astype(np.float32).reshape(-1, 2)}])
    found = toolbox.judge('uv.audit', work, document, '--resolution', 4096, '--density-floor', 20)['summary']['meshes'][0]
    return found['overlap_sample'], found['uv_validation']


def islands(tri, uv):
    """Number of the UV island of every face: faces that share a corner in the mesh and in the UV. Numbered as uv_region_unwrap.py does, by the face at the root."""
    at = np.round(uv.astype(np.float32).astype(float).reshape(-1, 2) * 1e6).astype(np.int64)
    _, first, same = np.unique(np.c_[tri.ravel(), at], axis=0, return_index=True, return_inverse=True)
    parent = list(range(len(tri)))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    owner = first[same.ravel()] // 3                    # the first face that has this corner
    face = np.repeat(np.arange(len(tri)), 3)
    for f, o in zip(face[owner != face].tolist(), owner[owner != face].tolist()):
        parent[root(f)] = root(o)
    return np.unique([root(i) for i in range(len(tri))], return_inverse=True)[1]


def covering(uv, size):
    """The face in every pixel of the layout, -1 where there is none, the first row at the top. Where two meet, the later one."""
    p = uv * size
    lo, hi = np.maximum(np.floor(p.min(1)).astype(int), 0), np.minimum(np.ceil(p.max(1)).astype(int), size - 1)
    (ax, ay), (bx, by), (cx, cy) = p.transpose(1, 2, 0)
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    wide, tall = np.maximum(hi - lo + 1, 0).T
    use = np.flatnonzero((np.abs(d) >= 1e-12) & (wide * tall > 0))
    many = (wide * tall)[use]
    out = np.full(size * size, -1)
    for group in np.split(use, np.flatnonzero(np.diff(np.cumsum(many) // 2_000_000)) + 1):      # in order, about two million pixels at a time
        n = (wide * tall)[group]
        f = np.repeat(group, n)
        step = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        x, y = lo[f, 0] + step % wide[f], lo[f, 1] + step // wide[f]
        a = ((by - cy)[f] * (x + .5 - cx[f]) + (cx - bx)[f] * (y + .5 - cy[f])) / d[f]
        b = ((cy - ay)[f] * (x + .5 - cx[f]) + (ax - cx)[f] * (y + .5 - cy[f])) / d[f]
        on = (a >= -1e-3) & (b >= -1e-3) & (1 - a - b >= -1e-3)
        np.maximum.at(out, ((size - 1 - y) * size + x)[on], f[on])
    return out.reshape(size, size)


def layout(uv, colour, island, size=LAYOUT):
    """The ID map (`colour`: one per face, bytes), and the same with a white line where an island ends."""
    face = covering(uv, size)
    plain = np.where((face >= 0)[..., None], colour[face], 0).astype(np.uint8)
    isl = np.where(face >= 0, island[face], -1)
    edge = np.zeros((size, size), bool)
    edge[:-1] |= isl[1:] != isl[:-1]
    edge[:, :-1] |= isl[:, 1:] != isl[:, :-1]
    lined = plain.copy()
    lined[edge & (isl >= 0)] = 255
    return plain, lined


# ---- the check pictures

def checker():
    """Squares of 8 texels in a sheet of 1024, tinted by their row and column; linear light, the first row at the bottom of the UV."""
    row, column = np.indices((1024, 1024)) // 8
    v = ((row + column) % 2) * .55 + .25
    seen = np.stack([v, v * (.6 + .4 * ((row // 8) % 2)), v * (.6 + .4 * ((column // 8) % 2))], 2)
    return np.where(seen <= .04045, seen / 12.92, ((seen + .055) / 1.055) ** 2.4).astype(np.float32)


def view_table(co, table):
    """{name: (toward the viewer, centre, width)}: the turnaround of the low stage and the close looks of VIEWS.json."""
    lo, hi = co.min(0), co.max(0)
    mid, wide = (lo + hi) / 2, float((hi - lo).max()) * 1.1
    views = {k: (d, mid, wide) for k, d in {'left': (1, 0, .1), 'top': (0, -.02, 1), 'bottom': (0, -.3, -1), **VIEWS}.items()}
    for name, (az, el, at, width) in table.items():
        if at is not None:
            a, e = np.radians([az, el])
            views[name] = (np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)), np.array(at, float), width
    return views


def studio(n):
    """What the lamps give to every normal, seen from the camera: light, which takes the colour of the surface, and shine, which is added."""
    light, shine = np.full(len(n), DARK, np.float32), np.zeros(len(n), np.float32)
    for way, strong, glint, round_it in LAMPS:
        way = eyes.unit(np.array(way))
        light += strong / (1 + round_it) * np.maximum(n @ way.astype(np.float32) + np.float32(round_it), 0)
        shine += glint * np.maximum(n @ eyes.unit(way + [0, 0, 1]).astype(np.float32), 0) ** np.float32(28.3)
    return light, shine


def pictures(low, uv, colour, tint, view, sheet):
    """One view three times: ID colours in light, islands in flat colours, checker in light. `colour`, `tint`: linear, one per face."""
    co, normal, tri = low
    direction, at, width = view
    d = eyes.unit(np.array(direction, float))
    up = eyes.unit(np.array([0, 0, 1]) - d * d[2])
    frame = np.stack([np.cross(up, d), up, d], 1)
    size = round(PIXELS * FINE)
    q = (co - at) @ frame * [size / width, -size / width, 1] + [size / 2 - .5, size / 2 - .5, 0]
    face, _, wa, wb = eyes.nearest(q, tri, size)
    seen = np.flatnonzero(face >= 0)
    face, wa, wb = face[seen], wa[seen, None], wb[seen, None]

    def mixed(corners):
        return corners[:, 0] * wa + corners[:, 1] * wb + corners[:, 2] * (1 - wa - wb)

    n = eyes.unit(mixed((normal @ frame).astype(np.float32)[tri[face]]))
    n *= np.where(n[:, 2:] < 0, np.float32(-1), np.float32(1))      # the inside of a thin sheet is lit like its outside
    light, shine = studio(n)
    column, row = (np.floor(mixed(uv[face]) * 1024).astype(int) % 1024).T
    for kind, rgb in (('id-lit', colour[face] * light[:, None] + shine[:, None]), ('regions', tint[face]), ('checker', sheet[row, column] * light[:, None] + shine[:, None])):
        image = np.full((size * size, 3), .18, np.float32)
        image[seen] = rgb
        image = cv2.GaussianBlur(image.reshape(size, size, 3), (0, 0), EDGE * FINE)
        image = cv2.resize(image, (PIXELS, PIXELS), interpolation=cv2.INTER_AREA)
        yield kind, SHOWN[(np.clip(image, 0, 1) * 65535).astype(np.uint16)]


# ----

def main():
    packed, high_path, node, legend, stage, name, material, table, *rest = sys.argv[1:]
    trim = next((a for a in rest if a.endswith('.npz')), None)
    shift = float(next((a for a in rest if a != trim), 0.))
    low_dir, review = Path(stage).resolve() / 'low', Path(stage).resolve() / 'review'
    for folder in (low_dir, review):
        folder.mkdir(parents=True, exist_ok=True)
    z, legend = dict(np.load(packed)), json.loads(Path(legend).read_text(encoding='utf-8'))
    table = json.loads(Path(table).read_text(encoding='utf-8'))
    document = low_from_packed.scene(z, legend, name, material, shift)
    mesh = document['meshes'][0]
    co, tri, uv = np.asarray(mesh['positions'], np.float32).astype(float), np.asarray(z['tri'], np.int64), np.asarray(z['uv'], float)
    mat, mats, rgb = np.asarray(mesh['attributes'][0]['values']), [layer['material'] for layer in legend['layers']], np.array([layer['rgb'] for layer in legend['layers']])
    island = islands(tri, uv)
    per = np.bincount(island)
    mixing = int((np.bincount(np.unique(np.c_[island, mat], axis=0)[:, 0]) > 1).sum())

    full = None
    with toolbox.working(low_dir / 'report.json') as work:
        high = high_arrays(high_path, node, work)
        low_counts = counts(co, tri)
        overlaps, audited = audit(work, name, co, tri, uv)
        there, back, counted = against(work, 'high', high, (co, tri), low_counts)
        if trim:
            left, trimmed = trimmed_high(trim, high)
            full = there, back, counted
            there, back, counted = against(work, 'trimmed', left, (co, tri), low_counts)

    plain, lined = layout(uv, rgb.astype(np.uint8)[mat], island)
    save(low_dir / 'id-map.png', plain)
    save(review / 'layout-id.png', lined)
    for kind in ('uzsource', 'blend'):
        low_from_packed.write(document, low_dir / f'low.{kind}')

    def mm(values, q):
        return round(float(np.percentile(values, q)), 3)

    charts = json.loads(str(z['report'])) if 'report' in z else {}
    report = {'schema': 'region-low-uv-v1', 'object': name, 'triangles': len(tri), 'vertices': len(co), 'texture_set_count': 1, 'texture_sets': [material],
              'materials': {n: int((mat == i).sum()) for i, n in enumerate(mats)},
              'region_uv': {'islands': len(per), 'uv_islands': len(per), 'islands_mixing_ids': mixing, 'micro_islands_1_3_tris': int((per < 4).sum()), 'one_triangle_islands': int((per == 1).sum()), 'pack_rotation': False,
                            'density': {q['name']: q['density'] for q in charts.get('parts', [])},
                            'id_note': 'the region of a low face is the material of its physical part; a material that is a region of the high inside another part comes from the baked ID',
                            'unwrap': charts.get('tool', 'not recorded'), 'charts': charts},
              'distance_low_to_high': {'p95_mm': mm(there, 95), 'max_mm': mm(there, 100)}, 'distance_high_to_low': {'p95_mm': mm(back, 95), 'max_mm': mm(back, 100)}, 'construction_counts': counted}
    if full:
        report |= {'measured_against': 'the high without the listed strands', 'trimmed': trimmed,
                   'against_the_full_high': {'distance_low_to_high_p95_mm': mm(full[0], 95), 'distance_high_to_low_p95_mm': mm(full[1], 95), 'slices_dropped': full[2]['slices_dropped']}}
    report['mesh'] = mesh_check.checked(co, tri, left if trim else high)
    report['uv_validation'] = audited
    (low_dir / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print('FINAL', len(tri), 'tris', len(per), 'islands', 'mixing', mixing, 'counts dropped', counted['slices_dropped'], 'low-high mm p95', mm(there, 95), 'max', mm(there, 100), 'high-low p95', mm(back, 95))
    if overlaps:
        print('OVERLAP_SAMPLE', overlaps)
    print('UV_VALIDATION', json.dumps(audited), flush=True)

    low, sheet = (co, eyes.smooth(co, tri), tri), checker()
    colour, tint = (rgb / 255).astype(np.float32)[mat], np.random.default_rng(3).uniform(.15, 1, (len(per), 3)).astype(np.float32)[island]

    def draw(view):
        for kind, image in pictures(low, uv.astype(np.float32), colour, tint, view[1], sheet):
            save(review / f'{kind}-{view[0]}.png', image)

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(draw, view_table(co, table).items()))


if __name__ == '__main__':
    main()
