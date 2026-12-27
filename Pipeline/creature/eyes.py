"""Two eye spheres, separate objects, set into a high. python Pipeline/creature/eyes.py BODY.glb OUT.glb PICKS.json VIEW_DIR
PICKS: {"radius": m, "out": m the sphere stands out of the surface at the pick, "at": [x,y,z] and "width" of the views the pixels were read in (square, camera level at az -A and A; "az": A, 75 if left out), "size": px, "R": [u,v], "L": [u,v]}; optional per eye: "out_L": m, "look_L": [x,y,z] when the skin round the socket is too rough to give the direction, "middle_L": [x,y,z] when the middle of the ball is known (a sphere fitted to a sculpted eyeball)
R is the animal's right eye (view from az -A), L its left. The body is not touched. The front of the sphere (local +Z, where the pupil goes) looks away from the socket, almost level. OUT with "eyes" in its file name holds only the two spheres, any other name BODY.glb with its materials and the two spheres. What was placed is written into PICKS. The four pictures (eye-R, eye-front, eye-L, eye-tq) are for looking at. Numpy on the processor, no Blender. Examples: Docs/Creatures/Animals/Farm-Animals/eyes-Ox.json, eyes-Cow.json."""
import json
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

SEGMENTS, RINGS = 48, 24
PIXELS, FINE = 700, 1.5                                 # side of a picture; it is drawn FINE times larger and made smaller
TO_GLB = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)      # our frame (Z up) -> the frame of a GLB (Y up)
TYPES = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
WIDTHS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-30)


# ---- GLB

def load(path):
    """The JSON of a GLB and its block of data."""
    data = Path(path).read_bytes()
    if data[:4] != b'glTF':
        raise SystemExit(f'{path}: not a GLB')
    n = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + n])
    if doc.get('extensionsRequired'):
        raise SystemExit(f'{path}: needs {doc["extensionsRequired"]}, which is not read here')
    return doc, bytearray(data[28 + n:])


def save(path, doc, blob):
    blob = bytes(blob) + bytes(-len(blob) % 4)
    doc['buffers'] = [{'byteLength': len(blob)}]
    head = json.dumps(doc).encode()
    head += b' ' * (-len(head) % 4)
    Path(path).write_bytes(struct.pack('<4sIIII', b'glTF', 2, 28 + len(head) + len(blob), len(head), 0x4E4F534A) + head
                           + struct.pack('<II', len(blob), 0x4E4942) + blob)


def values(doc, blob, index):
    a = doc['accessors'][index]
    if 'sparse' in a or 'bufferView' not in a:
        raise SystemExit('a sparse accessor is not read here')
    view, kind, width = doc['bufferViews'][a['bufferView']], np.dtype(TYPES[a['componentType']]), WIDTHS[a['type']]
    start, step = view.get('byteOffset', 0) + a.get('byteOffset', 0), view.get('byteStride', kind.itemsize * width)
    return np.ndarray((a['count'], width), kind, blob, start, (step, kind.itemsize)).copy()


def store(doc, blob, a, kind):
    """One more array in the file; its number."""
    index = kind == 'SCALAR'
    a = np.ascontiguousarray(a, '<u4' if index else '<f4')
    blob.extend(bytes(-len(blob) % 4))
    doc.setdefault('bufferViews', []).append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': a.nbytes, 'target': 34963 if index else 34962})
    blob.extend(a.tobytes())
    ends = {'min': a.min(0).tolist(), 'max': a.max(0).tolist()} if kind == 'VEC3' else {}
    doc.setdefault('accessors', []).append({'bufferView': len(doc['bufferViews']) - 1, 'componentType': 5125 if index else 5126, 'count': len(a), 'type': kind, **ends})
    return len(doc['accessors']) - 1


def turned(q):
    """The matrix of a quaternion x, y, z, w."""
    x, y, z, w = unit(np.asarray(q, float))
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def quaternion(m):
    """x, y, z, w of a rotation: the eigenvector that the turned axes have in common."""
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0],
                  [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], np.trace(m)]])
    q = np.linalg.eigh(k)[1][:, -1]
    return q if q[3] >= 0 else -q


