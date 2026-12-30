"""Does a generated body stand like its four views?   python view_check.py RAW.glb FRONT.png BACK.png LEFT.png

The generator looks through a camera with perspective, the drawn views have none. In a long body (a horse) it then makes what stands far behind smaller and lifts it: hind legs came out at 65 % of their
width and 7 cm above the ground, and nobody saw it in the pictures taken from the front. So every pair of legs is measured against its own picture: the fore legs in the front view, the hind legs in the
back view, both feet against the ground of the side view. A biped has one pair, measured in both. A part without legs (a head) is not judged.
Ends with 1 when something is wrong. Run it after every generation from four views. The same views with a camera of 4 degrees in place of 20 gave hind legs of 92 % and feet on the ground:
camera() names that angle; set it as `fov` in local3d.py.

python view_check.py --views FRONT.png BACK.png [LEFT.png RIGHT.png]      do the views show one body, BEFORE anything is generated?
Seen from far away the outline of the back is the outline of the front in a mirror, so both have the same width over height; and a clay view has the outline of the colour view it was made from. A clay front and back were
once twice as wide as the approved ones, and later a back 23 % wider than its front; every model that looked at them passed them. Run it before the owner sees the views and again before the generation: it ends with 1 when
they do not agree. Limits and the bodies they were tried on: Docs/Lessons/views-front-and-back-one-width.md. The one way round is `"front_and_back_differ": "what differs and why"` (or `left_and_right_differ`) in the board
note (*Views*.json) that carries the sha256 of both pictures."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

NARROW, WIDE, LIFT = .85, 1.18, .012                                             # width of a leg against its picture; height of its foot against the ground of the picture, in body heights

BACK, PIECE, CLAY = (.94, 1.06), (.88, 1.13), (.95, 1.05)                        # back against front: a whole body, a piece of one (an ear and a hind leg that were accepted reach 1.12); clay against its colour view

MIRROR, LEGS = .80, .90                                                          # a whole body: one side against the mirror of the other; below LEGS the two sides also need the same legs in most of the bands near the ground


def mask(picture):
    """The object, cut to its own frame. A white coat on a white ground still counts: outline() below, made for clay, lost half of a white animal."""
    a = Image.open(picture).convert('RGBA')
    a = np.asarray(Image.alpha_composite(Image.new('RGBA', a.size, (225, 225, 225, 255)), a))[..., :3].astype(int)
    n = max(8, a.shape[1] // 80)
    ground = np.median(np.r_[a[:12].reshape(-1, 3), a[:, :n].reshape(-1, 3), a[:, -n:].reshape(-1, 3)], 0)
    m = np.abs(a - ground).max(2) > 22
    rows, cols = np.flatnonzero(m.sum(1) > 5), np.flatnonzero(m.sum(0) > 5)
    if not len(rows) or not len(cols):
        raise ValueError(f'{Path(picture).name}: no object on a plain ground')
    return m[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def width(picture):
    """Width over height of the object."""
    m = mask(picture)
    return m.shape[1] / m.shape[0]


def solid(m):
    """A white coat leaves holes in the mask; closed, they are the animal again."""
    from scipy import ndimage
    k = max(3, m.shape[0] // 60)
    return ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(m, k), iterations=k))[k:-k, k:-k]


def mirrored(one, other):
    """(how much of the outline of `one` lies on the mirror of `other`, 0 to 1; the legs of both in six bands near the ground, where their number differs)"""
    a, b = (np.asarray(Image.fromarray(m).resize((max(1, round(400 * m.shape[1] / m.shape[0])), 400))) for m in (solid(mask(one)), solid(mask(other))[:, ::-1]))
    wide = max(a.shape[1], b.shape[1]) + 40
    fixed = np.zeros((400, wide), bool)
    fixed[:, (wide - a.shape[1]) // 2:][:, :a.shape[1]] = a
    best = 0.
    for at in range(wide - b.shape[1] + 1):
        moved = np.zeros_like(fixed)
        moved[:, at:at + b.shape[1]] = b
        best = max(best, float((fixed & moved).sum() / (fixed | moved).sum()))
    counts = []
    for row in (392, 380, 368, 352, 336, 320):
        here = []
        for m in (a, b):
            d = np.diff(np.r_[0, m[row].astype(int), 0])
            here.append(int((np.flatnonzero(d == -1) - np.flatnonzero(d == 1) > 6).sum()))
        counts.append(tuple(here))
    return best, [c for c in counts if c[0] != c[1]]


def colour_of(clay):
    """The colour view a clay view was made from: the one its .prompt.md names, else the one with the same name and Colour or Rest in the place of Clay. None when there is none."""
    clay = Path(clay)
    side = re.search(r'Front|Back|Left|Right', clay.stem)
    if 'Clay' not in clay.stem or not side:
        return None
    note = clay.with_suffix('.prompt.md')
    named = re.findall(r'[\w-]+\.(?:png|jpg)', note.read_text(encoding='utf8')) if note.is_file() else []
    named += [clay.name.replace('Clay', word) for word in ('Colour', 'Rest')]
    return next((clay.with_name(n) for n in named if 'Clay' not in n and side[0] in n and clay.with_name(n).is_file()), None)


def differs(front, back, key='front_and_back_differ'):
    """The named exception: the reason in the board note that carries the sha256 of both pictures. A new picture ends it."""
    shas = {hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (front, back)}
    for note in sorted(Path(front).parent.glob('*Views*.json')):
        try:
            d = json.loads(note.read_text(encoding='utf8'))
            if shas <= {v.get('sha256') for v in d['views']} and len(str(d.get(key) or '').split()) > 2:
                return d[key]
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return None


def agree(views):
    """views: {'front': picture, 'back': ..., 'left': ..., 'right': ...}, any of them. {'back/front': 1.04, 'clay/colour front': 1.0, ..., 'wrong': [...]}"""
    out, wrong, wide = {}, [], {side: width(p) for side, p in views.items() if p}
    piece = any({'Parts', 'Tack', 'Equipment', 'Props'} & set(Path(p).resolve().parts) for p in views.values() if p)
    if 'front' in wide and 'back' in wide:
        low, high = PIECE if piece else BACK
        out['back/front'] = r = round(wide['back'] / wide['front'], 3)
        if not low <= r <= high:
            reason = differs(views['front'], views['back'])
            if reason:
                out['exception'] = reason
            else:
                wrong.append(f'the back is {r:.0%} as wide as the front ({low:.0%} to {high:.0%} is one body)')
    for one, other in (('front', 'back'), ('left', 'right')):
        if piece or one not in wide or other not in wide:
            continue
        same, legs = mirrored(views[one], views[other])
        out[f'{one} on mirrored {other}'] = round(same, 3)
        bad = [f'the {other} view is another outline than the {one} view: {same:.0%} of the mirror ({MIRROR:.0%} or more is one body)'] if same < MIRROR else []
        if one == 'left' and same < LEGS and len(legs) > 3:
            bad.append(f'the {one} view stands on {legs[-1][0]} legs, the {other} view on {legs[-1][1]}')
        reason = bad and differs(views[one], views[other], f'{one}_and_{other}_differ')
        if reason:
            out['exception'] = reason
        else:
            wrong += bad
    for side in wide:
        colour = colour_of(views[side])
        if colour:
            out[f'clay/colour {side}'] = r = round(wide[side] / width(colour), 3)
            if not CLAY[0] <= r <= CLAY[1]:
                wrong.append(f'the clay {side} is {r:.0%} as wide as {colour.name} ({CLAY[0]:.0%} to {CLAY[1]:.0%})')
    out['wrong'] = wrong
    return out


def of_package(folder, data):
    """What is wrong with the views of a reference package: its front and back, its left and right, and the clay views beside them that were made from these (the newest of each side)."""
    named = {**(data.get('equipped') or {}), **(data.get('anatomy') or {})}
    views = {side: Path(folder) / named[side] for side in ('front', 'back', 'left', 'right') if named.get(side)}
    clays = {}
    for clay in sorted(Path(folder).glob('Concept/*Clay*.png'), key=lambda p: p.stat().st_mtime):
        colour = colour_of(clay)
        for side, picture in views.items():
            if colour and colour.resolve() == picture.resolve():
                clays[side] = clay
    return agree(views)['wrong'] + ['clay views: ' + w for w in (agree(clays)['wrong'] if clays else [])]


def refuse(views):
    """Ends the program with one line when the views do not show one body; before a card or a machine is taken."""
    r = agree(views)
    if r['wrong']:
        raise SystemExit('VIEWS REFUSED, nothing was generated: ' + '; '.join(r['wrong']) + '. Make the wrong view again from the right one, then the owner sees the new version. ' + str({k: v for k, v in r.items() if k != 'wrong'}))
    print('VIEWS ok:', {k: v for k, v in r.items() if k != 'wrong'}, flush=True)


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
    if sys.argv[1:2] == ['--views']:
        refuse(dict(zip(('front', 'back', 'left', 'right'), sys.argv[2:6])))
        sys.exit()
    found = check(*sys.argv[1:5])
    print(line(found))
    sys.exit(bool(found['wrong']))
