"""The form of a leg and of a hand in numbers: sections across the bones of a model with a skeleton. Used by body_check.py; nothing here judges.

Everything is z up, front -y, her or his left at +x, metres. A Body is points, triangles, joints by their Unreal names and, when there are any, weights. load() reads
  .glb   a skinned model in its bind pose (Unreal, Character Creator or MetaHuman names); only=("Skin", "Body") keeps the parts whose tag mesh/material#number holds one of the words
  .npz   V, T, bones, heads and, if there, W (points x bones)
"""
import json
import struct
from pathlib import Path

import numpy as np

FINGERS = ('index', 'middle', 'ring', 'pinky')
_CC = dict(Thigh='thigh', Calf='calf', Foot='foot', ToeBase='ball', Hand='hand', Forearm='lowerarm', Upperarm='upperarm', **{f'{a}{k}': f'{b}_0{k}' for a, b in (('Index', 'index'), ('Mid', 'middle'), ('Ring', 'ring'), ('Pinky', 'pinky'), ('Thumb', 'thumb')) for k in (1, 2, 3)})


def canonical(name):
    """thigh_l, index_01_r ... out of the names of Unreal, MetaHuman and Character Creator; another name comes back as it is"""
    n = name.split(':')[-1]
    if n.startswith('CC_Base_') and n[8:10] in ('L_', 'R_') and n[10:] in _CC:
        return _CC[n[10:]] + ('_l' if n[8] == 'L' else '_r')
    return n.lower() if n.lower().endswith(('_l', '_r')) else n


class Body:
    def __init__(s, V, T, joints, W=None, names=None, name=''):
        s.V, s.T, s.J, s.W, s.names, s.name = np.asarray(V, float), np.asarray(T, np.int64), joints, W, names, name

    def flipped(s):
        """The other side as if it were the left one."""
        swap = {'l': 'r', 'r': 'l'}
        J = {(k[:-1] + swap[k[-1]] if k[-2:] in ('_l', '_r') else k): p * [-1, 1, 1] for k, p in s.J.items()}
        names = [(k[:-1] + swap[k[-1]] if k[-2:] in ('_l', '_r') else k) for k in s.names] if s.names else None
        return Body(s.V * [-1, 1, 1], s.T[:, ::-1], J, s.W, names, s.name)


def load(path, only=(), without=(), joints=None):
    """joints: a JSON {"hand_l": [x, y, z], ...} in the axes of the Body, for a mesh without a skeleton (a high, a loose hand)"""
    path = Path(path)
    given = {canonical(k): np.array(p, float) for k, p in json.loads(Path(joints).read_text(encoding='utf8')).items()} if joints else None
    if path.suffix == '.npz':
        z = np.load(path, allow_pickle=True)
        if given:
            v, t = next(k for k in (('V', 'T'), ('v', 'f'), ('co', 'tri')) if k[0] in z.files)
            return Body(z[v], z[t], given, name=path.stem)
        names = [canonical(str(b)) for b in z['bones']]
        return Body(z['V'], z['T'], dict(zip(names, z['heads'].astype(float))), z['W'] if 'W' in z.files else None, names, path.stem)
    raw = path.read_bytes()
    n = struct.unpack('<I', raw[12:16])[0]
    doc, blob = json.loads(raw[20:20 + n]), raw[28 + n:]
    kind = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
    wide = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)

    def read(i):
        a = doc['accessors'][i]
        b = doc['bufferViews'][a['bufferView']]
        t, w = np.dtype(kind[a['componentType']]), wide[a['type']]
        at, step = b.get('byteOffset', 0) + a.get('byteOffset', 0), b.get('byteStride') or t.itemsize * w
        x = np.ndarray((a['count'], w), t, blob, at, (step, t.itemsize))
        return x / np.iinfo(t).max if a.get('normalized') else x

    if not given and not doc.get('skins'):
        raise SystemExit(f'{path.name} has no skeleton: give the joints with --joints FILE.json')
    skin = None if given else max(doc['skins'], key=lambda s: len(s['joints']))
    names = [] if given else [canonical(doc['nodes'][i].get('name', str(i))) for i in skin['joints']]
    heads = None if given else np.linalg.inv(read(skin['inverseBindMatrices']).reshape(-1, 4, 4).astype(float))[:, 3, :3]          # columns first in the file
    V, T, W, at = [], [], [], 0
    for node in doc['nodes']:
        if 'mesh' not in node or not given and ('skin' not in node or doc['skins'][node['skin']] is not skin):
            continue
        mesh = doc['meshes'][node['mesh']]
        for p in mesh['primitives']:
            tag = f"{mesh.get('name', '')}/{doc['materials'][p['material']].get('name', '') if 'material' in p else ''}#{p.get('material', '')}"
            if (only and not any(w in tag for w in only)) or any(w in tag for w in without):
                continue
            v = read(p['attributes']['POSITION']).astype(float)
            w = np.zeros((len(v), len(names)), np.float32)
            if not given:
                np.add.at(w, (np.arange(len(v))[:, None], read(p['attributes']['JOINTS_0']).astype(int)), read(p['attributes']['WEIGHTS_0']).astype(np.float32))
            V.append(v), W.append(w), T.append(read(p['indices']).reshape(-1, 3).astype(np.int64) + at)
            at += len(v)
    if not V:
        raise SystemExit(f'{path.name}: no skinned mesh is left of only={only} without={without}')
    turn = lambda x: np.stack([x[:, 0], -x[:, 2], x[:, 1]], 1)
    if given:
        return Body(turn(np.concatenate(V)), np.concatenate(T), given, name=path.stem)
    return Body(turn(np.concatenate(V)), np.concatenate(T), dict(zip(names, turn(heads))), np.concatenate(W), names, path.stem)


