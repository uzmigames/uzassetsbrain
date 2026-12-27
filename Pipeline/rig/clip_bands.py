"""Is a clip timed and spread like clips of a finished action game? Measures the clips of a GLB and lays them beside clip_bands.json.

  python Pipeline/rig/clip_bands.py FILE.glb [--clip attack_1=attack ...] [--body quadruped] [--all] [--json OUT]
  python Pipeline/rig/clip_bands.py --show attack [--body biped] [--size large]      the bands alone, before a clip is written

A band is the 10th, 50th and 90th percentile over many kinds of creature. A value outside is a question, not a fault: name the reason or change the clip. A value inside
proves nothing about weight, contact or beauty; that is judged in motion. Method, meaning of the words and what is not measured: Docs/Animation-Guide.md.
The kind of clip is read from its name; `--clip NAME=KIND` says it. Metres, seconds, degrees; Y up, facing +Z, as glTF."""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np

BANDS = Path(__file__).with_name('clip_bands.json')
FPS = 30
KINDS = [('knockdown', r'knock|stun|topple|stagger'), ('death', r'death|die|dead'), ('hit', r'(^|_)hit|flinch|hurt'), ('spawn', r'spawn|emerge|rise|appear'), ('dodge', r'dodge|evade|roll'),
         ('cast', r'cast|spell|channel|summon|breath|spit|roar_attack'), ('attack', r'attack|bite|claw|slash|slam|swipe|stab|kick|punch|butt|gore|strike'), ('jump', r'jump|leap'), ('fly', r'fly|flap|glide|hover'),
         ('idle', r'(^|_)idle(_free|_?\d+)?$'), ('emote', r'(^|_)idle_|emote|taunt|roar|look|sniff|stretch|scratch|shake|yawn'), ('run', r'(^|_)(run|gallop|canter|sprint|jog|trot)$'), ('walk', r'(^|_)walk$')]
LOOSE = re.compile(r'twist|corrective|cloth|hair|mane|cape|skirt|weapon|strap|chain|rope|eye|lid|brow|lip|cheek|tongue|(^|_)ear|finger|thumb|index|middle|ring|pinky|metacarpal|socket|attach|grip|(^|_)ik_', re.I)
ROLES = [('tail', r'tail'), ('wing', r'wing'), ('head', r'head|skull'), ('neck', r'neck'), ('spine', r'spine|torso|chest|abdomen|thorax'), ('pelvis', r'pelvis|^(?!.*(^|_)[lr](_|$)).*(^|[_:])hips?(_|$)'), ('leg', r'thigh|knee|calf|shin|femur|tibia|stifle'),
         ('foot', r'ankle|foot|toe|ball|hoof|paw|cannon|pastern|tars'), ('hand', r'wrist|hand|claw'), ('elbow', r'elbow|forearm|lower_?arm|radius'), ('shoulder', r'shoulder|upper_?arm|clavicle|scapula|humerus')]
BODY = ('pelvis', 'spine', 'neck', 'head', 'leg', 'foot', 'shoulder', 'elbow', 'hand')
TURNED = ('pelvis', 'head', 'shoulder', 'elbow', 'hand', 'leg', 'tail', 'wing')


def kind_of(name):
    """The movement a clip is, by its name; None when it says nothing (a start, a stop, a turn, a part of a jump: they have no band)."""
    if re.search(r'start|stop|_to_|turn|bend|lean|pivot|_loop$|_land$|_enter$|_exit$', name, re.I):
        return None
    return next((k for k, rx in KINDS if re.search(rx, name, re.I)), None)


def role(name):
    return 'loose' if LOOSE.search(name) else next((r for r, rx in ROLES if re.search(rx, name, re.I)), 'other')


def multiply(a, b):
    aw, av, bw, bv = a[..., 3:], a[..., :3], b[..., 3:], b[..., :3]
    return np.concatenate([aw * bv + bw * av + np.cross(av, bv), aw * bw - (av * bv).sum(-1, keepdims=True)], -1)


def rotate(q, v):
    t = 2 * np.cross(q[..., :3], v)
    return v + q[..., 3:] * t + np.cross(q[..., :3], t)


def angle(a, b):
    return np.degrees(2 * np.arccos(np.clip(np.abs((a * b).sum(-1)), 0, 1)))


def spread(q):
    """The largest turn of a joint away from its middle pose in the clip."""
    m = (q * np.where((q * q[:1]).sum(-1, keepdims=True) < 0, -1, 1)).mean(0)
    return float(angle(q, m / max(np.linalg.norm(m), 1e-9)).max())


