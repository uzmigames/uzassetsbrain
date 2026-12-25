"""The sheet of twigs a whole biome shares: single leaves (parts.py) are set on small twigs in space and looked at straight from the front.
    python sheet.py RECIPES.py [--season summer|autumn ...]        about ten seconds a season
RECIPES.py (Environments/<Biome>/Project/foliage/recipes.py) has PLANTS (the photographs), OUT, NAME, SHEETS and SEASONS. Written to OUT:
    T_<NAME>_<Sheet>[_<Season>]_BaseColor.png     colour, the cut-out in alpha       _Translucency.png    the light that comes through
    T_<NAME>_<Sheet>_Normal.png (green up)  _ORM.png (occlusion, roughness, metal)   the same for every season
    cells.json    of each cell: its place (u, v from the top), its size in metres, its foot, and how far its leaves reach on every row (cards are trimmed to that)
    twigs.json    of each twig: its leaves (picture, number, place, frame, length) and stems, for the solid version
A twig stands upright in its cell: X right, Y from foot to tip, Z toward the eye. Metres."""
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

import parts

unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)     # noqa: E731


def frame(along, out):
    """side, along, out as the columns of a turn; `along` is kept, `out` only as near as it can be."""
    along = unit(np.asarray(along, float))
    side = unit(np.cross(along, out))
    return np.stack([side, along, np.cross(side, along)], 1)


# ------------------------------------------------ twigs
class Twig:
    def __init__(self, seed):
        self.R, self.leaves, self.stems = np.random.default_rng(seed), [], []

    def stem(self, start, angle, long, thick, bend=.25, rise=0., steps=7):
        """A thin stem that leaves `start` at `angle` (0: up, positive: to the right); its points."""
        R, p, a, line = self.R, np.array(start, float), angle, [np.array(start, float)]
        turn = R.normal() * bend - angle * .25
        for i in range(steps):
            a += turn / steps + R.normal() * .05
            p = p + np.array([np.sin(a), np.cos(a), rise]) * long / steps
            line.append(p.copy())
        self.stems.append((np.array(line), thick, thick * .45))
        return np.array(line), a

    def leaf(self, picture, at, angle, long, tilt=.5, which=None, up=0.):
        """One leaf: its stalk at `at`, pointing to `angle` in the plane of the twig, `tilt`: how far it may turn out of that plane."""
        R = self.R
        along = np.array([np.sin(angle), np.cos(angle), R.normal() * tilt * .5 + up])
        out = np.array([R.normal() * tilt, R.normal() * tilt * .7, 1.])
        name, choice = picture if isinstance(picture, tuple) else (picture, range(8))
        self.leaves.append((name, int(R.choice(list(choice))) if which is None else which, np.array(at) + [0, 0, R.uniform(0, .03) + .02 * up], frame(along, out), long))


def tufted(seed, tall, picture, size, sides=5, crowd=6, loose=2, thick=.0035, spread=.85):
    """Oak: leaves crowd at the end of every shoot."""
    t = Twig(seed)
    R = t.R
    main, end = t.stem((0, 0, 0), R.normal() * .08, tall * .70, thick)
    shoots = [(main, end)]
    for i in range(sides):
        k = (i + .7 + R.uniform(-.2, .2)) / (sides + .9)
        s = (-1) ** i
        at = main[min(int(k * len(main)), len(main) - 2)]
        shoots.append(t.stem(at, s * (spread + R.normal() * .12), tall * .33 * (1.15 - .45 * k), thick * .6, rise=R.normal() * .25))
    for line, a in shoots:
        n = crowd + int(R.integers(-1, 2))
        for q in R.permutation(np.linspace(-1.45, 1.45, n)):
            t.leaf(picture, line[-1] + (R.normal(size=3) * .004), a + q + R.normal() * .10, size * R.uniform(.78, 1.15) * (1 - .10 * abs(q)))
        for q in range(loose):
            t.leaf(picture, line[int(R.integers(2, len(line) - 1))], a + (-1) ** q * R.uniform(.7, 1.2), size * R.uniform(.7, 1.))
    return t


