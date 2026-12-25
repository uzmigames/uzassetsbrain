"""Meshes of plants: cards cut out of the sheet, tubes for stems and branches, bowls for flower heads, and the GLB of all of them. Metres, Z up, foot at the origin; UV with V from the top, as in glTF.
What every vertex carries, the same in every format:
    uv    its place on the sheet                      grey   shading of the crown, 1 outside, darker inside (vertex colour)
    sway  how far it goes with the wind (0 at the root, 1 at the tip) and the phase of its branch  -> UV2
    leaf  how much it flutters by itself, and when its twig drops its leaves (0-1)                 -> UV3       UV1 is left free for baked light"""
import json
import os
import struct
import time
from pathlib import Path

import cv2
import numpy as np

unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)     # noqa: E731
KEYS = {'v': 3, 'n': 3, 'uv': 2, 'grey': 1, 'sway': 2, 'leaf': 2}


def empty():
    return {**{k: np.zeros((0, w)) for k, w in KEYS.items()}, 'f': np.zeros((0, 3), int), 'm': np.zeros(0, int)}


def join(pieces):
    pieces = [p for p in pieces if len(p['f'])]
    if not pieces:
        return empty()
    start = np.cumsum([0, *[len(p['v']) for p in pieces]])
    return {**{k: np.concatenate([p[k] for p in pieces]) for k in KEYS}, 'f': np.concatenate([p['f'] + s for p, s in zip(pieces, start)]), 'm': np.concatenate([p['m'] for p in pieces])}


def moved(p, place=(0, 0, 0), turn=0., size=1.):
    c, s = np.cos(turn), np.sin(turn)
    T = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
    return {**p, 'v': p['v'] * size @ T.T + place, 'n': p['n'] @ T.T}


def whole(p):
    """Nothing broken in it: asked before every file is written. Faces without a surface go; a corner without a normal, as where cloth is folded flat upon itself, gets that of one of its faces."""
    assert len(p['f']) and np.isfinite(p['v']).all() and np.isfinite(p['n']).all() and p['f'].min() >= 0 and p['f'].max() < len(p['v'])
    a, b, c = (p['v'][p['f'][:, k]] for k in range(3))
    plain = np.cross(b - a, c - a)
    keep = np.linalg.norm(plain, axis=1) > 1e-10
    f, plain, n = p['f'][keep], plain[keep], p['n']
    if (lost := np.linalg.norm(n, axis=1) < 1e-6).any():
        n = np.array(n, float)
        for k in range(3):
            on = lost[f[:, k]]
            n[f[on, k]] = plain[on] / np.linalg.norm(plain[on], axis=1)[:, None]
    return {**p, 'n': n, 'f': f, 'm': p['m'][keep]}