def bend(Q, a, b):
    """How joint b stands against joint a, frame by frame: the whole chain between them in one turn, however many joints it has."""
    return multiply(Q[:, a] * [-1, -1, -1, 1], Q[:, b])


def smooth(x):
    return x if len(x) < 5 else np.convolve(np.pad(x, 1, 'edge'), np.ones(3) / 3, 'valid')


class Figure:
    """The joints of a GLB: names, parents, rest."""

    def __init__(self, names, parent, t, q):
        self.names, self.parent, self.t, self.q = list(names), np.asarray(parent), np.asarray(t, float), np.asarray(q, float)
        self.roles = np.array([role(n) for n in self.names])
        depth = []
        for i in range(len(self.names)):
            p, k = self.parent[i], 0
            while p >= 0:
                p, k = self.parent[p], k + 1
            depth.append(k)
        self.levels = [np.flatnonzero(np.array(depth) == d) for d in range(max(depth) + 1)]
        self.rest = self.world(self.t[None], self.q[None])[0]
        self.body = np.flatnonzero(np.isin(self.roles, BODY))
        self.paced = np.array([i for i in self.body if not re.search(r'(^|_)ball(_|$)', self.names[i], re.I)], int)      # the bands were measured without the hinge of the toes
        at = self.rest[self.body if len(self.body) > 4 else slice(None)]
        self.height = float(np.ptp(at[:, 1])) or 1.0
        first = lambda name: next(iter(np.flatnonzero(self.roles == name)), None)
        self.pelvis, self.head = first('pelvis'), first('head')
        trunk = np.flatnonzero(self.roles == 'spine')
        self.chest = max(trunk, key=lambda i: depth[i]) if len(trunk) else None
        side = lambda name, sign: next((i for i in np.flatnonzero(self.roles == name) if self.rest[i, 0] * sign > .02 * self.height), None)
        self.hands, self.feet = ([i for i in (side(name, 1), side(name, -1)) if i is not None] for name in ('hand', 'foot'))

    def world(self, t, q, turns=False):
        P, Q = np.array(np.broadcast_to(t, q.shape[:2] + (3,)), float), np.array(q, float)
        for level in self.levels[1:]:
            p = self.parent[level]
            P[:, level] = P[:, p] + rotate(Q[:, p], P[:, level])
            Q[:, level] = multiply(Q[:, p], Q[:, level])
        return (P, Q) if turns else P