def spray(seed, tall, picture, size, sides=6, pairs=6, thick=.003, spread=.95, fruit=None):
    """Linden, hazel, apple, hawthorn: leaves by turns left and right along flat shoots. fruit: (picture, numbers, size, how many, tilt), in small groups in front."""
    t = Twig(seed)
    R = t.R
    main, end = t.stem((0, 0, 0), R.normal() * .08, tall * .84, thick, steps=12)
    shoots = [(main, end, pairs + 3)]
    for i in range(sides):
        k = (i + .9 + R.uniform(-.2, .2)) / (sides + 1.5)
        at = main[min(int(k * len(main)), len(main) - 2)]
        shoots.append((*t.stem(at, (-1) ** i * (spread + R.normal() * .12), tall * .42 * (1.2 - .65 * k), thick * .6, rise=R.normal() * .2), pairs))
    for line, a, n in shoots:
        for i in range(n):
            k = .15 + .85 * i / max(n - 1, 1)
            at = line[min(int(k * (len(line) - 1) + .5), len(line) - 1)]
            last = i == n - 1
            t.leaf(picture, at, a if last else a + (-1) ** i * R.uniform(.75, 1.25), size * R.uniform(.75, 1.15) * (1.05 - .25 * k))
    if fruit:
        name, choice, big, many, tilt = fruit
        for _ in range(many):
            line, a, _n = shoots[int(R.integers(len(shoots)))]
            at = line[int(R.integers(2, len(line)))]
            t.leaf((name, choice), at + R.normal(size=3) * (.012, .012, 0) - np.array([0, big * .3, 0]), R.uniform(-.7, .7), big * R.uniform(.8, 1.15), tilt=tilt, up=.9)
    return t


def flat(seed, tall, picture, which):
    """A photograph that is a whole twig already."""
    t = Twig(seed)
    t.leaves.append((picture, which, np.zeros(3), np.eye(3), tall))
    return t


def mat(seed, wide, tall, picture, size, many):
    """Leaves that lie over each other like tiles and hide what is under them: ivy seen from the front."""
    t = Twig(seed)
    R = t.R
    for i in range(3):
        t.stem((R.uniform(-.2, .2) * wide, 0, 0), R.normal() * .3, tall * .95, .003, steps=12)
    p = np.c_[R.uniform(-.40, .40, many) * wide, R.uniform(.04, .86, many) * tall]
    keep = np.abs(p[:, 0]) < wide * (.44 - .20 * (p[:, 1] / tall) ** 3)
    for q in p[keep][np.argsort(p[keep][:, 1])]:
        t.leaf(picture, (q[0], q[1], 0), R.normal() * .55 + q[0] / wide, size * R.uniform(.6, 1.15), tilt=.35)
    return t


# ------------------------------------------------ drawing
RUSSET = [(.62, .36, .13), (.70, .47, .17), (.52, .27, .11), (.42, .23, .12), (.66, .52, .20), (.36, .20, .11)]


def turned_brown(p, R, colours=RUSSET, green=.18):
    """A summer leaf in October: its own veins and spots in a colour of autumn, some still green along the midrib."""
    grey = p.rgb @ np.array([.3, .59, .11], np.float32)
    tone = np.clip(grey / max(np.median(grey[p.a > .9]), .05), .45, 1.9)[..., None] ** 1.15
    c = np.array(colours[int(R.integers(len(colours)))], np.float32) * R.uniform(.82, 1.12)
    out = c * tone
    if R.random() < green * 2:
        x = np.abs(np.arange(p.a.shape[1]) - p.foot[0]) / p.a.shape[1]
        k = np.exp(-(x * 5) ** 2)[None, :, None] * R.uniform(.2, .7)
        out = out * (1 - k) + p.rgb * (.95, .85, .6) * k
    return np.clip(out, 0, 1).astype(np.float32)


def dried(p, much, straw=(.60, .50, .30)):
    """Grass at the end of the year: straw from the tip down, what is near the ground still green."""
    grey = p.rgb @ np.array([.3, .59, .11], np.float32)
    tone = np.clip(grey / max(np.median(grey[p.a > .9]), .05), .5, 1.7)[..., None]
    k = much * (1.15 - .75 * (np.arange(len(p.a)) / len(p.a)) ** 1.5)[:, None, None]
    return np.clip(p.rgb * (1 - k) + np.array(straw, np.float32) * tone * k, 0, 1).astype(np.float32)


