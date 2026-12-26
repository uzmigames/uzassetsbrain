"""Does a generated body stand like its four views?   python view_check.py RAW.glb FRONT.png BACK.png LEFT.png

The generator looks through a camera with perspective, the drawn views have none. In a long body (a horse) it then makes what stands far behind smaller and lifts it: hind legs came out at 65 % of their
width and 7 cm above the ground, and nobody saw it in the pictures taken from the front. So every pair of legs is measured against its own picture: the fore legs in the front view, the hind legs in the
back view, both feet against the ground of the side view. A biped has one pair, measured in both. A part without legs (a head) is not judged.
Ends with 1 when something is wrong. Run it after every generation from four views. The same views with a camera of 4 degrees in place of 20 gave hind legs of 92 % and feet on the ground:
camera() names that angle; set it as `fov` in local3d.py."""
import json
import struct
import sys

import numpy as np
from PIL import Image

NARROW, WIDE, LIFT = .85, 1.18, .012                                             # width of a leg against its picture; height of its foot against the ground of the picture, in body heights


def points(glb):
    """Corners of the largest mesh of a GLB, Y up, the front to +Z."""
    with open(glb, 'rb') as f:
        n = struct.unpack('<5I', f.read(20))[3]
        g = json.loads(f.read(n))
        f.read(8)
        start = f.tell()
        a = max((g['accessors'][p['attributes']['POSITION']] for m in g['meshes'] for p in m['primitives']), key=lambda a: a['count'])
        f.seek(start + g['bufferViews'][a['bufferView']].get('byteOffset', 0) + a.get('byteOffset', 0))
        return np.frombuffer(f.read(a['count'] * 12), '<f4').reshape(-1, 3)


def outline(picture):
    """The object of a view on its plain light ground, cut to its box. The faint shadow on the ground does not count."""
    a = np.asarray(Image.open(picture).convert('RGB')).min(2).astype(int)
    ground = np.median(np.r_[a[:8].ravel(), a[:, :8].ravel(), a[:, -8:].ravel()])
    m = a < ground - 38
    rows, cols = np.flatnonzero(m.sum(1) > 5), np.flatnonzero(m.sum(0) > 5)
    return m[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def camera(left):
    """Degrees the generator's camera should see for a set of four views: 4, nearly without perspective, because our views have none. The 20 it was made with doubled the eyes and ears of a head (a pig)
    and shrank the hind legs of a horse. left: the left view; its form does not matter any more."""
    return 4.


def runs(row, least):
    """Where the row meets the object: [(first, end)]. A gap under 1 % of the row is a highlight, not ground."""
    e = np.flatnonzero(np.diff(np.r_[0, row.astype(int), 0]))
    out = []
    for p, q in zip(e[::2], e[1::2]):
        if out and p - out[-1][1] < .01 * len(row):
            out[-1] = (out[-1][0], q)
        else:
            out.append((p, q))
    return [(p, q) for p, q in out if q - p >= least]


def check(glb, front, back, left):
    """{'legs': 0, 2 or 4, 'fore'/'hind' or 'front'/'back': width against the picture, 'hind_lift': share of the height, 'wrong': [...]}"""
    p = points(glb)
    lo, hi = p.min(0), p.max(0)
    tall = hi[1] - lo[1]
    x, up, y = (p[:, 0] - (lo[0] + hi[0]) / 2) / tall, (p[:, 1] - lo[1]) / tall, (p[:, 2] - lo[2]) / (hi[2] - lo[2])        # y: 0 the back end, 1 the front end
    side = outline(left)
    h = len(side)
    feet = [runs(side[-1 - int(s * h)], h * .01) for s in (.04, .07, .10)]
    four = all(len(r) == 2 and r[1][0] - r[0][1] > .15 * h for r in feet)
    out, wrong = {'legs': 4 if four else 2}, []
    for name, picture, half in (('fore' if four else 'front', front, y > .5 if four else y > -1), ('hind' if four else 'back', back, y <= .5 if four else y > -1)):
        m = outline(picture)
        k, px, pz = len(m), x[half], up[half]
        base, shares = pz.min(), []
        for s in np.arange(.03, .30, .01):
            r = runs(m[-1 - int(s * k)], k * .01)
            if len(r) != 2:
                continue
            q = px[np.abs(pz - base - s) < .003]
            a, b = q[q > 0], q[q < 0]
            if len(a) > 20 and len(b) > 20:
                shares.append((np.ptp(a) + np.ptp(b)) / ((r[0][1] - r[0][0] + r[1][1] - r[1][0]) / k))
        if len(shares) >= 5:
            out[name] = round(float(np.median(shares)), 2)
            if not NARROW <= out[name] <= WIDE:
                wrong.append(f'{name} legs {out[name]:.0%} as wide as in the picture')
    if not any(n in out for n in ('fore', 'hind', 'front', 'back')):
        out['legs'] = 0
    elif four:
        cut = (feet[0][0][1] + feet[0][1][0]) // 2                                 # the view from its left: the head looks to the left edge
        low = [h - 1 - np.flatnonzero(part.sum(1) > h * .01)[-1] for part in (side[:, :cut], side[:, cut:])]
        out['hind_lift'] = round(float(up[y <= .5].min() - up[y > .5].min() - (low[1] - low[0]) / h), 3)
        if abs(out['hind_lift']) > LIFT:
            wrong.append(f'hind feet {out["hind_lift"]:+.1%} of the height off the ground of the picture')
    out['wrong'] = wrong
    return out


def line(r):
    if not r['legs']:
        return 'VIEW CHECK: no pair of legs in the views, nothing measured'
    return ('VIEW CHECK FAILED: ' + '; '.join(r['wrong']) + '. Do not go on with this body: README.md, The legs are measured' if r['wrong'] else 'VIEW CHECK ok: ') + ' ' + str({k: v for k, v in r.items() if k != 'wrong'})


if __name__ == '__main__':
    found = check(*sys.argv[1:5])
    print(line(found))
    sys.exit(bool(found['wrong']))
