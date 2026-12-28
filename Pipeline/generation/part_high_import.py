"""python Pipeline/generation/part_high_import.py --glb IN.glb --out ATTEMPT --name NAME --height-m H --images REF.png ... --views front ... [--preserve-transform] [--details JSON]
A generated GLB as the high of a piece, no point of the mesh moved against another one: one uniform size (HEIGHT_M high, centred) or, with --preserve-transform, the metres of the file.
Writes high/NAME.blend, high/high.npz (V: metres in the world, Z up; T), high/import-report.json (parts, bounds, counts by slices) and the clay views review/clay-*.png. Fit, pivot and
artistic acceptance stay open. Started by part_high_import_stage.py; takes the place of part_high_import_blender.py, which stays for the recipes that name it. Numpy on the processor and
export.blend of UzToolbox; no Blender. What was compared: Docs/analysis/blender-free/11-high-import.md."""
import argparse
import hashlib
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'Pipeline' / p) for p in ('creature', 'scene', 'qa')]
import eyes  # noqa: E402
import low_from_packed  # noqa: E402
import toolbox  # noqa: E402
from construction_counts import counts  # noqa: E402

VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'side': (1, 0, 0), 'three_quarter': (1, -1, 0)}
SIZE, FINE = 1200, 1.5                                  # side of a clay picture; it is drawn FINE times larger and made smaller
CLOSE = 900                                             # height of a close view
CLOSE_BY, FARTHER = (1, 2, 4, 8), (4, 8, 16, 32, 64)     # where something in the way of the light is looked for: pixels, and fours of pixels
SOFT = 3                                                # fours of pixels
# The light of the old pictures (`ref_match`, clay 0.38), fitted to them: its brightness by the normal seen from the camera (1, x, y, z, xy, yz, xz, xx - yy, 3zz - 1),
# first of the key, then of what comes from all round.
LIGHT = np.array([.3849, -.0227, -.0216, -.1845, -.031, .3528, -.031, -.0637, .1103, -.0176, -.0034, .0639, .1508, .0184, .0261, .0018, -.0546, -.06], np.float32)
AT_ONCE = 60_000_000                                  # triangles that are drawn at the same time, for the memory


# ---- the file

def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--glb', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--height-m', required=True, type=float)
    parser.add_argument('--images', required=True, nargs='+')
    parser.add_argument('--views', required=True, nargs='+', choices=VIEWS)
    parser.add_argument('--mirror-pair', action='store_true', help='not carried over: refused')
    parser.add_argument('--preserve-transform', action='store_true', help='a GLB already in its metre coordinates: no recentring or rescaling')
    parser.add_argument('--figure', action='store_true', help='a whole figure on its feet: soles at Z 0, hips over the origin, turned to face -Y')
    parser.add_argument('--details', type=json.loads, default=[], help='JSON list of close views: name, azimuth, elevation, width_m, at [x, y, z]')
    parser.add_argument('--count-triangles', type=int, default=0, help='taken and not needed: the whole mesh is counted in seconds')
    a = parser.parse_args(argv)
    if a.mirror_pair:
        parser.error('mirror-pair is not carried over: mirror the GLB first and give it as authored_glb')
    if not math.isfinite(a.height_m) or a.height_m <= 0:
        parser.error('height-m must be finite and positive')
    if not 1 <= len(a.images) <= 4 or len(a.images) != len(a.views):
        parser.error('Provide 1-4 images and the same number of views')
    if len(set(a.views)) != len(a.views):
        parser.error('Views must be distinct')
    if Path(a.name).name != a.name or a.name in ('.', '..'):
        parser.error('name must be a filename stem')
    for path in [a.glb, *a.images]:
        if not Path(path).is_file():
            parser.error(f'Missing input: {path}')
    return a


