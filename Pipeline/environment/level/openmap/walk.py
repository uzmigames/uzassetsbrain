"""An open map judged as a level, not as a picture.   LEVEL_HOME=<Environments/Name> Tools/mesh-venv/Scripts/python.exe Pipeline/environment/level/openmap/walk.py [--write]
It does not trust the plan: it lays the real meshes of the blocks (blocks_kit.py) where blocks.npz puts them and looks at the ground they make, a point every metre.
A player walks up what rises 0.75 m in a metre, falls from any height, swims, climbs out of water that lies less than 0.8 m under the shore, and never climbs a cliff.
  reach     which places and gates are reached on foot; how much of the country can be walked
  holes     ground one gets to that has nothing beside it: one falls out of the world there. The border of the map outside its gates counts too
  traps     ground one falls into and cannot walk out of
  runs      how far one walks in a straight line before the ground steps up or down or the way is shut
  horizon   from points all over the ground, in 16 directions: how many layers stand one behind the other up to the sky
--write leaves Project/map/walk.json, walk.png (green: on foot; orange: by a fall, with a way back; red: no way back; magenta: out of the world; black: nobody gets there) and
plugs.json, the pockets that blocks.py raises with its next run: run blocks.py and this again until holes and traps are 0. A map of 8 km needs about 12 GB of memory."""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, find_objects, label
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import level_home as H   # noqa: E402
import blocks as B   # noqa: E402

C = B.C
KIT, HERE, RISE, SHORE, SIDE = H.BASE, H.MAP, .75, .8, int(2 * C.HALF)
NONE = -1e4


def stamp(name, size):
    """The highest point of a piece over every metre of its square, from the south-west; NONE where there is nothing."""
    d = np.load(KIT / f'{name}.npz')
    t = d['v'][d['f']].astype(float)
    t = t[t[:, :, 2].max(1) > -.4]
    out = np.full(size * size, NONE)
    a = np.arange(size) + .5 - size / 2
    p = np.stack(np.meshgrid(a, a), -1).reshape(-1, 2)
    e1, e2 = t[:, 1, :2] - t[:, 0, :2], t[:, 2, :2] - t[:, 0, :2]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    t, e1, e2, det = (q[np.abs(det) > 1e-7] for q in (t, e1, e2, det))
    for i, q in enumerate(p):
        w = q - t[:, 0, :2]
        u, v = (w[:, 0] * e2[:, 1] - w[:, 1] * e2[:, 0]) / det, (e1[:, 0] * w[:, 1] - e1[:, 1] * w[:, 0]) / det
        ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if ok.any():
            out[i] = (t[ok, 0, 2] * (1 - u - v)[ok] + t[ok, 1, 2] * u[ok] + t[ok, 2, 2] * v[ok]).max()
    return out.reshape(size, size)


def lay():
    """Height of the ground and of the water every metre, and the kind of the water."""
    d = np.load(HERE / 'blocks.npz')
    h, wet, kind = np.full((SIDE, SIDE), NONE, np.float32), np.full((SIDE, SIDE), NONE, np.float32), np.zeros((SIDE, SIDE), np.int8)
    for i, name in enumerate(map(str, d['names'])):
        rows, water = d['rows'][d['rows'][:, 0] == i], next((k for k, w in enumerate(('Water', 'Pool', 'Melt'), 1) if name[3:].startswith(w)), 0)
        size = int(name[8:-2]) if 'Floor' in name else int(''.join(c for c in name if c.isdigit())) if water else 8
        flat = np.zeros((size, size)) if water else stamp(name, size)
        to = wet if water else h
        for turn in range(4):
            q, s = rows[rows[:, 4] == turn], np.rot90(flat, -turn)              # rows run north here, so a turn against the clock on the map is one with the clock in the picture
            r0, c0 = (q[:, 2] + C.HALF - size / 2).round().astype(int), (q[:, 1] + C.HALF - size / 2).round().astype(int)
            for a, b in np.argwhere(s > NONE / 2):
                np.maximum.at(to, (r0 + a, c0 + b), (q[:, 3] + s[a, b]).astype(np.float32))
                if water:
                    kind[r0 + a, c0 + b] = water
    for i, name in enumerate(B.W.NAMES):                                  # a point of their meshes every half metre, so every metre of the ground gets some, whichever way they are turned
        v = np.load(KIT / f'SM_Ramp_{name}.npz')['v'].astype(float)
        v = v[v[:, 2] > -.4]
        for x, y, angle, _lower, _upper, kind_, _rise, low in d['ramps'][d['ramps'][:, 5] == i].astype(float):
            a, b = B.W.turned(x, y, angle, v[:, 0], v[:, 1])
            np.maximum.at(h, tuple(np.floor(q + C.HALF).astype(int).clip(0, SIDE - 1) for q in (b, a)), (B.floor(low) + v[:, 2]).astype(np.float32))
    return h, wet, np.where(wet > h, kind, 0)