def body_of(doc, blob):
    """The first object with a mesh: its node, and its points and their normals (metres, Z up, in place) and triangles. Normals that the file lacks are added to it, so that the body is shown smooth."""
    def walk(i, above):
        n = doc['nodes'][i]
        here = np.eye(4)
        if 'matrix' in n:
            here = np.array(n['matrix'], float).reshape(4, 4).T
        else:
            here[:3, :3] = turned(n.get('rotation', [0, 0, 0, 1])) * n.get('scale', [1, 1, 1])
            here[:3, 3] = n.get('translation', [0, 0, 0])
        here = above @ here
        if 'mesh' in n:
            return i, here
        return next(filter(None, (walk(c, here) for c in n.get('children', []))), None)

    found = next(filter(None, (walk(i, np.eye(4)) for i in doc['scenes'][doc.get('scene', 0)]['nodes'])), None)
    if not found:
        raise SystemExit('no mesh in the GLB')
    node, m = found
    points, normals, corners, count = [], [], [], 0
    for part in doc['meshes'][doc['nodes'][node]['mesh']]['primitives']:
        if part.get('mode', 4) != 4:
            raise SystemExit('only triangles are read here')
        p = values(doc, blob, part['attributes']['POSITION']).astype(float)
        t = values(doc, blob, part['indices']).reshape(-1, 3).astype(np.int64) if 'indices' in part else np.arange(len(p)).reshape(-1, 3)
        if 'NORMAL' not in part['attributes']:
            part['attributes']['NORMAL'] = store(doc, blob, smooth(p, t), 'VEC3')
        points.append(p)
        normals.append(values(doc, blob, part['attributes']['NORMAL']))
        corners.append(t + count)
        count += len(p)
    return node, (np.concatenate(points) @ m[:3, :3].T + m[:3, 3]) @ TO_GLB, unit(np.concatenate(normals) @ np.linalg.inv(m[:3, :3])) @ TO_GLB, np.concatenate(corners)


# ---- the eyes

def level(az):
    """Toward the viewer, and to the right in the picture, of a level camera at this angle."""
    a = np.radians(az)
    return np.array([np.sin(a), -np.cos(a), 0]), np.array([np.cos(a), np.sin(a), 0])


def first_hit(v, t, origins, d):
    """Rays from `origins` along -d, all with one direction: (depth along d of the nearest hit or nan, normal of the face it hits). The mesh is seen along the rays, where a ray is a point and a hit is a triangle round it."""
    across = unit(np.cross([0, 0, 1], d))
    frame = np.stack([across, np.cross(d, across), d], 1)
    p, o = v @ frame, np.asarray(origins) @ frame
    lo, hi = o[:, :2].min(0), o[:, :2].max(0)
    x, y = p[:, 0][t], p[:, 1][t]
    near = np.flatnonzero((x.max(1) >= lo[0]) & (x.min(1) <= hi[0]) & (y.max(1) >= lo[1]) & (y.min(1) <= hi[1]))
    a, b, c = (p[t[near, i]] for i in range(3))
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    flat = np.abs(area) < 1e-18                          # seen from its edge: no ray meets it
    area = np.where(flat, 1, area)
    depth, normal = np.full(len(o), np.nan), np.zeros((len(o), 3))
    for k, q in enumerate(o):
        s = ((c[:, 0] - b[:, 0]) * (q[1] - b[:, 1]) - (c[:, 1] - b[:, 1]) * (q[0] - b[:, 0])) / area
        r = ((a[:, 0] - c[:, 0]) * (q[1] - c[:, 1]) - (a[:, 1] - c[:, 1]) * (q[0] - c[:, 0])) / area
        z = s * a[:, 2] + r * b[:, 2] + (1 - s - r) * c[:, 2]
        met = np.flatnonzero(~flat & (s >= -1e-9) & (r >= -1e-9) & (s + r <= 1 + 1e-9) & (z <= q[2]))
        if len(met):
            best = met[np.argmax(z[met])]
            face = v[t[near[best]]]
            depth[k], normal[k] = z[best], unit(np.cross(face[1] - face[0], face[2] - face[0]))
    return depth, normal