class Cell:
    def __init__(self, w, h, scale, foot):
        self.w, self.h, self.s, self.o = w, h, scale, foot
        self.rgb, self.a, self.n = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32), np.zeros((h, w, 3), np.float32)
        self.ao, self.rough, self.through = np.ones((h, w), np.float32), np.full((h, w), .8, np.float32), np.zeros((h, w), np.float32)
        self.n[..., 2] = 1
        self.sizes = {}

    def px(self, p):
        return np.array([self.o[0] + self.s * p[0], self.o[1] - self.s * p[1]])

    def over(self, box, a, rgb, n, rough, through, shade=.55):
        """Lays a layer over what is there: what lies under and round it gets darker first."""
        y0, y1, x0, x1 = box
        sigma = .008 * self.s
        pad = int(sigma * 3)
        Y0, Y1, X0, X1 = max(y0 - pad, 0), min(y1 + pad, self.h), max(x0 - pad, 0), min(x1 + pad, self.w)
        big = np.zeros((Y1 - Y0, X1 - X0), np.float32)
        big[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = a
        self.ao[Y0:Y1, X0:X1] *= 1 - shade * cv2.GaussianBlur(big, (0, 0), sigma)
        s, k = np.s_[y0:y1, x0:x1], a[..., None]
        self.rgb[s] = self.rgb[s] * (1 - k) + rgb * k
        self.n[s] = self.n[s] * (1 - k) + n * k
        self.a[s] = self.a[s] + a * (1 - self.a[s])
        for mine, new in ((self.ao, 1.), (self.rough, rough), (self.through, through)):
            mine[s] = mine[s] * (1 - a) + new * a

    def leaf(self, folder, name, which, p, F, long, R, season):
        q = parts.load(folder, name)[which]
        k = long * self.s / q.tall
        shrink = min(1., max(k * 1.25, .05))
        key = name, which, round(shrink, 2)
        if key not in self.sizes:                                            # brought down first, or the warp would skip pixels
            size = max(int(q.a.shape[1] * key[2]), 4), max(int(q.a.shape[0] * key[2]), 4)
            self.sizes[key] = [cv2.resize(im, size, interpolation=cv2.INTER_AREA) for im in (q.rgb, q.a, q.relief)]
        rgb, a, relief = self.sizes[key]
        ky, kx = a.shape[0] / q.a.shape[0], a.shape[1] / q.a.shape[1]
        foot = q.foot[0] * kx, q.foot[1] * ky
        if season == 'autumn' and name in ('grasses', 'herbs'):
            rgb = dried(parts.Part(rgb, a, relief, foot), .80 if name == 'grasses' else .6)
        elif season == 'autumn' and name not in ('ivy', 'spruce', 'blossom', 'flowers'):
            rgb = turned_brown(parts.Part(rgb, a, relief, foot), R)
        else:
            R.random(9)                                                      # the same leaves in every season
            rgb = np.clip(rgb * R.uniform(.80, 1.10) * (1 + R.normal(size=3) * (.05, .02, .04)), 0, 1).astype(np.float32)
        if name == 'grasses':                                                # the foot of a tuft stands in the shade of all its blades
            up = np.clip((1 - np.arange(len(a)) / len(a)) / .45, 0, 1)[:, None, None]
            rgb = (rgb * ((.72, .82, .56) if season == 'summer' else (.88, .80, .60)) * (.42 + .58 * up * up * (3 - 2 * up))).astype(np.float32)
        m = self.s * long / a.shape[0]
        A = m * np.array([[F[0, 0], -F[0, 1]], [-F[1, 0], F[1, 1]]])
        o = self.px(p) - A @ foot
        h, w = a.shape
        c = np.array([(0, 0), (w, 0), (0, h), (w, h)]) @ A.T + o
        x0, y0 = np.maximum(np.floor(c.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(c.max(0)).astype(int) + 1, (self.w, self.h))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        M = np.c_[A, o - (x0, y0)]
        warp = lambda im, edge: cv2.warpAffine(im, M, (int(x1 - x0), int(y1 - y0)), flags=cv2.INTER_LINEAR, borderMode=edge)      # noqa: E731
        alpha = warp(a, cv2.BORDER_CONSTANT)
        X = (np.arange(w, dtype=np.float32) - foot[0]) / w
        Y = (foot[1] - np.arange(h, dtype=np.float32)) / h
        if name in ('spruce', 'blossom', 'flowers'):
            shape = np.stack(np.broadcast_arrays(X[None] * .9, Y[:, None] * .3), -1)
        else:
            shape = np.stack(np.broadcast_arrays(-.38 * np.tanh(X * 9)[None], (Y[:, None] - .45) * .55), -1)                       # folded along the midrib, the tip hangs
        l = np.dstack([relief + shape.astype(np.float32), np.ones((h, w), np.float32)])
        l = warp(l.astype(np.float32), cv2.BORDER_REPLICATE)
        n = unit(l) @ F.T
        n[..., 2] = np.maximum(n[..., 2], .2)
        rough = {'blossom': .62, 'flowers': .62, 'spruce': .72, 'ivy': .50}.get(name, .80 if season == 'autumn' else .58)
        self.over((y0, y1, x0, x1), alpha, warp(rgb, cv2.BORDER_REPLICATE), unit(n), rough, 0. if name == 'spruce' else 1.)

    def stem(self, line, r0, r1, colour):
        q = np.array([self.px(p) for p in line])
        r = np.linspace(r0, r1, len(q)) * self.s
        x0, y0 = np.maximum(np.floor(q.min(0) - r0 * self.s - 2).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(0) + r0 * self.s + 2).astype(int), (self.w, self.h))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32) + .5
        best, off, wide = np.full(xx.shape, 1e9, np.float32), np.zeros((*xx.shape, 2), np.float32), np.ones(xx.shape, np.float32)
        for a, b, ra, rb in zip(q[:-1], q[1:], r[:-1], r[1:]):
            d = b - a
            t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / (d @ d + 1e-9), 0, 1)
            ox, oy, rr = xx - a[0] - d[0] * t, yy - a[1] - d[1] * t, np.maximum(ra + (rb - ra) * t, .9)
            dist = np.hypot(ox, oy) - rr
            on = dist < best
            best[on], off[on], wide[on] = dist[on], np.stack([ox, oy], -1)[on], rr[on]
        a = np.clip(.5 - best, 0, 1)
        nx, ny = off[..., 0] / wide, -off[..., 1] / wide
        n = unit(np.dstack([nx, ny, np.sqrt(np.maximum(1 - nx ** 2 - ny ** 2, .06))]))
        grain = 1 + .16 * np.sin(yy * .9 + 2 * np.sin(xx * .7))
        self.over((y0, y1, x0, x1), a, np.array(colour, np.float32) * grain[..., None], n.astype(np.float32), .85, 0., shade=.3)