def placed(doc):
    """(node, its matrix in the world) of every object with a mesh, in the order of the file."""
    def walk(i, above):
        n = doc['nodes'][i]
        here = np.eye(4)
        if 'matrix' in n:
            here = np.array(n['matrix'], float).reshape(4, 4).T
        else:
            here[:3, :3] = eyes.turned(n.get('rotation', [0, 0, 0, 1])) * n.get('scale', [1, 1, 1])
            here[:3, 3] = n.get('translation', [0, 0, 0])
        here = above @ here
        if 'mesh' in n:
            yield i, here
        for c in n.get('children', []):
            yield from walk(c, here)

    for i in doc['scenes'][doc.get('scene', 0)]['nodes']:
        yield from walk(i, np.eye(4))


def whole(tri):
    """Which triangles have three points of their own and are not there a second time."""
    s = np.sort(tri, 1)
    good = (s[:, 0] != s[:, 1]) & (s[:, 1] != s[:, 2])
    key = np.zeros(len(s), np.uint64)
    for column in s.T:                                  # one number for each triangle in place of a sort over three columns
        key = (key ^ column.astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        key ^= key >> np.uint64(29)
    order = np.argsort(key, kind='stable')
    again = (key[order[1:]] == key[order[:-1]]) & (s[order[1:]] == s[order[:-1]]).all(1)
    good[order[1:][again]] = False
    return good


def free(name, taken):
    """The name, with a number when another one has it."""
    given, n = name, 0
    while given in taken:
        n += 1
        given = f'{name}.{n:03d}'
    taken.add(given)
    return given


def numbers(doc, blob, index):
    """An array of the file as real numbers; whole ones stand for 0 to 1 (UV)."""
    a = eyes.values(doc, blob, index)
    return a.astype(np.float32) if a.dtype.kind == 'f' else (a / np.iinfo(a.dtype).max).astype(np.float32)


def read(doc, blob):
    """The objects with a mesh as meshes of a document, in the world, Z up; and what of the file has no place there."""
    left, found, objects, data = [], [], set(), set()
    if doc.get('skins'):
        raise SystemExit('the GLB has a skeleton; a high is read without one')
    if doc.get('animations'):
        left.append('animations')
    for i, place in placed(doc):
        node = doc['nodes'][i]
        source = doc['meshes'][node['mesh']]
        called = source.get('name') or f'Mesh_{node["mesh"]}'
        points, normals, corners, slots, slot_of, layers, count = [], [], [], [], [], [], 0
        for part in source['primitives']:
            if part.get('mode', 4) != 4:
                raise SystemExit(f'{called}: only triangles are read here')
            if part.get('targets'):
                raise SystemExit(f'{called}: blend shapes are not read here')
            has = part['attributes']
            left += [f'mesh {called}: {k}' for k in has if k not in ('POSITION', 'NORMAL') and not k.startswith('TEXCOORD_')]
            p = eyes.values(doc, blob, has['POSITION'])
            if p.dtype != np.float32:
                raise SystemExit(f'{called}: points that are no 32-bit numbers are not read here')
            t = eyes.values(doc, blob, part['indices']).reshape(-1, 3).astype(np.int64) if 'indices' in part else np.arange(len(p)).reshape(-1, 3)
            if len(t) and t.max() >= len(p):
                raise SystemExit(f'{called}: a triangle names a point that is not there')
            used = np.zeros(len(p), bool)
            used[t] = True
            points.append(p[used])
            normals.append(numbers(doc, blob, has['NORMAL'])[used] if 'NORMAL' in has else None)
            corners.append((np.cumsum(used) - 1)[t] + count)
            layers.append([numbers(doc, blob, has[k])[t.ravel()] for k in sorted(has) if k.startswith('TEXCOORD_')])
            material = part.get('material')
            if material not in slots:
                slots.append(material)
            slot_of.append(np.full(len(t), slots.index(material), np.uint32))
            count += int(used.sum())
        if not count:
            continue
        points, corners, slot_of = np.concatenate(points).astype(float), np.concatenate(corners), np.concatenate(slot_of)
        turn = eyes.TO_GLB.T @ place[:3, :3]
        mesh = {'name': free(called, data), 'node': free(node.get('name') or called, objects), 'positions': points @ turn.T + eyes.TO_GLB.T @ place[:3, 3]}
        good = whole(corners)
        if not good.all():
            left.append(f'mesh {called}: {int((~good).sum())} triangles without three points of their own, or there twice')
        around = [0, 1, 2]
        if np.linalg.det(turn) < 0:                     # mirrored by its object: turned round, or its inside would be its outside
            around = [0, 2, 1]
        mesh['corners'] = corners[good][:, around]
        mesh['face_materials'] = slot_of[good]
        mesh['materials'] = [] if slots == [None] else slots
        if None in slots and len(slots) > 1:
            raise SystemExit(f'{called}: only a part of it has a material')
        if any(n is not None for n in normals):
            if any(n is None for n in normals):
                raise SystemExit(f'{called}: only a part of it has normals')
            mesh['vertex_normals'] = eyes.unit(np.concatenate(normals) @ np.linalg.inv(turn))
        mesh['face_smooth'] = np.full(len(mesh['corners']), 'vertex_normals' in mesh, np.uint8)
        many = {len(one) for one in layers}
        if len(many) > 1:
            raise SystemExit(f'{called}: its parts have different UV layers')
        mesh['uv'] = [{'name': 'UVMap' + (f'.{k:03d}' if k else ''), 'values': (np.concatenate([one[k] for one in layers]).reshape(-1, 3, 2)[good][:, around].reshape(-1, 2) * [1, -1] + [0, 1]).astype(np.float32)}
                      for k in range(many.pop())]
        found.append(mesh)
    return found, left


def materials(doc, blob, folder):
    """The materials of the file as a document holds them; their pictures are written into `folder`/textures. And what is left out."""
    out, left, taken, files = [], [], set(), {}

    def picture(of, name):
        index = doc['textures'][of['index']].get('source')
        if index is None:
            raise SystemExit(f'material {name}: a picture in a form that is not read here')
        if of.get('texCoord'):
            left.append(f'material {name}: a picture on the second UV')
        if of.get('extensions'):
            left.append(f'material {name}: {", ".join(of["extensions"])}')
        if index not in files:
            image = doc['images'][index]
            if 'bufferView' not in image:
                raise SystemExit(f'material {name}: a picture that is not in the GLB')
            view = doc['bufferViews'][image['bufferView']]
            start = view.get('byteOffset', 0)
            stem = ''.join(c if c.isalnum() or c in '-_' else '_' for c in Path(image.get('name') or f'Image_{index}').stem)
            files[index] = 'textures/' + free(stem, {Path(f).stem for f in files.values()}) + {'image/png': '.png', 'image/jpeg': '.jpg'}[image['mimeType']]
            (folder / 'textures').mkdir(exist_ok=True)
            (folder / files[index]).write_bytes(blob[start:start + view['byteLength']])
        return files[index]

    for i, m in enumerate(doc.get('materials', [])):
        name = free(m.get('name') or f'Material_{i}', taken)
        pbr = m.get('pbrMetallicRoughness', {})
        colour, light = pbr.get('baseColorFactor', [1, 1, 1, 1]), m.get('emissiveFactor', [0, 0, 0])
        made = {'name': name, 'base_color': colour[:3], 'metallic': pbr.get('metallicFactor', 1.), 'roughness': pbr.get('roughnessFactor', 1.), 'two_sided': bool(m.get('doubleSided'))}
        if any(light):
            made.update(emissive_color=light, emissive_factor=1.)
        for key, where, factor in (('base_color_map', pbr.get('baseColorTexture'), colour), ('orm_map', pbr.get('metallicRoughnessTexture'), [made['metallic'], made['roughness']]),
                                   ('normal_map', m.get('normalTexture'), [(m.get('normalTexture') or {}).get('scale', 1)]), ('emissive_map', m.get('emissiveTexture'), light)):
            if where:
                made[key] = picture(where, name)
                if any(f != 1 for f in factor):
                    left.append(f'material {name}: the factor {factor} on its {key}')
        shade = m.get('occlusionTexture')
        if shade and shade['index'] != pbr.get('metallicRoughnessTexture', {}).get('index'):
            left.append(f'material {name}: its occlusion')
        if m.get('alphaMode') == 'MASK' and 'base_color_map' in made:
            made['alpha_cutoff'] = m.get('alphaCutoff', .5)
        elif m.get('alphaMode', 'OPAQUE') != 'OPAQUE':
            left.append(f'material {name}: its transparency')
        if m.get('extensions'):
            left.append(f'material {name}: {", ".join(m["extensions"])}')
        out.append(made)
    return out, left


def digest(mesh):
    """Points, corners, slots and UV as they lie in the .blend: `geometry_digest` of part_high_import_blender.py gives the same for the object there."""
    found = hashlib.sha256()
    for values, kind in ((mesh['positions'], np.float32), (mesh['corners'], np.int32), (mesh['face_materials'], np.int32), *((layer['values'], np.float32) for layer in mesh['uv'])):
        found.update(np.ascontiguousarray(values, kind).tobytes())
    return found.hexdigest()


# ---- the clay pictures

def ground(rows):
    """The backdrop, light at the bottom, one colour per row; linear light, blue first."""
    at = 1 - (np.arange(rows) + .5) / rows
    seen = np.stack([np.interp(at, (0, .5, 1), c) for c in ((169, 148, 150), (164, 142, 145), (163, 141, 144))], 1) / 255
    return ((seen + .055) / 1.055) ** 2.4


def rising(near, steps):
    """How high what stands round a pixel rises above it, in 8 directions of the picture, the first to the right and then upward: the sine of the angle, 0 where it is open.
    `near`: how near to the viewer each pixel lies, in pixels; -inf where nothing is. `steps`: how far it looks, in pixels."""
    (rows, columns), out = near.shape, []
    for turn in np.arange(8) * np.pi / 4:
        top = np.zeros_like(near)
        for step in steps:
            across, down = round(step * np.cos(turn)), round(-step * np.sin(turn))
            if step + 1 >= min(near.shape):
                break
            here = slice(max(-down, 0), rows - max(down, 0)), slice(max(-across, 0), columns - max(across, 0))
            there = slice(max(down, 0), rows + min(down, 0)), slice(max(across, 0), columns + min(across, 0))
            rise = near[there] - near[here]
            rise *= np.float32(1 / math.hypot(across, down))
            np.fmax(top[here], rise, out=top[here])     # no number where both are empty
        top[np.isinf(near)] = 0
        out.append(top / np.sqrt(1 + top * top))
    return out


def horizons(near):
    """`rising` close by, pixel for pixel, and farther away on every 4th pixel and softened: thin teeth and hooks would throw copies of themselves on what lies behind them."""
    coarse = near[::4, ::4] / 4
    there = np.isfinite(coarse).astype(np.float32)
    weight = np.maximum(cv2.GaussianBlur(there, (0, 0), SOFT), 1e-3)
    size = near.shape[::-1]
    return np.stack([np.maximum(a, cv2.resize(cv2.GaussianBlur(b * there, (0, 0), SOFT) / weight, size, interpolation=cv2.INTER_LINEAR)) for a, b in zip(rising(near, CLOSE_BY), rising(coarse, FARTHER))])


def struck(co, normal, flat, tri, toward, at, width, size):
    """The pixels of a view that show the mesh, and how the light meets them there: a row of 18 numbers, what LIGHT is multiplied with."""
    up = eyes.unit(np.array([0, 0, 1]) - toward * toward[2])
    frame = np.stack([np.cross(up, toward), up, toward], 1)
    q = (co - at) @ frame * (np.array([1, -1, 1]) * size / width) + [size / 2 - .5, size / 2 - .5, 0]
    face, near, wa, wb = eyes.nearest(q, tri, size)
    seen = np.flatnonzero(face >= 0)
    face, wa, wb = face[seen], wa[seen, None], wb[seen, None]
    a, b, c = tri[face].T
    n = normal[a] * wa + normal[b] * wb + normal[c] * (1 - wa - wb)
    own = flat[face]
    n[own] = np.cross(co[b[own]] - co[a[own]], co[c[own]] - co[a[own]])
    x, y, z = (eyes.unit(n @ frame) * np.where((n @ toward)[:, None] < 0, -1, 1)).astype(np.float32).T      # the inside of a thin sheet is lit like its outside
    row, column = np.divmod(seen, size)
    top, left = row.min(initial=size), column.min(initial=size)
    with np.errstate(invalid='ignore'):
        rise = horizons(near.reshape(size, size)[top:row.max(initial=0) + 1, left:column.max(initial=0) + 1].astype(np.float32))[:, row - top, column - left]
    key = np.clip(1.05 - (rise[1] / 4 + rise[2] / 2 + rise[3] / 4), 0, .9) / .9                             # the key stands above the camera: what rises there takes it away, softly
    key, around = key * key * (3 - 2 * key), 1 - rise.mean(0)
    form = np.stack([np.ones_like(x), x, y, z, x * y, y * z, x * z, x * x - y * y, 3 * z * z - 1], 1)
    return seen, np.concatenate([form * key[:, None], form * around[:, None]], 1)


def clay(co, normal, flat, tri, toward, at, width, rows=SIZE):
    """One view (bytes, blue first): `at` in the middle, `width` metres across, no perspective. `flat`: for each triangle, whether it shows its own normal and not those of its points."""
    size = round(SIZE * FINE)
    seen, light = struck(co, normal, flat, tri, toward, at, width, size)
    shown = round(rows * FINE)
    above = (size - shown) // 2
    image = np.repeat(np.pad(ground(shown), ((above, size - shown - above), (0, 0)), 'edge')[:, None], size, 1).astype(np.float32).reshape(-1, 3)
    image[seen] = np.maximum(light @ LIGHT, .002)[:, None]
    image = cv2.resize(image.reshape(size, size, 3), (SIZE, SIZE), interpolation=cv2.INTER_AREA)[(SIZE - rows) // 2:(SIZE + rows) // 2]
    return (low_from_packed.srgb(np.clip(image, 0, 1)) * 255).round().astype(np.uint8)


def framed(co, toward):
    """(toward the viewer, middle, width) of a view that shows everything, with a tenth of it free."""
    d = eyes.unit(np.array(toward, float))
    frame = np.stack([np.cross([0, 0, 1], d), [0, 0, 1], d], 1)
    q = co @ frame
    lo, hi = q.min(0), q.max(0)
    return d, frame @ ((lo + hi) / 2), float((hi - lo)[:2].max()) / .9


def close(detail):
    """The same of a close view: azimuth 0 is the front (-Y), 90 the +X side; width_m is the width of the picture."""
    a, e = math.radians(detail['azimuth']), math.radians(detail['elevation'])
    return np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]), np.array(detail['at'], float), detail['width_m']


