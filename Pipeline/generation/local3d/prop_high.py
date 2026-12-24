"""The high of a prop, from the mesh of TRELLIS.2 (or Direct3D-V3) to what the prop scripts start from:
    PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib Tools/mesh-venv/Scripts/python.exe Pipeline/generation/local3d/prop_high.py NAME ... [-j N]

Read:    Project/local/NAME-trellis-clean.npz or NAME-direct-clean.npz (clean.py; the newer one), Concept/Props/NAME.png and, for a prop of several substances, NAME-ID.png: the same picture, each substance one
         flat colour (INK in Pipeline/environment/props/props_id.py). The line of NAME in the table P of Project/props_tables.py: (NAME, 0, 'h' or 'l', metres, quarter turns, 'wood iron', options).
Written: Project/kit/raw/NAME.npz, Props/NAME/Project/high.npz and mid.npz; prop_low.py goes on with `--from charts`.

The work is that of Pipeline/environment/props/props.py: real size, foot on the ground, front to -Y, the camera of the picture found from the outline, the substances read through it. Here are the tables of the
biome that correct a generation:
TURN        degrees about the vertical for a piece that came askew; (degrees, lean to one side, height of the foot whose middle is the origin) for one that leans too.
TILT        the flat ones that were pictured on a slope, as a roof is: they are laid down.
FIT         (long, deep, high) in metres for the pieces a house or a wall is built of: what repeats side by side has to have its module, whatever proportions the picture had, and its origin in the middle of its body.
BOTTOMLESS  solid things that came as a skin with little or nothing underneath: filled.
HOLLOWS     {piece: ((x, y, from, to), ...)}: a piece that is full inside but for these places.
SHEET       things thinner than a cell of the grid, such as canvas.
SHUT        {piece: (cells, ((x, y, z), (x, y, z)))}: holes up to so many cells are shut everywhere but in that box, where something hangs free.
COMBED      {piece: (cells shut, cells rounded)}: hay, brush: a smooth body for the low, the stalks come from the bake."""
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / 'Pipeline/environment/props')]
from prop_home import HOME, table  # noqa: E402
import prop_mid  # noqa: E402
import props  # noqa: E402
import props_id  # noqa: E402
import shell  # noqa: E402

P = props.P
TURN, TILT, FIT, BOTTOMLESS, HOLLOWS, SHEET, SHUT, COMBED = [table(k, d) for k, d in (('TURN', {}), ('TILT', ()), ('FIT', {}), ('BOTTOMLESS', ()), ('HOLLOWS', {}), ('SHEET', ()), ('SHUT', {}), ('COMBED', {}))]


def view(name, mats):
    """The colour-ID picture as substances (-1 = ground), and the outline of the one object in it."""
    if len({props_id.INK[m] for m in mats}) < len(mats):
        raise ValueError(f'two substances of {name} have the same flat colour: give one of them another in the table INK, and the picture {name}-ID.png too')
    p = HOME / f'Concept/Props/{name}-ID.png'
    a = np.asarray(Image.open(p if p.is_file() else HOME / f'Concept/Props/{name}.png').convert('RGB')).astype(int)
    if p.is_file():
        i = np.stack([np.abs(a - props_id.INK[m]).sum(-1) for m in mats] + [np.abs(a - 128).sum(-1)], -1).argmin(-1)
        i[i == len(mats)] = -1
        i[(np.ptp(a, -1) < 60) & (a.max(-1) < 200) & (a.max(-1) > 90)] = -1
        i = i[tuple(ndi.distance_transform_edt(a.max(-1) <= 90, return_distances=False, return_indices=True))]          # dark lines are ink of the drawing: they take their neighbour
    else:
        i = np.where(ndi.binary_opening(np.abs(a - np.median(np.r_[a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3)], 0)).sum(-1) > 60, iterations=2), 0, -1)
    lab, _ = ndi.label(ndi.binary_closing(np.pad(i >= 0, 40), iterations=3)[40:-40, 40:-40])
    size = np.bincount(lab.ravel())
    size[0] = 0
    return i, (lab == size.argmax()) & (i >= 0)


def turned(name, degrees, lean=0., foot_high=0.):
    """The piece and its high turned about the vertical, foot in the middle again, brought to its size again. `lean`: degrees about the depth taken out first, of a piece that came leaning to one side; `foot_high`: metres from the ground that count as the foot, whose middle is the origin (0: an eighth of the height)."""
    a, b = np.radians(degrees), np.radians(lean)
    T = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]) @ np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    raw, high = HOME / f'Project/kit/raw/{name}.npz', HOME / f'Props/{name}/Project/high.npz'
    z, h = dict(np.load(raw)), dict(np.load(high))
    v = z['v'] @ T.T
    k = P[name][3] / np.ptp(v[:, :2], 0).max() if P[name][2] == 'l' else P[name][3] / np.ptp(v[:, 2]) if lean and P[name][2] == 'h' else 1.
    v *= k
    low = v[:, 2].min() if lean else 0.
    foot = v[v[:, 2] - low < (foot_high or .12 * v[:, 2].max()), :2]
    o = np.r_[(foot.min(0) + foot.max(0)) / 2, low]
    z.update(v=v - o, n=z['n'] @ T.T)
    h['v'] = (h['v'] @ T.T * k - o).astype(np.float32)
    np.savez(raw, **z)
    np.savez(high, **h)


