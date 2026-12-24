"""The colours of every piece brought to those of its picture.     PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python match_tones.py [Name ...]

tones.json has the three first tones of a substance; weather, hollows, damp and soot then darken them, so the finished piece comes out darker than its picture. Here the whole stack is reckoned as UzPainter
lays it, and one shift for each channel and one factor are looked for that bring its middle tone to the picture's -> Project/match.json. props.how() hands them to the substance as `tone`, and every flat
colour is laid with them. Only what has enough pixels on the picture is matched. Its areas have to be right first (areas.py): a substance that lies in the wrong place is matched to the wrong colour."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.spatial import cKDTree

from prop_home import HOME
import paint
import prop_paint as U
import props
import tones as S
import try_paint as W

SPREAD = {**dict.fromkeys(('wood', 'timber', 'bark', 'wattle', 'rope', 'straw'), .7), 'cloth': .4, 'linen': .4, 'iron': .5}                       # share of the contrast on the picture that is the material's, else .75: the rest is light
LEAST = 1500                                                                     # pixels
three = lambda c: np.percentile(c, (20, 50, 80), axis=0)                         # noqa: E731


def lay(base, steps, gain=1., shift=0.):
    c = base.copy()
    for colour, t in steps:
        c = c * (1 - t) + np.clip(colour * gain + shift, 0, 255) * t
    return c


def one(name):
    q = np.load(HOME / f'Project/kit/raw/{name}.npz')
    mats, v, f = [str(x) for x in q['mats']], q['v'].astype(float), q['f'].astype(np.int64)
    Q = paint.Piece(v, f, q['n'].astype(float), q['cav'], q['edge'], q['lab'], mats, q['region'], name)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    area = np.bincount(f.ravel(), np.repeat(area, 3), len(v)) * (Q.n[:, 2] > -.6)
    options, seen, found, lines = props.how(name), S.pixels(name), {}, []
    for m in props.P[name][5].split():
        if 'daub' in options[m] and m not in props.READ.get(name, {}):              # two things under one colour of the map: their tones were read apart and are right as they are
            continue
        w = area * (Q.lab == mats.index(m)) if m in mats else area * 0
        if 'daub' in options[m] and Q.of('wattle').any():                      # its clay lies round the hazel and has tones of its own
            w = w * (cKDTree(v[Q.of('wattle')]).query(v, workers=4)[0] > .14)
        if 'cover' in options[m]:                                        # what is under bark has the bark's own colours
            w = w * (options[m]['cover'](Q) < .1)
        if 'dyed' in options[m]:                                         # another cloth with tones of its own
            w = w * (options[m]['sack'](Q) < .1)
        px = seen.get(m, np.zeros((0, 3)))
        read = props.READ.get(name, {}).get(m)
        if w.sum() < .002 * area.sum() or len(px) < LEAST and not read:
            continue
        pick = np.random.default_rng(0).choice(len(v), 20000, p=w / w.sum())
        rec, keep = U.Steps(), paint.mix
        paint.mix = rec
        try:
            paint.MATERIAL[m](Q, **{k: x for k, x in options[m].items() if k != 'tone'})
        finally:
            paint.mix = keep
        cm, first, later = U.SKIN[m][:3]
        steps = [(np.asarray(c) * 255, (np.ones(len(pick)) if t is None else np.broadcast_to(t, (len(v),))[pick])[:, None] * (first if j < 2 else later)) for j, (c, t) in enumerate(rec)]
        base = W.ground(v[pick], Q.n[pick], f"{options.get('swatch', {}).get(m, U.PHOTO.get(m, m))}_tile.png", cm * options.get('tile', 1.)) * 255
        goal, before = np.array(read, float) if read else three(px), three(lay(base, steps))
        level, shift = 1., np.zeros(3)                                           # one factor for the contrast, one step per channel for the colour: a factor per channel sends the light tones to pink
        for _ in range(8):
            x = three(lay(base, steps, level, shift))
            level = float(np.clip(level * np.clip(SPREAD.get(m, .75) * (goal[2] - goal[0]).mean() / max((x[2] - x[0]).mean(), 1), .8, 1.25), .7, 1.3))
            for _ in range(5):
                shift = np.clip(shift + (goal[1] - three(lay(base, steps, level, shift))[1]) * 1.2, -90, 90)
        after = three(lay(base, steps, level, shift))
        found[m] = [*[round(float(x), 1) for x in shift], round(level, 3)]
        lines.append(f'{name:14}{m:10} picture {goal[1].round().astype(int)} before {before[1].round().astype(int)} after {after[1].round().astype(int)}  shift {shift.round().astype(int)} factor {level:.2f}'
                     f'  spread {(after[2] - after[0]).mean():.0f} of {(goal[2] - goal[0]).mean():.0f}')
    return name, found, lines


if __name__ == '__main__':
    names = sys.argv[1:] or [n for n in props.P if (HOME / f'Project/kit/raw/{n}.npz').is_file()]
    book = HOME / 'Project/match.json'
    with ProcessPoolExecutor(3) as ex:
        got = {}
        for name, found, lines in ex.map(one, names):
            print('\n'.join(lines), flush=True)
            got[name] = found
    match = json.loads(book.read_text()) if book.is_file() else {}               # read only now: the lane and a hand at work match at the same time
    book.write_text(json.dumps(match | got, indent=1), encoding='utf8')