def unit(a):
    return a / np.linalg.norm(a)


def weld(V, T):
    """One number for points at the same place (seams of a UV cut the surface)."""
    q, i = np.unique(np.round(V * 1e5).astype(np.int64), axis=0, return_inverse=True)
    return i.ravel()[T]


class Cutter:
    """Closed lines in which planes cut a region of the mesh."""

    def __init__(s, V, T, keep):
        T = T[keep[T].all(1)]
        s.V, s.T, s.I = V, T, weld(V, T)

    def loops(s, at, normal):
        d = (s.V - at) @ normal + 1e-9
        side = d[s.T] > 0
        cut = side.any(1) & ~side.all(1)
        T, I, S = s.T[cut], s.I[cut], side[cut]
        ends, keys = [], []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            on = S[:, a] != S[:, b]
            p, q = T[:, a], T[:, b]
            w = (d[p] / np.where(on, d[p] - d[q], 1))[:, None]
            ends.append(np.where(on[:, None], s.V[p] * (1 - w) + s.V[q] * w, np.nan))
            keys.append(np.where(on[:, None], np.sort(np.stack([I[:, a], I[:, b]], 1), 1), -1))
        ends, keys = np.stack(ends, 1), np.stack(keys, 1)
        where = np.argsort(np.isnan(ends[:, :, 0]), axis=1, kind='stable')[:, :2]
        row = np.arange(len(T))[:, None]
        P, K = ends[row, where], keys[row, where]
        if not len(P):
            return []
        _, k = np.unique(K.reshape(-1, 2), axis=0, return_inverse=True)
        k = k.reshape(-1, 2)
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = k.max() + 1
        label = connected_components(coo_matrix((np.ones(len(k)), (k[:, 0], k[:, 1])), (n, n)), directed=False)[1][k[:, 0]]
        return [P[label == g] for g in range(label.max() + 1)]          # each: segments x 2 ends x 3


def outline(segments, centre, right, front, rays=180):
    """Outermost radius by angle about the centre; 0 degrees is outward (right), 90 the front. nan where nothing lies."""
    q = np.stack([(segments - centre) @ right, (segments - centre) @ front], -1)
    s = np.linspace(0, 1, 60 if len(q) < 400 else 9)[None, :, None]
    q = (q[:, None, 0] * (1 - s) + q[:, None, 1] * s).reshape(-1, 2)
    a, r = np.floor(np.degrees(np.arctan2(q[:, 1], q[:, 0])) % 360 / 360 * rays).astype(int) % rays, np.linalg.norm(q, axis=1)
    out = np.full(rays, -1.)
    np.maximum.at(out, a, r)
    out[out < 0] = np.nan
    return out