def laid(name):
    """A flat piece that leans is turned about X until its longest way lies level."""
    raw, high = HOME / f'Project/kit/raw/{name}.npz', HOME / f'Props/{name}/Project/high.npz'
    z, h = dict(np.load(raw)), dict(np.load(high))
    c = np.cov(h['v'][:, 1:].astype(float).T)
    a = .5 * np.arctan2(2 * c[0, 1], c[0, 0] - c[1, 1])
    T = np.array([[1, 0, 0], [0, np.cos(a), np.sin(a)], [0, -np.sin(a), np.cos(a)]])
    v = h['v'] @ T.T
    o = np.r_[(v[:, :2].min(0) + v[:, :2].max(0)) / 2, v[:, 2].min()]
    z.update(v=z['v'] @ T.T - o, n=z['n'] @ T.T)
    h['v'] = (v - o).astype(np.float32)
    np.savez(raw, **z)
    np.savez(high, **h)
    return f'LAID {name} by {np.degrees(a):.1f} degrees\n'


def fitted(name, size):
    """The piece brought to its module along each axis. Deep and high are read on slices along it, the middle one of all counts: a peg or a knot that stands out is not the body."""
    raw, high = HOME / f'Project/kit/raw/{name}.npz', HOME / f'Props/{name}/Project/high.npz'
    z, h = dict(np.load(raw)), dict(np.load(high))
    v = h['v'].astype(float)
    lo, hi = v.min(0), v.max(0)
    slot = np.clip(((v[:, 0] - lo[0]) / (hi[0] - lo[0]) * 24).astype(int), 0, 23)
    ends = np.array([np.percentile(v[slot == i, 1:], (1, 99), axis=0) for i in range(24) if (slot == i).sum() > 50])
    lo[1:], hi[1:] = np.median(ends[:, 0], 0), np.median(ends[:, 1], 0)
    k, o = np.array(size) / (hi - lo), np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    n = z['n'] / k
    z.update(v=(z['v'] - o) * k, n=n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12))
    h['v'] = ((v - o) * k).astype(np.float32)
    np.savez(raw, **z)
    np.savez(high, **h)
    return f'FIT {name} {np.round(hi - lo, 2).tolist()} -> {list(size)} m, factors {np.round(k, 2).tolist()}\n'


def generated(name):
    """The cleaned mesh of the generator that ran last."""
    found = [f for g in ('trellis', 'direct') if (f := HOME / f'Project/local/{name}-{g}-clean.npz').is_file()]
    if not found:
        raise FileNotFoundError(f'no {name}-trellis-clean.npz in {HOME / "Project/local"}: local3d.py and clean.py come first')
    return max(found, key=lambda f: f.stat().st_mtime)


def one(name):
    t = time.time()
    try:
        z = np.load(generated(name))
        done = props.shape(name, z['v'].astype(float), z['f'].astype(np.int64), *view(name, P[name][5].split()))
        if name in TURN:
            turned(name, *np.atleast_1d(TURN[name]))
        lay = laid(name) if name in TILT else ''
        fit = lay + fitted(name, FIT[name]) if name in FIT else lay
        high = np.load(HOME / f'Props/{name}/Project/high.npz')
        v, f = high['v'].astype(float), high['f'].astype(np.int64)

        def body(v_, f_, h, lo, n):                                             # full where nobody sees in
            s = shell.full(v, f, h, lo, n, .03, name in BOTTOMLESS or name in HOLLOWS, HOLLOWS.get(name, ()))[0]
            if name in SHEET:
                s |= shell.sheets(v, f, h, lo, n)
            if name in COMBED:
                s = shell.combed(s, *COMBED[name])
            elif name in SHUT:
                s = shell.shut(s, h, lo, *SHUT[name])
            for a in range(3):                                                  # where a form reaches the edge of the grid its surface would stay open: a hole of a hand's width in a round top.
                q = np.moveaxis(s, a, 0)                                        # Three cells, for the closing of prop_mid.rebuild() fills one that stands alone
                q[:3] = q[-3:] = False
            return s
        if name in COMBED:                                                      # not laid back on the high, which would bring the stalks back
            w, g, h = prop_mid.rebuild(v, f, 1, body)
            w, g = prop_mid.collapse(w, g, prop_mid.MID)
            np.savez(HOME / f'Props/{name}/Project/mid.npz', co=w, tri=g)
            made = f'MID {name} combed -> {len(g)} genus {prop_mid.genus(w, g)} cell {h * 1000:.1f} mm'
        else:
            made = prop_mid.one(name, body)
        return f'HIGH {" ".join(map(str, done))}\n{fit}{made}\n  {time.time() - t:.0f} s'
    except Exception as e:
        return f'FAILED {name}: {type(e).__name__} {e}'


if __name__ == '__main__':
    a = sys.argv[1:]
    j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 2
    (HOME / 'Project/kit/raw').mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(j) as ex:
        out = list(ex.map(one, [x for x in a if x != '-j']))
    print('\n'.join(out))
    sys.exit(any(r.startswith('FAILED') for r in out))