def cards(cell, P, F, S, rows=3, bend=0., fold=0., wide=1., out=None, own=.45, grey=1., sway=(1., 1.), phase=0., flutter=1., drop=0., mat=0):
    """n cards of one cell. P: feet; F: turns (side, along, out as columns); S: size, 1 is life size. bend: by how many radians it curves back over its length; fold: how far its two halves
    hang from the midrib; wide: broader than long. `out`: where the crown looks at that place: the light then falls on the crown and not on each card, `own` is what the card itself has to say.
    sway: at its foot and at its tip."""
    n = len(P)
    if not n:
        return empty()
    P, F, S = np.asarray(P, float), np.asarray(F, float), np.broadcast_to(S, n).astype(float)
    x0, y0, w, h = cell['rect']
    (W, H), (fu, fv), reach = cell['metres'], cell['foot'], np.array(cell['rows'])
    t = np.linspace(0, 1, rows)
    near = np.abs(np.linspace(0, 1, len(reach))[None] - (1 - fv * (1 - t[:, None]))) < .5 / (rows - 1) + 1e-6      # the widest place round every row
    left, right = np.where(near, reach[:, 0], 9).min(1), np.where(near, reach[:, 1], -9).max(1)
    cols = np.stack([left, np.clip(np.full(rows, fu), left, right), right], 1) if fold else np.stack([left, right], 1)
    k = cols.shape[1]
    B = np.broadcast_to(bend, n).astype(float)[:, None]
    B = np.where(np.abs(B) < 1e-3, 1e-3, B)
    long = (S * H * fv)[:, None]
    y, z, a = long * np.sin(B * t) / B, -long * (1 - np.cos(B * t)) / B, B * t                                # (n, rows): an arc that keeps the length
    x = (cols[None] - fu) * W * (S * np.broadcast_to(wide, n))[:, None, None]                                  # (n, rows, k)
    dip = -fold * np.abs(x)
    ca, sa = np.cos(a)[..., None], np.sin(a)[..., None]
    local = np.stack([x, y[..., None] + dip * sa, z[..., None] + dip * ca], -1)
    v = P[:, None, None] + np.einsum('nij,nrkj->nrki', F, local)
    lean = fold * np.sign(cols - fu)[None] if fold else np.zeros((1, rows, k))
    nl = np.stack([np.broadcast_to(lean, x.shape), np.broadcast_to(sa, x.shape), np.broadcast_to(ca, x.shape)], -1)
    nn = np.einsum('nij,nrkj->nrki', F, unit(nl))
    if out is not None:
        nn = unit(own * nn + (1 - own) * np.asarray(out, float)[:, None, None])
    edge = .012                                                              # never the very border of the cell: there the neighbour shines through as a hairline
    uv = np.stack([x0 + np.clip(cols, edge, 1 - edge) * w, np.broadcast_to((y0 + np.clip(fv * (1 - t), edge, 1 - edge) * h)[:, None], cols.shape)], -1)
    i = (np.arange(rows - 1)[:, None] * k + np.arange(k - 1)).ravel()
    f = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)])
    m, full = rows * k, lambda q: np.broadcast_to(np.broadcast_to(q, n).astype(float)[:, None, None], (n, rows, k)).reshape(-1)      # noqa: E731
    line = lambda q: np.broadcast_to(q[..., None], (n, rows, k)).reshape(-1)                                                       # noqa: E731
    s0, s1 = (np.broadcast_to(q, n).astype(float)[:, None] for q in sway)
    return {'v': v.reshape(-1, 3), 'n': nn.reshape(-1, 3), 'uv': np.broadcast_to(uv, (n, rows, k, 2)).reshape(-1, 2), 'grey': full(grey)[:, None],
            'sway': np.stack([line(s0 + (s1 - s0) * t ** 1.3), full(phase)], 1), 'leaf': np.stack([line(np.broadcast_to(flutter, n)[:, None] * t), full(drop)], 1),
            'f': (f[None] + np.arange(n)[:, None, None] * m).reshape(-1, 3), 'm': np.full(n * len(f), mat)}


def tube(line, radius, sides, uv, sway=(0., 0.), phase=0., grey=1., mat=0, tip=True):
    """A stem along `line` (k, 3). uv(along, round): places on the sheet from metres along it and 0-1 round it. sway: at both ends, or one for every point. tip: closed to a point."""
    line = np.asarray(line, float)
    k, s = len(line), sides + 1
    r = np.broadcast_to(radius, k).astype(float).copy()
    d = unit(np.gradient(line, axis=0))
    side = np.cross(d[0], (0, 0, 1.) if abs(d[0, 2]) < .9 else (1., 0, 0))
    turn = []
    for q in d:                                                              # carried along without twisting
        side = unit(side - (side @ q) * q)
        turn.append((side, np.cross(q, side)))
    turn, a = np.array(turn), np.linspace(0, 2 * np.pi, s)
    n = np.cos(a)[None, :, None] * turn[:, None, 0] + np.sin(a)[None, :, None] * turn[:, None, 1]
    if tip:
        r[-1] = min(r[-1], .0004)
    v = line[:, None] + n * r[:, None, None]
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    i = (np.arange(k - 1)[:, None] * s + np.arange(sides)).ravel()
    f = np.concatenate([np.stack([i, i + 1, i + s + 1], 1), np.stack([i, i + s + 1, i + s], 1)])
    row = lambda q: np.repeat(np.broadcast_to(q, k).astype(float), s)        # noqa: E731
    return {'v': v.reshape(-1, 3), 'n': n.reshape(-1, 3), 'uv': uv(np.repeat(along, s), np.tile(a / (2 * np.pi), k)), 'grey': row(grey)[:, None],
            'sway': np.stack([row(np.linspace(*sway, k) if len(sway) == 2 else sway), row(phase)], 1), 'leaf': np.zeros((k * s, 2)), 'f': f, 'm': np.full(len(f), mat)}