def section(loops, at, right, front):
    """The loop round the point (or the one nearest to it) with everything of it that lies outside: extents, girth, form."""
    best = None
    for l in loops:
        q = np.stack([(l - at) @ right, (l - at) @ front], -1)
        lo, hi = q.reshape(-1, 2).min(0), q.reshape(-1, 2).max(0)
        t = np.linspace(0, 1, 9)[None, :, None]
        fine = q[:, None, 0] * (1 - t) + q[:, None, 1] * t
        inside = np.unique(np.floor(np.degrees(np.arctan2(fine[..., 1], fine[..., 0])) % 360 / 15)).size >= 22
        far = np.linalg.norm(q.reshape(-1, 2), axis=1).min()
        rank = (not inside, -np.prod(hi - lo) if inside else far)
        if best is None or rank < best[0]:
            best = (rank, l, lo, hi, inside)
    if best is None:
        return None
    _, l, lo, hi, inside = best
    mid = at + right * (lo[0] + hi[0]) / 2 + front * (lo[1] + hi[1]) / 2
    r = outline(l, mid, right, front)
    gap = np.isnan(r)
    if gap.mean() > .25:
        return None
    if gap.any():
        k = np.arange(len(r))
        r[gap] = np.interp(k[gap], k[~gap], r[~gap], period=len(r))
    a = (np.arange(len(r)) + .5) / len(r) * 2 * np.pi
    p = np.stack([r * np.cos(a), r * np.sin(a)], 1)
    girth = np.linalg.norm(p - np.roll(p, 1, 0), axis=1).sum()
    f = np.fft.rfft(r) / len(r)
    return dict(width=hi[0] - lo[0], depth=hi[1] - lo[1], out=hi[0], inn=-lo[0], front=hi[1], back=-lo[1], girth=girth, closed=inside, r=r, mid=mid,
                form=float(np.sqrt(2 * (np.abs(f[3:25]) ** 2).sum()) / f[0].real))          # what is left of the outline without its best oval, share of the radius