def place(v, t, p):
    """{side: (middle of the ball, direction it looks to)}"""
    placed = {}
    for side, sign in (('R', -1), ('L', 1)):
        d, right = level(sign * p.get('az', 75))
        up, r, scale = np.array([0, 0, 1.]), p['radius'], p['width'] / p['size']
        o = np.array(p['at'], float) + right * (p[side][0] - p['size'] / 2) * scale + up * (p['size'] / 2 - p[side][1]) * scale + d * 3
        round_it = [o + (right * x + up * y) * r * .8 for x in (-1, 0, 1) for y in (-1, 0, 1)]      # the fifth is the pick itself
        depth, normal = first_hit(v, t, round_it, d)
        look = np.array(p[f'look_{side}'], float) if f'look_{side}' in p else normal.sum(0) * [1, 1, .3]
        if not np.linalg.norm(look):
            raise SystemExit(f'eye {side}: the pick {p[side]} does not lie on the body')
        look = unit(look)
        if f'middle_{side}' in p:
            middle = np.array(p[f'middle_{side}'], float)
        elif np.isnan(depth[4]):
            raise SystemExit(f'eye {side}: the pick {p[side]} does not lie on the body')
        else:
            middle = o + d * (depth[4] - o @ d) - look * (r - p.get(f'out_{side}', p['out']))
        placed[side] = middle, look
    return placed


def pose(look):
    """The axes of the ball as columns: Z looks ahead, X is level, Y as upright as it can be."""
    level_x = np.cross([0, 0, 1], look)
    x = unit(level_x) if np.linalg.norm(level_x) > 1e-6 else np.array([1., 0, 0])
    return np.stack([x, np.cross(look, x), look], 1)


def ball(radius):
    """Points, normals, UV and triangles of a sphere round 0 with its poles on Z. u goes round, v from the back pole (0) to the front one (1); the column u = 1 stands beside u = 0."""
    i, j = np.meshgrid(np.arange(RINGS + 1), np.arange(SEGMENTS + 1), indexing='ij')
    polar, turn = np.pi * i / RINGS, 2 * np.pi * (j % SEGMENTS) / SEGMENTS - np.pi
    ring = np.where(i % RINGS, np.sin(polar), 0)
    n = np.stack([ring * np.cos(turn), ring * np.sin(turn), np.cos(polar)], -1).reshape(-1, 3)
    pole = (i % RINGS == 0) * .5                          # a point of the pole belongs to one triangle, in whose middle it lies
    uv = np.stack([(j + pole) / SEGMENTS, 1 - i / RINGS], -1).reshape(-1, 2)
    a = (i * (SEGMENTS + 1) + j)[:-1, :-1]
    b, c, e = a + SEGMENTS + 1, a + SEGMENTS + 2, a + 1
    t = np.concatenate([np.stack([a, b, c], -1)[:-1].reshape(-1, 3), np.stack([a, c, e], -1)[1:].reshape(-1, 3)])
    used, t = np.unique(t, return_inverse=True)
    return n[used] * radius, n[used], uv[used], t.reshape(-1, 3)


def add_ball(doc, blob, name, shape, middle, axes):
    p, n, uv, t = shape
    where = {'POSITION': store(doc, blob, p @ TO_GLB.T, 'VEC3'), 'NORMAL': store(doc, blob, n @ TO_GLB.T, 'VEC3'), 'TEXCOORD_0': store(doc, blob, uv * [1, -1] + [0, 1], 'VEC2')}
    doc.setdefault('meshes', []).append({'name': name, 'primitives': [{'attributes': where, 'indices': store(doc, blob, t.ravel(), 'SCALAR')}]})
    doc.setdefault('nodes', []).append({'name': name, 'mesh': len(doc['meshes']) - 1, 'translation': (TO_GLB @ middle).tolist(), 'rotation': quaternion(TO_GLB @ axes @ TO_GLB.T).tolist()})
    doc['scenes'][doc.get('scene', 0)]['nodes'].append(len(doc['nodes']) - 1)


# ---- the pictures