def heads(cell, P, F, S, cup=.25, ring=8, sway=1., phase=0., own=.7, mat=0):
    """Open flowers seen from the front: a bowl whose rim stands forward by `cup` times its radius. F: side, along, out (the way the flower looks)."""
    n = len(P)
    if not n:
        return empty()
    P, F, S = np.asarray(P, float), np.asarray(F, float), np.broadcast_to(S, n).astype(float)
    x0, y0, w, h = cell['rect']
    a = np.arange(ring) / ring * 2 * np.pi
    radius, circle = cell['metres'][0] / 2, np.stack([np.cos(a), np.sin(a)], 1)
    q = np.r_[[(0, 0)], circle * .52, circle * 1.04]
    d, m = np.linalg.norm(q, axis=1), len(q)
    c = np.broadcast_to(cup, n).astype(float)[:, None]
    all_ = lambda z: np.broadcast_to(z, (n, m))                              # noqa: E731
    local = np.stack([all_(q[:, 0] * radius), all_(q[:, 1] * radius), c * radius * d ** 1.6], -1) * S[:, None, None]
    v = P[:, None] + np.einsum('nij,nkj->nki', F, local)
    nl = np.stack([all_(-q[:, 0]) * c * 1.2, all_(-q[:, 1]) * c * 1.2, np.ones((n, m))], -1)
    nn = unit(own * np.einsum('nij,nkj->nki', F, unit(nl)) + (1 - own) * np.array([0, 0, 1.]))
    i = np.arange(ring)
    j = (i + 1) % ring
    f = np.concatenate([np.stack([0 * i, i + 1, j + 1], 1), np.stack([i + 1, i + 1 + ring, j + 1 + ring], 1), np.stack([i + 1, j + 1 + ring, j + 1], 1)])
    uv = np.clip(np.stack([x0 + (.5 + q[:, 0] * .5) * w, y0 + (.5 - q[:, 1] * .5) * h], 1), (x0, y0), (x0 + w, y0 + h))
    row = lambda z: np.repeat(np.broadcast_to(z, n).astype(float), m)        # noqa: E731
    return {'v': v.reshape(-1, 3), 'n': nn.reshape(-1, 3), 'uv': np.tile(uv, (n, 1)), 'grey': np.ones((n * m, 1)), 'sway': np.stack([row(sway), row(phase)], 1),
            'leaf': np.stack([np.tile(d * .5, n), np.zeros(n * m)], 1), 'f': (f[None] + np.arange(n)[:, None, None] * m).reshape(-1, 3), 'm': np.full(n * len(f), mat)}


# ------------------------------------------------ files
CACHE = Path(__file__).resolve().parents[3] / 'Pipeline/panel/cache/foliage'