# ----

def standing(co, height):
    """Of a figure of that height with its lowest point at 0: the middle of its hips in X and Y, and if it looks to +Y (its head reaches further to that side)."""
    band = co[(co[:, 2] > .50 * height) & (co[:, 2] < .56 * height)]
    if not len(band):
        raise ValueError('No points at the height of the hips')
    band = band[np.abs(band[:, 0] - np.median(band[:, 0])) < .2]        # without the hands beside them
    at = (band[:, :2].min(0) + band[:, :2].max(0)) / 2
    head = co[co[:, 2] > .90 * height, 1] - at[1]
    return at, bool(abs(head.min()) <= abs(head.max()))


def main(argv=None):
    a = arguments(argv)
    out = Path(a.out).resolve()
    high, review = out / 'high', out / 'review'
    blend, report_path = high / f'{a.name}.blend', high / 'import-report.json'
    if blend.exists() or report_path.exists():
        raise FileExistsError('Existing import output; use a new attempt directory')
    high.mkdir(parents=True, exist_ok=True)
    review.mkdir(parents=True, exist_ok=True)
    doc, blob = eyes.load(a.glb)
    meshes, left = read(doc, blob)
    if not meshes:
        raise ValueError('GLB has no nonempty meshes')
    ends = np.array([(m['positions'].min(0), m['positions'].max(0)) for m in meshes])
    if not np.isfinite(ends).all():
        raise ValueError('Nonfinite geometry')
    lo, hi = ends[:, 0].min(0), ends[:, 1].max(0)
    if hi[2] - lo[2] <= 1e-8:
        raise ValueError('Cannot normalize zero height')
    scale, centre = (1., np.zeros(3)) if a.preserve_transform else (a.height_m / float(hi[2] - lo[2]), (lo + hi) / 2)
    height = float(hi[2] - lo[2]) if a.preserve_transform else a.height_m
    turned = False
    if a.figure:
        centre = np.array([centre[0], centre[1], lo[2]])
        at, turned = standing((np.concatenate([m['positions'] for m in meshes]) - centre) * scale, height)
        centre = centre + [*at / scale, 0]
    turn = np.array([-1, -1, 1]) if turned else np.ones(3)
    for m in meshes:
        m['positions'] = ((m['positions'] - centre) * scale * turn).astype(np.float32).astype(float)        # as exact as they are stored
        if 'vertex_normals' in m:
            m['vertex_normals'] = m['vertex_normals'] * turn
    slots, more = materials(doc, blob, high)
    document = {**toolbox.triangles(a.name, meshes[0]['positions'], meshes[0]['corners']), 'materials': slots, 'meshes': [{**m, 'corners': m['corners'].astype(np.uint32)} for m in meshes]}
    with toolbox.working(blend) as work:
        made, written = toolbox.call('export.blend', work, f'{a.name}.blend', '--relative-pictures', input=document)
        os.replace(made, blend)

    first = np.cumsum([0] + [len(m['positions']) for m in meshes])
    co, tri = np.concatenate([m['positions'] for m in meshes]), np.concatenate([m['corners'] + n for m, n in zip(meshes, first)])
    np.savez(high / 'high.npz', V=co.astype(np.float32), T=tri.astype(np.int32))
    counted = counts(co, tri)
    refs = dict(zip(a.views, a.images))
    views = {f'clay-{name}.png': (*framed(co, d), SIZE) for name, d in VIEWS.items()} | {f'clay-detail-{d["name"]}.png': (*close(d), CLOSE) for d in a.details}
    normal = np.concatenate([m.get('vertex_normals', np.zeros_like(m['positions'])) for m in meshes])
    flat = np.concatenate([np.full(len(m['corners']), 'vertex_normals' not in m) for m in meshes])

    def draw(view):
        name, seen = view
        (review / name).write_bytes(cv2.imencode('.png', clay(co, normal, flat, tri, *seen))[1].tobytes())

    with ThreadPoolExecutor(max(1, min(6, AT_ONCE // len(tri)))) as pool:
        list(pool.map(draw, views.items()))
    report = {'status': 'pass', 'status_scope': 'Mechanical import and review-image creation only', 'artistic_status': 'pending', 'fit_status': 'pending', 'pivot_status': 'pending_fit',
              'mirror_pair': None, 'glb': str(Path(a.glb).resolve()), 'blend': str(blend), 'arrays': str(high / 'high.npz'),
              'normalisation': {'uniform_scale': scale, 'raw_dimensions': (hi - lo).tolist(), 'height_m': height, 'preserved_transform': a.preserve_transform,
                                'physical_scale_status': 'authored metres' if a.preserve_transform else 'provisional', 'turned_to_minus_y': turned,
                                'orientation': 'soles at 0, hips over the origin, face to -Y' if a.figure else 'Imported orientation retained; not anatomically inferred'},
              'components': [{'name': m['node'], 'vertices': len(m['positions']), 'triangles': len(m['corners']), 'materials': [slots[i]['name'] for i in m['materials']], 'local_geometry_uv_digest': digest(m)}
                             for m in meshes],
              'bbox_m': {'min': co.min(0).tolist(), 'max': co.max(0).tolist()}, 'construction_counts': counted,
              'renders': {view: {'render': str(review / f'clay-{view}.png'), 'image': refs.get(view)} for view in VIEWS},
              'detail_renders': [{'name': d['name'], 'render': str(review / f'clay-detail-{d["name"]}.png')} for d in a.details],
              'render_standard': 'clay on the processor, in the light of ref_match', 'device': 'CPU', 'not_carried': left + more + written.get('notes', [])}
    report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('PART_HIGH_IMPORT', json.dumps({'blend': str(blend), 'components': len(meshes)}))


if __name__ == '__main__':
    main()