# ---------------------------------------------------------------- leg
def leg(body, step=.02, cloth=0.):
    """Sections of the left leg from hip (0) over knee (1) to ankle (2). Lengths come back in metres. cloth: thickness of tight cloth or leather in metres, taken off all round."""
    J = body.J
    H, K, A, B = (J[b + '_l'] for b in ('thigh', 'calf', 'foot', 'ball'))
    L = np.linalg.norm(K - H) + np.linalg.norm(A - K)
    near = np.full(len(body.V), np.inf)
    for a, b in ((H, K), (K, A)):
        t = np.clip((body.V - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        near = np.minimum(near, np.linalg.norm(body.V - a - t[:, None] * (b - a), axis=1))
    cut = Cutter(body.V, body.T, (near < .22 * L) & (body.V[:, 0] > -.02))
    ahead = (B - A) * [1, 1, 0]
    u, rows = np.arange(0.1, 2.0001, step), []
    for t in u:
        d1, d2 = unit(H - K), unit(K - A)
        w = np.clip((t - .9) / .2, 0, 1)
        d = unit(d1 * (1 - w) + d2 * w)
        at = H + (K - H) * t if t <= 1 else K + (A - K) * (t - 1)
        f = unit(ahead - (ahead @ d) * d)
        out = np.cross(d, f) * -1
        out = out if out[0] > 0 else -out
        q = section(cut.loops(at, d), at, out, f)
        if q and cloth:
            q.update({k: q[k] - cloth * w for k, w in dict(width=2, depth=2, out=1, inn=1, front=1, back=1, girth=2 * np.pi).items()})
        rows.append(q)
    return dict(u=u, rows=rows, length=L, thigh=np.linalg.norm(K - H), shin=np.linalg.norm(A - K), joints=(H, K, A, B), ahead=unit(ahead),
                off=float(np.linalg.norm(np.cross(unit(A - H), K - H))))


def belly(u, x, a, b):
    """How far a contour x(u) stands out over the straight line between its places a and b, and where: (height, place)."""
    k = np.flatnonzero((u >= a - 1e-9) & (u <= b + 1e-9) & ~np.isnan(x))
    if len(k) < 4:
        return np.nan, np.nan
    line = np.interp(u[k], [u[k[0]], u[k[-1]]], [x[k[0]], x[k[-1]]])
    i = int((x[k] - line).argmax())
    return float((x[k] - line)[i]), float(u[k[i]])


def leg_marks(l):
    """The marks of a leg out of its sections, every length in parts of the leg (hip to ankle)."""
    u, L = l['u'], l['length']
    g = lambda key: np.array([np.nan if r is None else r[key] / L for r in l['rows']])
    def at(x, t):
        k = ~np.isnan(x)
        return float(np.interp(t, u[k], x[k])) if k.any() and np.abs(u[k] - t).min() < .06 else np.nan          # nothing is made up over a gap
    w, d, c, form, front, back, out, inn = (g(k) for k in ('width', 'depth', 'girth', 'form', 'front', 'back', 'out', 'inn'))
    form = form * L
    m = {}
    def top(x, a, b, f):
        k = np.flatnonzero((u >= a) & (u <= b) & ~np.isnan(x))
        return (float(x[k[f(x[k])]]), float(u[k[f(x[k])]])) if len(k) else (np.nan, np.nan)

    m['thigh_girth'], m['mid_thigh_girth'] = at(c, .27), at(c, .5)
    m['over_knee_girth'] = at(c, .93)
    m['calf_girth'], m['calf_at'] = top(c, 1.12, 1.7, np.argmax)
    m['under_knee_girth'], m['under_knee_at'] = top(c, 1.0, max(1.02, (1.3 if np.isnan(m['calf_at']) else m['calf_at']) - .02), np.argmin)
    m['ankle_girth'], m['ankle_at'] = top(c, 1.6, 1.94, np.argmin)
    m['calf_over_ankle'] = m['calf_girth'] / m['ankle_girth']
    m['thigh_over_knee'] = m['mid_thigh_girth'] / m['over_knee_girth']
    m['calf_over_under_knee'] = m['calf_girth'] / m['under_knee_girth']
    m['knee_width'], m['knee_depth'] = at(w, 1.0), at(d, 1.0)
    # kneecap: the front falls back under it. The steepest fall between lower thigh and upper shin, over a tenth of the shin
    k = np.arange(.7, 1.301, .02)
    fall = np.array([at(front, t - .05) - at(front, t + .05) for t in k])
    trend = (at(front, .7) - at(front, 1.3)) / .6 * .1
    m['cap_step'], m['cap_at'] = np.nan, np.nan
    if np.isfinite(trend) and not np.isnan(fall).all():
        i = int(np.nanargmax(fall - trend))
        m['cap_step'], m['cap_at'] = float(fall[i] - trend), float(k[i])
    for name, x, a, b in (('calf_back', back, 1.0, 1.86), ('calf_inner', inn, 1.06, 1.80), ('calf_outer', out, 1.06, 1.80), ('thigh_front', front, .24, .96), ('thigh_outer', out, .24, .96)):
        m[name], m[name + '_at'] = belly(u, x, a, b)
    m['form_knee'] = float(np.nanmean(form[(u > .92) & (u < 1.08)]))
    m['form_calf'] = float(np.nanmean(form[(u > 1.2) & (u < 1.6)]))
    m['form_thigh'] = float(np.nanmean(form[(u > .4) & (u < .9)]))
    m['off_axis'] = l['off'] / L
    return m


# ---------------------------------------------------------------- hand
def hand(body):
    """Fingers of the left hand: width and thickness at every joint and between, the free length, the back of the hand."""
    J, V = body.J, body.V
    j = lambda b: J[b + '_l']
    wrist, mid = j('hand'), j('middle_01')
    along = unit(mid - wrist)
    back = np.cross(j('index_01') - j('pinky_01'), along)
    back = unit(back)
    thumb_side = unit(np.cross(along, back))
    if thumb_side @ (j('index_01') - j('pinky_01')) < 0:
        thumb_side = -thumb_side
    size = np.linalg.norm(mid - wrist)
    keep = np.linalg.norm(V - (wrist + mid) / 2 - along * size * .7, axis=1) < 1.9 * size
    cut = Cutter(V, body.T, keep)
    out = dict(size=size, along=along, thumb_side=thumb_side, wrist=wrist, fingers={})
    out['back'] = back = unit(np.cross(thumb_side, along))          # of a left hand: thumb side x fingers points out of its back
    for f in ('thumb',) + FINGERS:
        a, b, c = (j(f'{f}_0{k}') for k in (1, 2, 3))
        d3 = unit(c - b)
        near = V[keep & (np.linalg.norm(V - c, axis=1) < 1.6 * np.linalg.norm(c - b))]
        ray = (near - c) @ d3
        side = np.linalg.norm(near - c - ray[:, None] * d3, axis=1)
        own = near[(side < .45 * np.linalg.norm(c - b)) & (ray > 0)]
        tip = own[((own - c) @ d3).argmax()] if len(own) else c + d3 * np.linalg.norm(c - b)
        tip = c + d3 * ((tip - c) @ d3)
        P = np.array([a, b, c, tip])
        D = [unit(P[k + 1] - P[k]) for k in range(3)]
        up = back
        if f == 'thumb':          # turned about its own length: its flat side is found in its section
            up = _flat(cut, b + (c - b) * .75, D[1], back)
        row = {}
        for tag, k, t in (('mid1', 0, .72), ('pip', 1, 0), ('mid2', 1, .5), ('dip', 2, 0), ('pad', 2, .55)):
            at = P[k] + (P[k + 1] - P[k]) * t
            d = unit(D[k - 1] + D[k]) if t == 0 else D[k]
            n = unit(up - (up @ d) * d)
            e = np.cross(d, n)
            e = e if e @ thumb_side > 0 or f == 'thumb' else -e
            row[tag] = section(cut.loops(at, d), at, e, n)
        web = None
        if f != 'thumb':
            wide = row['pip']['width'] if row['pip'] else size
            n = unit(up - (up @ D[0]) * D[0])
            for t in np.arange(.1, 1, .03):
                q = section(cut.loops(a + (b - a) * t, D[0]), a + (b - a) * t, np.cross(D[0], n), n)
                if q and q['closed'] and q['width'] < 1.55 * wide:
                    web = float(t)
                    break
        out['fingers'][f] = dict(points=P, lengths=[float(np.linalg.norm(P[k + 1] - P[k])) for k in range(3)], rows=row, web=web, up=up)
    # the back of the hand: a cut across the palm just behind the knuckles and one over them
    out['palm'] = {}
    for tag, t in (('knuckles', .93), ('palm', .72)):
        q = [wrist + (j(f'{f}_01') - wrist) * t for f in FINGERS]
        at = np.mean(q, 0)
        loops = cut.loops(at, along)
        r = section(loops, at, thumb_side, back)
        if r:
            r['relief'] = _relief(loops, at, thumb_side, back, [float((p - at) @ thumb_side) for p in q])
        out['palm'][tag] = r
    tip = max(((out['fingers'][f]['points'][3] - wrist) @ along) for f in FINGERS)
    out['length'] = float(tip)
    for f in FINGERS:
        out['fingers'][f]['reach'] = float((out['fingers'][f]['points'][3] - wrist) @ along / tip)
        out['fingers'][f]['knuckle'] = float((out['fingers'][f]['points'][0] - wrist) @ along / tip)
    # the four knuckles lie on one arc: the largest distance from it, in parts of the hand
    x = np.array([(out['fingers'][f]['points'][0] - wrist) @ thumb_side for f in FINGERS]) / tip
    y = np.array([out['fingers'][f]['knuckle'] for f in FINGERS])
    out['arc_off'] = float(np.abs(np.polyval(np.polyfit(x, y, 2), x) - y).max())
    out['thumb_reach'] = float((out['fingers']['thumb']['points'][3] - wrist) @ along / tip)
    u = out['fingers']['thumb']['up']
    d = unit(out['fingers']['thumb']['points'][2] - out['fingers']['thumb']['points'][1])
    b = unit(back - (back @ d) * d)
    out['thumb_turn'] = float(np.degrees(np.arccos(np.clip(abs(u @ b), 0, 1))))
    return out


def _flat(cut, at, d, back):
    """Direction out of the flat side (the nail) of a finger's section: the short axis of its outline."""
    n = unit(back - (back @ d) * d)
    e = np.cross(d, n)
    best = (np.inf, n)
    loops = cut.loops(at, d)
    for a in np.radians(np.arange(0, 180, 5)):
        up = np.cos(a) * n + np.sin(a) * e
        q = section(loops, at, np.cross(d, up), up)
        if q and q['depth'] / q['width'] < best[0]:
            best = (q['depth'] / q['width'], up)
    return best[1]


def _relief(loops, at, right, up, spots):
    """Height of the back of the hand over the four rays against the hollows between them, metres (mean of the three hollows)."""
    t = np.linspace(0, 1, 9)[None, :, None]
    q = np.concatenate([(l[:, None, 0] * (1 - t) + l[:, None, 1] * t).reshape(-1, 3) for l in loops])
    x, y = (q - at) @ right, (q - at) @ up
    spots = np.sort(spots)
    grid = np.linspace(spots[0], spots[-1], 60)
    pad = (spots[-1] - spots[0]) / 40
    top = np.array([y[np.abs(x - g) < pad].max() if (np.abs(x - g) < pad).any() else np.nan for g in grid])
    if np.isnan(top).any():
        return None
    out = []
    for a, b in zip(spots[:-1], spots[1:]):
        k = (grid >= a) & (grid <= b)
        t, g = top[k], grid[k]
        n = max(len(t) // 3, 1)
        l, r = t[:n].max(), t[-n:].max()
        out.append(float(max(((l + (r - l) * (g - g[0]) / max(np.ptp(g), 1e-9)) - t)[n // 2:len(t) - n // 2].max(), 0)))
    return float(np.mean(out))