def picture(file, size=None, keep_alpha=False):
    """The bytes of a texture for a GLB: PNG with its cut-out, else JPEG; brought down to `size`. Every one is written once and then read from the cache: all plants of a sheet share it."""
    file = Path(file)
    kind = 'png' if keep_alpha else 'jpg'
    mime = 'image/png' if keep_alpha else 'image/jpeg'
    if keep_alpha and not size:
        return mime, file.read_bytes()
    kept = CACHE / f'{file.stem}-{size or 0}-{file.stat().st_mtime_ns}.{kind}'
    if not kept.is_file():
        im = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)
        if size and max(im.shape[:2]) > size:
            k = size / max(im.shape[:2])
            im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        raw = cv2.imencode(f'.{kind}', im if keep_alpha else im[..., :3], [cv2.IMWRITE_PNG_COMPRESSION, 5] if keep_alpha else [cv2.IMWRITE_JPEG_QUALITY, 94])[1].tobytes()
        CACHE.mkdir(parents=True, exist_ok=True)
        for old in CACHE.glob(f'{file.stem}-{size or 0}-*.{kind}'):
            try:
                old.unlink(missing_ok=True)
            except PermissionError:                                          # another process reads it: the next one takes it away
                pass
        half = kept.with_suffix(f'.{os.getpid()}')
        half.write_bytes(raw)
        try:
            os.replace(half, kept)
        except PermissionError:                                              # another process has just written the same one and somebody reads it
            half.unlink()
        return mime, raw
    for _ in range(50):
        try:
            return mime, kept.read_bytes()
        except PermissionError:                                              # it is being put in place at this moment
            time.sleep(.05)
    return mime, kept.read_bytes()