def fit(folder, t, w, h, margin=None):
    """Pixels a metre and the pixel of the foot with which a whole twig fills its cell, nothing cut off."""
    ends = [q[0][:, :2] for q in t.stems]
    for pic, which, p, F, long in t.leaves:
        q = parts.load(folder, pic)[which]
        a, b = q.foot[0] / q.tall * long, (q.a.shape[1] - q.foot[0]) / q.tall * long
        ends.append(np.array([p + F @ (x, y, 0) for x in (-a, b) for y in (0, long)])[:, :2])
    ends = np.concatenate(ends)
    lo, hi = ends.min(0), ends.max(0)
    s = min((w - 2 * margin) / (hi[0] - lo[0]), (h - 2 * margin) / (hi[1] - lo[1]))
    return s, np.array([w / 2 - s * (lo[0] + hi[0]) / 2, h - margin + s * lo[1]])


def shone_through(rgb):
    """The colour of the light behind a leaf: green goes to yellow-green. A petal without that yellow in it, white, blue or pink, keeps its own."""
    top = rgb[..., :2].max(-1)
    leafy = np.clip((top - rgb[..., 2]) / np.maximum(top, 1e-3) / .25, 0, 1)[..., None]
    return np.clip(rgb ** .85 * (1.1 + leafy * (np.array([1.15, 1.25, .55]) - 1.1)), 0, 1)