def stretches(on):
    """First and last index of every stretch of True, with one point more before it."""
    e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    return [(max(int(a) - 1, 0), min(int(b), len(on) - 1)) for a, b in zip(e[::2], e[1::2])]


def judge(z, m, note, say):
    h, wet, kind = lay()
    say('the blocks are laid')
    n = SIDE
    stand, void = np.where(kind > 0, wet, h), h < NONE / 2
    axis = np.arange(n) + .5 - C.HALF
    deadly = (kind == 3) & ~void
    live = ~(deadly | void)
    s, w, ok, idx = stand.ravel(), (kind > 0).ravel(), live.ravel(), np.arange(n * n, dtype=np.int32).reshape(n, n)
    joined, falls, end, over = [], [], deadly.ravel(), []
    for a, b in ((idx[:, :-1].ravel(), idx[:, 1:].ravel()), (idx[:-1].ravel(), idx[1:].ravel())):
        over += [p[ok[p] & end[o] & (s[p] >= s[o])] for p, o in ((a, b), (b, a))]                 # from a ledge over the melt one falls into it: dead, but not caught
        q = ok[a] & ok[b]
        a, b = a[q], b[q]
        q = np.abs(s[a] - s[b]) <= np.where(w[a] | w[b], SHORE, RISE)
        joined.append((a[q], b[q]))
        falls.append((a[~q], b[~q]))
    a, b = (np.concatenate(q) for q in zip(*joined))
    piece = connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(n * n,) * 2), directed=False)[1]
    del joined, a, b
    say('who gets where')
    # a bridge joins the ground at its two ends
    size = np.bincount(piece[ok], minlength=piece.max() + 1)
    spot = lambda x, y: int(np.clip(y + C.HALF, 0, n - 1)) * n + int(np.clip(x + C.HALF, 0, n - 1))   # noqa: E731
    solid = lambda p: max((piece[k] for a in (-6, -3, 0, 3, 6) for b in (-6, -3, 0, 3, 6) if ok[k := spot(p[0] + a, p[1] + b)]), key=lambda k: size[k], default=0)   # noqa: E731
    ends = np.array([[solid(row['points'][i]), solid(row['points'][j])] for row in note['roads'].values() for i, j in stretches(np.array(row['bridge'], bool))], int).reshape(-1, 2)
    piece = connected_components(csr_matrix((np.ones(len(ends), np.int8), ends.T), shape=(len(size),) * 2), directed=False)[1][piece]
    size = np.bincount(piece[ok], minlength=piece.max() + 1)
    main = size.argmax()
    a, b = (np.concatenate(q) for q in zip(*falls))
    down = s[a] >= s[b]
    k = np.unique(np.r_[piece[np.where(down, a, b)].astype(np.int64) * len(size) + piece[np.where(down, b, a)], np.unique(piece[np.concatenate(over)]).astype(np.int64) * len(size) + main])
    g = csr_matrix((np.ones(len(k), np.int8), (k // len(size), k % len(size))), shape=(len(size),) * 2)
    out, back = np.zeros(len(size), bool), np.zeros(len(size), bool)
    out[breadth_first_order(g, main, return_predecessors=False)] = True
    back[breadth_first_order(g.T.tocsr(), main, return_predecessors=False)] = True
    piece = piece.reshape(n, n)
    got, walked = out[piece] & live, (piece == main) & live
    trap = got & ~back[piece]
    beside = np.ones_like(void)
    beside[2:-2, 2:-2] = void[1:-3, 2:-2] | void[3:-1, 2:-2] | void[2:-2, 1:-3] | void[2:-2, 3:-1]
    hole = got & beside
    r, c = np.nonzero(hole)
    if len(r):
        gate = np.min([np.hypot(axis[c] - x, axis[r] - y) for x, y in C.ENTRY.values()], 0) < 300
        hole[r[gate], c[gate]] = False
    say('holes and traps')
    stops = {**{k: p['at'][:2] for k, p in note['places'].items()}, **{k + ' gate': (p[0] * .985, p[1] * .985) for k, p in note['entries'].items()}}
    lost = [k for k, (x, y) in stops.items() if not walked[int(y + C.HALF) - 6:int(y + C.HALF) + 7, int(x + C.HALF) - 6:int(x + C.HALF) + 7].any()]
    r, c = np.nonzero(walked & (kind == 0))
    q = np.random.default_rng(3).choice(len(r), min(600, len(r)), replace=False)
    spots = np.c_[axis[c[q]], axis[r[q]]]
    line = straight(stand, walked, spots)
    layers, far = horizon(z, spots)
    say('straight lines and horizons')
    names = list(C.REGIONS)
    region = np.stack([m[k.replace(' ', '_')] for k in names]).argmax(0)[np.minimum((r / 4).round().astype(int), C.N - 1), np.minimum((c / 4).round().astype(int), C.N - 1)]
    level, storeys = np.round((stand[r, c] - 2) / B.STEP).astype(int), {}
    for i, k in enumerate(names):
        t = level[region == i]
        share = np.sort(np.bincount(t - t.min()))[::-1] / len(t)
        storeys[k] = {'levels_with_3_percent_or_more': int((share > .03).sum()), 'largest_level_percent': round(100 * float(share[0])), 'nine_tenths_between_m': [int(v) * 4 + 2 for v in np.percentile(t, (5, 95))]}
    return {'walked_km2': round(float(walked.sum()) * 1e-6, 1), 'not_reached': lost, 'holes_m2': int(hole.sum()), 'traps_ha': round(float(trap.sum()) * 1e-4, 2), 'regions': storeys,
            'straight_m': {'middle': round(float(np.median(line))), 'longest_of_16_middle': round(float(np.median(line.max(1)))), 'over_300m_percent': round(100 * float((line > 300).mean()), 1)},
            'horizon': {'layers_mean': round(float(layers.mean()), 1), 'views_with_3_layers_or_more_percent': round(100 * float((layers >= 3).mean())), 'plain_into_the_sky_percent': round(100 * float(((layers < 2) & (far > 400)).mean()), 1), 'cliff_before_the_nose_percent': round(100 * float((far < 60).mean()), 1),
                        'farthest_ground_seen_middle_m': round(float(np.median(far)))}}, walked, got, trap, hole


def straight(stand, walked, spots, turns=16, most=2000):
    """Metres walked straight on from every spot in every direction until the ground has stepped up or down by 3 m or the way is shut."""
    out, first = np.zeros((len(spots), turns)), stand[tuple((spots[:, ::-1] + C.HALF).astype(int).T)]
    for k in range(turns):
        a, live = 2 * np.pi * k / turns, np.ones(len(spots), bool)
        for d in range(2, most, 2):
            c, r = ((spots[:, i] + d * f(a) + C.HALF).astype(int).clip(0, SIDE - 1) for i, f in enumerate((np.cos, np.sin)))
            live &= walked[r, c] & (np.abs(stand[r, c] - first) < 3)
            out[live, k] = d
            if not live.any():
                break
    return out


def horizon(z, spots, turns=16):
    """Layers of the view: how often, looking out, ground hides what lies behind it and farther ground shows over it again. One layer is a plain that runs into the sky.
    Seen from 3.5 m over the ground, the camera behind a player."""
    layers, far = np.ones((len(spots), turns)), np.zeros((len(spots), turns))
    ground = lambda u, v: np.where(np.maximum(np.abs(u), np.abs(v)) < C.HALF, C.at(z, u, v), C.beyond_at(u, v))   # noqa: E731
    eye = C.at(z, *spots.T) + 3.5
    for k in range(turns):
        a = 2 * np.pi * (k + .5) / turns
        top, last = np.full(len(spots), -np.inf), np.full(len(spots), 10.)
        d = 10.
        while d < 15000:
            up = (ground(spots[:, 0] + d * np.cos(a), spots[:, 1] + d * np.sin(a)) - eye) / d
            seen = up > top + 1e-4
            layers[:, k] += seen & (d > last * 1.18) & (d - last > 25)
            last[seen] = d
            top = np.maximum(top, up)
            d *= 1.025
        far[:, k] = last
    return layers, far


def plugs(trap, walked, stand):
    """What the plan does not see and the real meshes show: small pockets between the bank of a ramp and a cliff, ledges in a high wall. Their corners rise to the lowest ground beside them
    that one can walk on; blocks.py takes them from plugs.json with its next run. Rows of row, column, level."""
    level, out = np.load(HERE / 'blocks.npz')['level'].astype(int), []
    at = np.arange(len(level)) * int(B.U)
    spots, count = label(trap)
    for i, s in enumerate(find_objects(spots), 1):
        if (spots[s] == i).sum() < 12:
            continue
        j, k = (np.flatnonzero((at >= q.start - 6) & (at <= q.stop + 6)) for q in s)                 # its corners, and those one block round it
        jj, kk = np.meshgrid(np.arange(max(j[0] - 2, 0), min(j[-1] + 3, len(level))), np.arange(max(k[0] - 2, 0), min(k[-1] + 3, len(level))), indexing='ij')
        part = np.array([(spots[max(8 * a - 5, 0):8 * a + 5, max(8 * b - 5, 0):8 * b + 5] == i).any() for a, b in zip(jj.ravel(), kk.ravel())]).reshape(jj.shape)
        base = np.round((stand[s][spots[s] == i].min() - 2) / B.STEP)
        part &= level[jj, kk] <= base + 1
        walk = np.array([(walked[q] & (np.abs(stand[q] - B.floor(level[a, b])) < .3)).any() for a, b in zip(jj.ravel(), kk.ravel()) for q in [(slice(max(8 * a - 3, 0), 8 * a + 3), slice(max(8 * b - 3, 0), 8 * b + 3))]]).reshape(jj.shape)
        near = binary_dilation(part, np.ones((3, 3)), iterations=2) & ~part & walk
        higher = level[jj, kk][near & (level[jj, kk] > base)]
        if part.any() and len(higher):
            out += [[int(a), int(b), int(higher.min())] for a, b in zip(jj[part], kk[part])]
    return out


def main():
    import look
    t0 = time.time()
    z, _water, _top, m, note = look.load()
    rows, walked, got, trap, hole = judge(z, m, note, lambda *a: print(f'{time.time() - t0:5.0f} s', *a, flush=True))
    print(json.dumps(rows, indent=1))
    for name, q in (('hole', hole), ('trap', trap)):
        r, c = np.nonzero(q)
        cells, count = np.unique(np.c_[c // 40, r // 40], axis=0, return_counts=True)
        print(name, 'at (x, y, m2):', [(int(x * 40 + 20 - C.HALF), int(y * 40 + 20 - C.HALF), int(k)) for (x, y), k in sorted(zip(cells.tolist(), count.tolist()), key=lambda q: -q[1])[:12]])
    if '--write' in sys.argv:
        (HERE / 'walk.json').write_text(json.dumps(rows, indent=1), encoding='utf8')
        h, wet, kind = lay()
        new = plugs(trap, walked, np.where(kind > 0, wet, h))
        old = json.loads(B.PLUGS.read_text()) if B.PLUGS.is_file() else []
        B.PLUGS.write_text(json.dumps(old + new, separators=(',', ':')))
        print(len(new), 'corners more to raise,', len(old), 'before')
        from PIL import Image
        few = lambda q: q.reshape(SIDE // 4, 4, SIDE // 4, 4).any((1, 3))   # noqa: E731
        im = np.full((SIDE // 4, SIDE // 4, 3), 26, np.uint8)
        for q, c in ((got, (206, 150, 60)), (walked, (92, 160, 92)), (trap, (230, 40, 40)), (hole, (255, 0, 255))):
            im[few(q)] = c
        Image.fromarray(im[::-1]).save(HERE / 'walk.png')


if __name__ == '__main__':
    main()