def glb(out, meshes, materials, nodes=None, extras=None):
    """meshes: {name: mesh}; its `m` counts in `materials`: [{name, BaseColor, Normal, ORM (files, or a mime type with its bytes), cut (bool), size, tint, leaf}].
    leaf: how much light goes through, for the mode Render of UzCatalog; 1 for what is cut out. Through: a picture of the light behind a leaf, and how many times it is taken.
    earth: metres that the stones of a ground stand up; its height lies in the red of the ORM, then a file or bytes of its own.
    nodes: [(mesh name, [(x, y, z, turn, size), ...])], one node with many places each; None: every mesh once at the origin.
    A third entry names the piece it belongs to: the levels of one plant in a scene are one piece.
    extras: of the file; bytes in them go into a block, and its number stands in their place."""
    data, views, access, names, pictures, looks = bytearray(), [], [], list(meshes), [], []

    def view(raw, target=None):
        data.extend(b'\0' * (-len(data) % 4))
        views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(raw), **({'target': target} if target else {})})
        data.extend(raw)
        return len(views) - 1

    def put(a, kind, comp, target=34962, **more):
        access.append({'bufferView': view(np.ascontiguousarray(a).tobytes(), target), 'componentType': comp, 'type': kind, 'count': len(a), **more})
        return len(access) - 1

    for m in materials:
        slot = {}
        for k in ('BaseColor', 'Normal', 'ORM'):
            mime, raw = m[k] if isinstance(m[k], tuple) else picture(m[k], m.get('size'), k == 'BaseColor' and m.get('cut'))
            pictures.append({'mimeType': mime, 'bufferView': view(raw)})
            slot[k] = {'index': len(pictures) - 1}
        more = {'leaf': leaf} if (leaf := m.get('leaf', 1 if m.get('cut') else 0)) else {}
        if 'Through' in m:
            file, times = m['Through']
            mime, raw = file if isinstance(file, tuple) else picture(file, m.get('size'))
            pictures.append({'mimeType': mime, 'bufferView': view(raw)})
            more['through'] = [len(pictures) - 1, times]
        if 'earth' in m:
            more['earth'] = m['earth']
        looks.append({'name': m['name'], 'pbrMetallicRoughness': {'baseColorTexture': slot['BaseColor'], 'metallicRoughnessTexture': slot['ORM'], **({'baseColorFactor': [*m['tint'], 1]} if 'tint' in m else {})}, 'normalTexture': slot['Normal'], 'occlusionTexture': slot['ORM'],
                      **({'alphaMode': 'MASK', 'alphaCutoff': .4} if m.get('cut') else {}), **({'extras': more} if more else {})})
    turn = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]].astype(np.float32)    # noqa: E731    Z up to Y up
    shapes = []
    for name in names:
        p, prims = whole(meshes[name]), []
        for m in np.unique(p['m']):
            f = p['f'][p['m'] == m]
            if materials[m].get('cut'):                                      # the back of a leaf gets the light of its front: glTF would turn the normals of a two-sided material round, and half of every crown would be black
                f = np.concatenate([f, f[:, ::-1]])
            used, f = np.unique(f, return_inverse=True)
            q = turn(p['v'][used])
            grey = np.repeat(np.clip(p['grey'][used], 0, 1), 4, 1)
            grey[:, 3] = 1
            two = {k: put(p[k][used].astype(np.float32), 'VEC2', 5126) for k in ('uv', 'sway', 'leaf')}
            prims.append({'attributes': {'POSITION': put(q, 'VEC3', 5126, min=q.min(0).tolist(), max=q.max(0).tolist()), 'NORMAL': put(turn(unit(p['n'][used])), 'VEC3', 5126), 'TEXCOORD_0': two['uv'],
                                         'TEXCOORD_1': put(np.zeros((len(used), 2), np.float32), 'VEC2', 5126), 'TEXCOORD_2': two['sway'], 'TEXCOORD_3': two['leaf'],
                                         'COLOR_0': put((grey * 255 + .5).astype(np.uint8), 'VEC4', 5121, normalized=True)},
                          'indices': put(f.reshape(-1).astype(np.uint32), 'SCALAR', 5125, 34963), 'material': int(m)})
        shapes.append({'name': name, 'primitives': prims})
    rows, tops, groups = [], [], {}
    for name, places, *group in nodes or [(n, None) for n in names]:
        node = {'name': name, 'mesh': names.index(name)}
        if places is not None and len(places):
            q = np.asarray(places, np.float32)
            half, zero = q[:, 3] / 2, 0 * q[:, 3]
            node['extensions'] = {'EXT_mesh_gpu_instancing': {'attributes': {'TRANSLATION': put(turn(q[:, :3]), 'VEC3', 5126, None),
                                                                             'ROTATION': put(np.c_[zero, np.sin(half), zero, np.cos(half)].astype(np.float32), 'VEC4', 5126, None),
                                                                             'SCALE': put(np.repeat(q[:, 4:5], 3, 1), 'VEC3', 5126, None)}}}
        rows.append(node)
        if not group:
            tops.append(len(rows) - 1)
            continue
        if group[0] not in groups:
            groups[group[0]] = {'name': group[0], 'children': []}
            rows.append(groups[group[0]])
            tops.append(len(rows) - 1)
        groups[group[0]]['children'].append(next(i for i, r in enumerate(rows) if r is node))
    told = lambda x: {k: told(v) for k, v in x.items()} if isinstance(x, dict) else [told(v) for v in x] if isinstance(x, list) else view(x) if isinstance(x, bytes) else x      # noqa: E731
    doc = {'asset': {'version': '2.0', 'generator': 'foliage/mesh.py', **({'extras': told(extras)} if extras else {})}, 'scene': 0, 'scenes': [{'nodes': tops}], 'nodes': rows, 'meshes': shapes, 'materials': looks,
           'textures': [{'source': i} for i in range(len(pictures))], 'images': pictures, 'accessors': access, 'bufferViews': views}
    if any('extensions' in r for r in rows):
        doc['extensionsUsed'] = doc['extensionsRequired'] = ['EXT_mesh_gpu_instancing']
    data.extend(b'\0' * (-len(data) % 4))
    doc['buffers'] = [{'byteLength': len(data)}]
    head = json.dumps(doc, separators=(',', ':')).encode()
    head += b' ' * (-len(head) % 4)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(struct.pack('<4sIIII', b'glTF', 2, 28 + len(head) + len(data), len(head), 0x4e4f534a) + head + struct.pack('<II', len(data), 0x4e4942) + data)
    return sum(len(m['f']) for m in meshes.values())