def read(path, only=None):
    """The figure of a GLB and its clips, or only the ones named: {name: (seconds, places, turns)}, thirty frames a second."""
    data = Path(path).read_bytes()
    size = struct.unpack('<I', data[12:16])[0]
    doc, blob = json.loads(data[20:20 + size]), memoryview(data)[28 + size:]
    nodes = doc['nodes']
    parent = np.full(len(nodes), -1)
    for i, x in enumerate(nodes):
        parent[x.get('children', [])] = i
    figure = Figure([x.get('name', '') for x in nodes], parent, [x.get('translation', (0, 0, 0)) for x in nodes], [x.get('rotation', (0, 0, 0, 1)) for x in nodes])

    def values(i):
        a, k = doc['accessors'][i], {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[doc['accessors'][i]['type']]
        v = doc['bufferViews'][a['bufferView']]
        kind, most = {5126: ('<f4', 1), 5122: ('<i2', 32767), 5120: ('i1', 127)}[a['componentType']]
        return np.frombuffer(blob, kind, a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k).astype(float) / most

    clips = {}
    for clip in doc.get('animations', []):
        if only and clip.get('name') not in only:
            continue
        end = max(float(values(s['input'])[-1, 0]) for s in clip['samplers'])
        n = max(2, round(end * FPS) + 1)
        grid = np.linspace(0, end, n)
        t, q = np.tile(figure.t, (n, 1, 1)), np.tile(figure.q, (n, 1, 1))
        for c in clip['channels']:
            j, what, s = c['target'].get('node'), c['target']['path'], clip['samplers'][c['sampler']]
            if j is None or what not in ('rotation', 'translation'):
                continue
            k, v = values(s['input'])[:, 0], values(s['output'])
            if s.get('interpolation') == 'CUBICSPLINE':
                v = v.reshape(len(k), 3, -1)[:, 1]
            if what == 'rotation':
                for i in range(1, len(v)):
                    if v[i] @ v[i - 1] < 0:
                        v[i] = -v[i]
            x = np.stack([np.interp(grid, k, v[:, a]) for a in range(v.shape[1])], 1)
            if what == 'rotation':
                q[:, j] = x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
            else:
                t[:, j] = x
        clips[clip.get('name', str(len(clips)))] = (end, t, q)
    return figure, clips


def measure(figure, end, t, q, kind):
    """The numbers of one clip, under the same names as in the bands."""
    r, n, dt, H = {'seconds': end}, len(q), end / (len(q) - 1), figure.height
    w = angle(q[1:], q[:-1]) / dt
    use = figure.paced if len(figure.paced) > 4 else np.arange(len(figure.names))
    pace = smooth(w[:, use].mean(1))
    top = pace.max()
    if top < 1:
        return r
    r['peak_over_mean'], r['share_at_rest'], r['share_of_joints_moving'] = top / pace.mean(), (pace < .15 * top).mean(), (w.max(0)[use] > 5).mean()
    for name in TURNED:
        j = np.flatnonzero(figure.roles == name)
        if len(j):
            r[f'turn_{name}'] = max(spread(q[:, k]) for k in j)
    if figure.pelvis is None:
        return r
    P, Q = figure.world(t, q, turns=True)
    if figure.chest is not None:
        r['trunk_bend'] = spread(bend(Q, figure.pelvis, figure.chest))
        if figure.head is not None:
            r['neck_bend'] = spread(bend(Q, figure.chest, figure.head))
    hips = P[:, figure.pelvis]
    up = hips[:, 1]
    r['pelvis_rise'], r['pelvis_drop'], r['pelvis_side'], r['pelvis_ahead'] = (up.max() - up[0]) / H, (up[0] - up.min()) / H, np.ptp(hips[:, 0]) / H, np.ptp(hips[:, 2]) / H
    if kind in ('idle', 'walk', 'run'):
        r['bob'] = np.ptp(up) / H
    if kind in ('death', 'knockdown'):
        low = np.flatnonzero(up < .5 * up[0])
        if len(low):
            r['down_s'] = low[0] * dt
        r['at_rest_s'] = (np.flatnonzero(pace > .05 * top)[-1] + 1) * dt
        r.update(landing(figure, P, pace, dt))
    if kind == 'hit':
        for name, i in {'hips': figure.pelvis, 'head': figure.head}.items():
            if i is not None:
                far = np.linalg.norm(P[:, i] - P[0, i], axis=1) / H
                r[f'{name}_thrown'], r[f'{name}_farthest_s'] = far.max(), far.argmax() * dt
    ends = np.flatnonzero(np.isin(figure.roles, ('hand', 'head', 'foot')))
    tail = np.flatnonzero(figure.roles == 'tail')
    if kind in ('attack', 'cast') and len(ends) and n > 6:
        ends = np.append(ends, tail[-1:])
        v = np.linalg.norm(np.diff(P[:, ends] - hips[:, None], axis=0), axis=2) / dt
        v = np.stack([smooth(v[:, k]) for k in range(len(ends))], 1)
        x = v[:, v.max(0).argmax()]
        a = b = at = int(x.argmax())
        while a > 0 and x[a - 1] > .25 * x[at]:
            a -= 1
        while b < len(x) - 1 and x[b + 1] > .25 * x[at]:
            b += 1
        r['blow_by'] = figure.names[ends[int(v.max(0).argmax())]]
        r['blow_at'], r['windup_s'], r['blow_s'], r['recovery_s'] = (at + .5) / (n - 1), a * dt, (b - a + 1) * dt, (len(x) - 1 - b) * dt
        lo, hi = max(0, at - 12), min(n - 1, at + 8)
        for name, i in {'hips': figure.pelvis, 'chest': figure.chest}.items():
            if i is not None:
                y = smooth(np.linalg.norm(np.diff(P[:, i], axis=0), axis=1) / dt / H)[lo:hi]
                r[f'{name}_speed'], r[f'{name}_peak_s'] = y.max(), (lo + y.argmax() - at) * dt
        low = a + int(up[a:b + 12].argmin())
        r['hips_drop_in_blow'], r['lowest_after_blow_s'] = (up[a] - up[low]) / H, (low - at) * dt
    return r


def landing(figure, P, pace, dt):
    """How a body comes to the ground and what still moves then."""
    up, H, n = P[:, figure.pelvis, 1], figure.height, len(P)
    low = np.flatnonzero(up < .3 * up[0])
    if not len(low):
        return {}
    d = int(low[0])
    while d < n - 1 and up[d + 1] < up[d] - 1e-4 * H:
        d += 1                                              # the first lowest point of the hips: he has landed
    begin, busy = np.flatnonzero(up[:d] > .9 * up[0]), np.flatnonzero(pace > .05 * pace.max())
    r = {'land_s': d * dt, 'fall_s': (d - (begin[-1] if len(begin) else 0)) * dt, 'fall_speed': -(np.diff(up[:d + 1]) / dt).min() / H if d else 0.0,
         'rebound': (up[d:d + 15].max() - up[d]) / H, 'moves_after_landing_s': max(0, busy[-1] + 1 - d) * dt, 'still_at_the_end_s': max(0, n - 2 - busy[-1]) * dt}
    if figure.feet:
        tall = np.max([P[d:, i, 1] - P[0, i, 1] for i in figure.feet], 0) / H
        over = np.flatnonzero(tall > .08)
        r['feet_thrown_up'], r['feet_down_after_s'] = tall.max(), (over[-1] + 1) * dt if len(over) else 0.0
    if figure.hands:
        over = np.flatnonzero((np.max([P[d:, i, 1] for i in figure.hands], 0) - P[-1, figure.hands, 1].max()) / H > .05)
        r['hands_down_after_s'] = (over[-1] + 1) * dt if len(over) else 0.0
    return r


def size_of(height, sizes):
    return next(s for s, most in sizes.items() if most is None or height < most)


def band_for(bands, kind, body='any', size=None):
    """The bands of a kind of clip: those of the body plan; seconds by size, because time grows with the body."""
    got = dict(bands['body'].get(body, {}).get(kind) or bands['body']['any'].get(kind, {}))
    got.update(bands['size'].get(size, {}).get(kind, {}))
    return got


def compare(row, band):
    """[(name, value, band, 'low' | 'in' | 'high')]. The edge itself is in: a value is rounded as the bands are."""
    out = []
    for name, (lo, mid, hi) in band.items():
        if isinstance(row.get(name), (int, float, np.floating)):
            v = round(float(row[name]), 0 if name.startswith('turn_') or name.endswith('_bend') else 2)
            out.append((name, v, (lo, mid, hi), 'low' if v < lo else 'high' if v > hi else 'in'))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('file', nargs='?')
    p.add_argument('--clip', action='append', default=[], metavar='NAME=KIND')
    p.add_argument('--body', default='any')
    p.add_argument('--size')
    p.add_argument('--show', metavar='KIND')
    p.add_argument('--all', action='store_true', help='also what lies inside')
    p.add_argument('--json')
    a = p.parse_args(argv)
    bands = json.loads(BANDS.read_text(encoding='utf-8'))
    if a.body not in bands['body']:
        p.error('--body is one of ' + ', '.join(bands['body']))
    if a.show:
        for name, b in band_for(bands, a.show, a.body, a.size).items():
            print(f'{name:24}', *(f'{x:8g}' for x in b))
        return 0
    if not a.file:
        p.error('a file, or --show KIND')
    figure, clips = read(a.file)
    size = a.size or size_of(figure.height, bands['sizes_m'])
    said = dict(x.split('=', 1) for x in a.clip)
    print(f'{Path(a.file).name}: {len(clips)} clips, {figure.height:.2f} m ({size}), body {a.body}')
    out, unknown = {}, []
    for name, (end, t, q) in clips.items():
        kind = said.get(name) or kind_of(name)
        if not kind or end <= 0 or not band_for(bands, kind, a.body, size):
            unknown.append(name)
            continue
        row = measure(figure, end, t, q, kind)
        got = compare(row, band_for(bands, kind, a.body, size))
        off = [g for g in got if g[3] != 'in']
        if len(row) == 1:
            print(f'{name}: hardly a joint moves')
        out[name] = {'kind': kind, 'values': {k: round(v, 3) if not isinstance(v, str) else v for k, v in row.items()}, 'outside': {g[0]: g[3] for g in off}}
        print(f'{name} ({kind}, {end:.2f} s): {len(got) - len(off)} of {len(got)} inside')
        for g in got if a.all else off:
            print(f'    {g[0]:24} {g[1]:8g}  {g[3]:4}  {g[2][0]:g} / {g[2][1]:g} / {g[2][2]:g}')
    if unknown:
        print('no band, not measured:', ', '.join(unknown))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