def draw(job):
    folder, spec, season = job
    name, (w, h), (grow, args), colour = spec['name'], spec['px'], spec['twig'], spec.get('stem', (.30, .25, .17))
    t = grow(*args)
    cell = Cell(w, h, *fit(folder, t, w, h, max(8, min(w, h) // 45)))          # clear of the neighbours, also in the smaller copies of the sheet (mips)
    R = np.random.default_rng(sum(map(ord, name)))
    todo = [(float(line[:, 2].mean()) - .012, 'stem', (line, r0, r1, colour)) for line, r0, r1 in t.stems] + [(float(p[2] + F[2, 1] * long * .4), 'leaf', (folder, pic, which, p, F, long)) for pic, which, p, F, long in t.leaves]
    for _, what, a in sorted(todo, key=lambda q: q[0]):
        cell.stem(*a) if what == 'stem' else cell.leaf(*a, R, season)
    a, ao = cell.a, np.clip(cell.ao, .25, 1)
    rgb = parts.bleed(np.clip(cell.rgb / np.maximum(a, 1e-3)[..., None], 0, 1), a) * (.42 + .58 * parts.bleed(ao[..., None], a))
    rgb = rgb * np.array(spec.get('tint', (1, 1, 1)), np.float32)
    n = unit(parts.bleed(cell.n, a))
    # leaves let through a yellower, stronger green than they throw back
    light = shone_through(rgb) * parts.bleed(cell.through[..., None], a)
    rows = []
    for v0 in np.linspace(0, 1, 9):                                          # from the foot (0) to the tip (1)
        y = int(np.clip((1 - v0) * (h - 1), 0, h - 1))
        on = np.flatnonzero((a[max(y - h // 14, 0):y + h // 14 + 1] > .35).any(0))
        rows.append([float(on.min() - 4) / w, float(on.max() + 5) / w] if len(on) else [.49, .51])
    note = {'metres': [w / cell.s, h / cell.s], 'foot': [float(cell.o[0] / w), float(cell.o[1] / h)], 'rows': np.clip(rows, 0, 1).round(4).tolist(), 'cover': float((a > .4).mean())}
    twigs = {'leaves': [[pic, which, p.round(5).tolist(), F.round(5).tolist(), round(long, 5)] for pic, which, p, F, long in t.leaves], 'stems': [[line.round(5).tolist(), r0, r1] for line, r0, r1 in t.stems]}
    byte = lambda x: (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)          # noqa: E731
    return {'rgba': byte(np.dstack([rgb, a])), 'normal': byte(n * .5 + .5), 'orm': byte(np.dstack([parts.bleed(ao[..., None], a)[..., 0], cell.rough, np.zeros_like(a)])), 'light': byte(light), 'note': note, 'twig': twigs}


def bark_strip(spec, w, h):
    """Bark that repeats along the whole width of the sheet and is mirrored round the stem, for branches too thin for a texture of their own."""
    base = Path(spec['tile'])
    colour, height = cv2.imread(str(base))[..., ::-1].astype(np.float32) / 255, cv2.imread(str(base.with_name(base.name.replace('_tile', '_height'))), 0).astype(np.float32) / 255
    rows, times = int(colour.shape[0] * spec['round'] / spec['metres']), spec['repeat']
    turn = lambda im: cv2.resize(np.tile(np.rot90(im)[:rows], (1, times, 1) if im.ndim == 3 else (1, times)), (w, h), interpolation=cv2.INTER_AREA)      # noqa: E731
    c, z = turn(colour), turn(height)
    n = unit(np.dstack([-cv2.Sobel(z, cv2.CV_32F, 1, 0) * 1.6, cv2.Sobel(z, cv2.CV_32F, 0, 1) * 1.6, np.ones_like(z)]))
    byte = lambda x: (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)          # noqa: E731
    return {'rgba': byte(np.dstack([c * spec.get('tint', 1.), np.ones_like(z)])), 'normal': byte(n * .5 + .5), 'orm': byte(np.dstack([.6 + .4 * z, np.full_like(z, .88), np.zeros_like(z)])), 'light': np.zeros((h, w, 3), np.uint8),
            'note': {'metres': [spec['metres'] * times, spec['round']], 'foot': [0, 1], 'rows': [[0, 1]] * 9, 'cover': 1.}}


def bark_tile(spec, side=1024):
    """The three maps of a bark that repeats both ways, for stems thick enough to show it."""
    base = Path(spec['tile'])
    small = lambda im: cv2.resize(im, (side, side), interpolation=cv2.INTER_AREA)                                    # noqa: E731
    colour, z = small(cv2.imread(str(base))).astype(np.float32) / 255, small(cv2.imread(str(base.with_name(base.name.replace('_tile', '_height'))), 0)).astype(np.float32) / 255
    wide = cv2.copyMakeBorder(z, 4, 4, 4, 4, cv2.BORDER_WRAP)                # so that the relief has no seam either
    dx, dy = (cv2.Sobel(wide, cv2.CV_32F, *d)[4:-4, 4:-4] for d in ((1, 0), (0, 1)))
    n = unit(np.dstack([-dx * 2.2, dy * 2.2, np.ones_like(z)])) * .5 + .5
    byte = lambda x: (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)          # noqa: E731
    return {'BaseColor': byte(colour * spec.get('tint', 1.)), 'Normal': byte(n[..., ::-1]), 'ORM': byte(np.dstack([np.zeros_like(z), np.full_like(z, .88), .5 + .5 * z]))}      # BGR


def recipes(path):
    q = importlib.util.spec_from_file_location('recipes', path)
    m = importlib.util.module_from_spec(q)
    q.loader.exec_module(m)
    return m


def main():
    book = recipes(sys.argv[1])
    seasons = [a for a in sys.argv[2:] if not a.startswith('--')] or book.SEASONS
    out = Path(book.OUT)
    out.mkdir(parents=True, exist_ok=True)
    cells, twigs = {}, {}

    def save(name, im):                                                      # what did not change stays as it is, and nobody reads half a file
        file, half = out / f'{name}.png', out / f'{name}.part'
        new = cv2.imencode('.png', cv2.cvtColor(im, cv2.COLOR_RGBA2BGRA if im.shape[-1] == 4 else cv2.COLOR_RGB2BGR), [cv2.IMWRITE_PNG_COMPRESSION, 4])[1].tobytes()
        if not file.is_file() or file.read_bytes() != new:
            half.write_bytes(new)
            half.replace(file)
            print('written:', name)

    with ProcessPoolExecutor(12) as pool:
        for sheet, (W, H, specs) in book.SHEETS.items():
            for season in seasons:
                if season != seasons[0] and not any(s.get('turns') for s in specs):
                    continue
                kinds = {'rgba': np.zeros((H, W, 4), np.uint8), 'normal': np.full((H, W, 3), (128, 128, 255), np.uint8), 'orm': np.full((H, W, 3), (255, 200, 0), np.uint8), 'light': np.zeros((H, W, 3), np.uint8)}
                grown = [s for s in specs if 'twig' in s]
                done = dict(zip([s['name'] for s in grown], pool.map(draw, [(str(book.PLANTS), s, season if s.get('turns') else 'summer') for s in grown])))
                for s in specs:
                    x, y = s['at']
                    w, h = s['px']
                    got = done.get(s['name']) or bark_strip(s, w, h)
                    for k, im in kinds.items():
                        im[y:y + h, x:x + w] = got[k]
                    cells[s['name']] = {'sheet': sheet, 'rect': [x / W, y / H, w / W, h / H], **got['note']}
                    if 'twig' in got:
                        twigs[s['name']] = got['twig']
                tag = '' if season == book.SEASONS[0] else f'_{season.capitalize()}'
                save(f'T_{book.NAME}_{sheet}{tag}_BaseColor', kinds['rgba'])
                save(f'T_{book.NAME}_{sheet}{tag}_Translucency', kinds['light'])
                if not tag:
                    save(f'T_{book.NAME}_{sheet}_Normal', kinds['normal'])
                    save(f'T_{book.NAME}_{sheet}_ORM', kinds['orm'])
    for name, spec in getattr(book, 'BARK', {}).items():
        for kind, im in bark_tile(spec).items():
            cv2.imwrite(str(out / f'T_{book.NAME}_{name}_{kind}.png'), im, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    (out / 'cells.json').write_text(json.dumps(cells, indent=1), encoding='utf8')
    (out / 'twigs.json').write_text(json.dumps(twigs), encoding='utf8')
    print('SHEET', {k: f"{v['cover']:.0%}" for k, v in cells.items()})


if __name__ == '__main__':
    main()