def smooth(v, t):
    """One normal per point, every face counted by its angle there."""
    f = v[t]
    n = unit(np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]))
    e = unit(np.roll(f, -1, 1) - f)
    angle = np.arccos(np.clip(-(e * np.roll(e, 1, 1)).sum(-1), -1, 1))
    out = np.stack([np.bincount(t.ravel(), (angle * n[:, None, i]).ravel(), len(v)) for i in range(3)], 1)
    return unit(out)


def nearest(q, t, size):
    """What stands in front in every pixel of a square picture: triangle (-1: none), depth, weights of its first two corners. q: across, down (pixels) and toward the viewer."""
    z, face = np.full(size * size, -np.inf), np.full(size * size, -1)
    wa, wb = np.zeros((2, size * size), np.float32)
    ends = [[g(g(c[t[:, 0]], c[t[:, 1]]), c[t[:, 2]]) for g in (np.minimum, np.maximum)] for c in (q[:, 0], q[:, 1])]
    lo, hi = np.stack([np.ceil(e[0].clip(0, size)) for e in ends], 1).astype(np.int32), np.stack([np.floor(e[1].clip(-1, size - 1)) for e in ends], 1).astype(np.int32)
    use = np.flatnonzero((hi[:, 0] >= lo[:, 0]) & (hi[:, 1] >= lo[:, 1]))
    x, y, lo, side = q[:, 0][t[use]], q[:, 1][t[use]], lo[use], (hi - lo)[use].max(1) + 1
    area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (y[:, 1] - y[:, 0]) * (x[:, 2] - x[:, 0])

    def draw(which):
        # weight of a corner = its value at the pixel `lo` + across * steps to the right + down * steps down
        plane = []
        for b, c in ((1, 2), (2, 0)):
            across, down = (y[which, b] - y[which, c]) / area[which], (x[which, c] - x[which, b]) / area[which]
            plane.append(np.stack([across * (lo[which, 0] - x[which, b]) + down * (lo[which, 1] - y[which, b]), across, down], 1).astype(np.float32))
        limit = 0
        while (side[which] > limit).any():
            last, limit = limit, max(2 * limit, 1)
            group = np.flatnonzero((side[which] > last) & (side[which] <= limit))
            steps = np.arange(limit, dtype=np.float32)
            many = max(100_000 // (limit * limit), 1)
            for k in range(0, len(group), many):
                g = group[k:k + many]
                s, r = ((w[g, 0, None, None] + w[g, 2, None, None] * steps[:, None]) + w[g, 1, None, None] * steps for w in plane)
                row, down, across = np.nonzero((s >= -1e-5) & (r >= -1e-5) & (s + r <= 1 + 1e-5))
                s, r, own = s[row, down, across], r[row, down, across], which[g[row]]
                across, down = across + lo[own, 0], down + lo[own, 1]
                on = (across < size) & (down < size)
                s, r, row, pixel = s[on], r[on], use[own[on]], (down * size + across)[on]
                a, b, c = q[:, 2][t[row]].T
                depth = c + s * (a - c) + r * (b - c)
                np.maximum.at(z, pixel, depth)
                won = depth == z[pixel]
                face[pixel[won]], wa[pixel[won]], wb[pixel[won]] = row[won], s[won], r[won]

    draw(np.flatnonzero(area < -1e-12))                   # those that face the viewer (down is positive here)
    # of the others only what does not lie wholly behind: less near than all that stands in its block of pixels and in the blocks round it
    block = 20
    cells = np.pad(z.reshape(size, size), (0, -size % block), constant_values=np.inf)
    cells = cells.reshape(len(cells) // block, block, -1, block).min((1, 3))
    behind = np.min([np.roll(np.pad(cells, 1, constant_values=np.inf), (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)[1:-1, 1:-1]
    others = np.flatnonzero(area > 1e-12)
    seen = q[:, 2][t[use[others]]].max(1) >= behind[lo[others, 1] // block, lo[others, 0] // block]
    draw(others[seen | (side[others] > block)])
    return face, z, wa, wb


def picture(v, n, t, colour, at, az, width):
    """Clay picture (BGR) of the points `v` with their normals and colours, camera at `az`, a little above, no perspective."""
    d = unit(level(az)[0] + [0, 0, .08])
    up = unit(np.array([0, 0, 1]) - d * d[2])
    frame = np.stack([np.cross(up, d), up, d], 1)
    size = round(PIXELS * FINE)
    q = (v - at) @ frame * [size / width, -size / width, 1] + [size / 2 - .5, size / 2 - .5, 0]
    face, z, wa, wb = nearest(q, t, size)
    seen = np.flatnonzero(face >= 0)
    corner, wa, wb = t[face[seen]].T, wa[seen, None], wb[seen, None]
    turned_n = (n @ frame).astype(np.float32)
    m = unit(turned_n[corner[0]] * wa + turned_n[corner[1]] * wb + turned_n[corner[2]] * (1 - wa - wb))
    m *= np.where(m[:, 2:] < 0, np.float32(-1), np.float32(1))      # the inside of a thin sheet is lit like its outside
    light, shine = np.full(len(m), .02, np.float32), np.zeros(len(m), np.float32)
    for way, strong in (((-.5, .6, .55), .6), ((.8, .1, .5), .16), ((.1, -.7, .5), .05)):
        way = unit(np.array(way))
        light += strong * (.5 + .5 * (m @ way.astype(np.float32))) ** 2      # soft: no hard edge where the light ends
        glint = np.maximum(m @ unit(way + [0, 0, 1]).astype(np.float32), 0)
        for _ in range(6):
            glint *= glint                                # to the power of 64
        shine += strong * strong * glint
    # creases darker: how far a point lies behind what stands round it
    solid, deep = np.zeros((2, size, size), np.float32)
    solid.flat[seen], deep.flat[seen] = 1, z[seen] / width
    solid, round_it = (cv2.GaussianBlur(a, (0, 0), 4 * FINE).ravel()[seen] for a in (solid, deep))
    crease = 1 - .35 * np.tanh(60 * (round_it / np.maximum(solid, 1e-3) - deep.ravel()[seen]))
    rgb = colour[corner[0]] * (light * crease)[:, None] + .5 * shine[:, None]
    image = np.full((size * size, 3), .05, np.float32)
    image[seen] = rgb
    image = cv2.resize(image.reshape(size, size, 3), (PIXELS, PIXELS), interpolation=cv2.INTER_AREA)
    image = np.where(image <= .0031308, image * 12.92, 1.055 * np.clip(image, 1e-9, 1) ** (1 / 2.4) - .055)
    return (image[..., ::-1] * 255).round().astype(np.uint8)


def main():
    source, out, picks, views = sys.argv[1:]
    p = json.loads(Path(picks).read_text(encoding='utf-8'))
    doc, blob = load(source)
    node, v, n, t = body_of(doc, blob)
    placed, shape = place(v, t, p), ball(p['radius'])
    record = {s: {'centre_m': [round(float(x), 4) for x in c], 'looks_to': [round(float(x), 3) for x in look]} for s, (c, look) in placed.items()}
    print(json.dumps(record))
    if 'eyes' in Path(out).name.lower():
        doc, blob = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': []}]}, bytearray()
    else:
        doc['nodes'][node]['name'] = 'Body'
    points, normals, corners, colours = [v], [n], [t], [np.full((len(v), 3), .55, np.float32)]
    for side, (middle, look) in placed.items():
        axes = pose(look)
        add_ball(doc, blob, f'Eye_{side}', shape, middle, axes)
        corners.append(shape[3] + sum(map(len, points)))
        points.append(shape[0] @ axes.T + middle)
        normals.append(shape[1] @ axes.T)
        colours.append(np.tile(np.float32([.015, .012, .01]), (len(shape[0]), 1)))
    save(out, doc, blob)
    Path(picks).write_text(json.dumps({**p, 'placed': record}, indent=1), encoding='utf-8')
    whole = [np.concatenate(a) for a in (points, normals, corners, colours)]
    az = p.get('az', 75)

    def draw(view):
        name, turn, wide = view
        _, image = cv2.imencode('.png', picture(*whole, np.array(p['at'], float), turn, wide * p['width']))
        (Path(views) / f'eye-{name}.png').write_bytes(image.tobytes())

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(draw, (('R', -az, 1), ('front', 0, 1.3), ('L', az, 1), ('tq', -40, 1.8))))


if __name__ == '__main__':
    main()
