"""The paint of the props, by recipe: every substance is built in layers from what the piece is and where each point lies on it (open edge, hollow, underside, height, what stands above it), never from
the picture; the picture gives only the tones of each substance (tones.py).   paint(P, how) -> colour (sRGB 0-1), roughness, metal, heat per vertex.
One colour and its mask are one step: prop_paint.py writes the same steps down as layers of a project of UzPainter, with masks for every texel. What is finer than the points (pores, wood fibre, rust scale,
weave) is the photographed swatch of the substance.

Here: the dark and dirty stone, iron, wood, cloth ... of dungeons and ruins. paint_country.py: fieldstone, timber, bark, wattle, straw, moss, leaf, plaster, linen, soil in daylight. paint_flesh.py: meat, gut,
organ, hide, horn, roast, stew. A new substance is one more function (Q, **options) -> C, roughness, metal, heat in RECIPE, with its line in SKIN of prop_paint.py and its photograph.

Options of every substance (last place of the line of the piece in P): 'tone': (red, green, blue added in 0-255, factor), written by match_tones.py."""
import numpy as np
from scipy import fft, ndimage as ndi, sparse
from scipy.spatial import cKDTree

import areas
from prop_home import TABLES, table
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
rgb = lambda *c: np.array(c, float) / 255
mix = lambda a, b, t: a + (b - a) * np.asarray(t)[..., None]
_V = {}


def noise(p, size, seed=0, beta=2.1):
    """Solid noise, zero mean and unit deviation; `size` = metres of its largest blobs (one number, or one per axis)."""
    k = (seed % 5, beta)
    if k not in _V:
        n = 96; w = fft.rfftn(np.random.default_rng(k[0]).standard_normal((n,) * 3, np.float32), workers=1); a = [np.fft.fftfreq(n) * n] * 2 + [np.fft.rfftfreq(n) * n]; r = np.sqrt(a[0][:, None, None] ** 2 + a[1][None, :, None] ** 2 + a[2][None, None] ** 2); r[0, 0, 0] = 1e9; x = fft.irfftn(w * r ** -beta * (r >= 2.5), s=(n,) * 3, workers=1); _V[k] = ((x - x.mean()) / x.std()).astype(np.float32)
    V = _V[k]; return ndi.map_coordinates(V, ((p / np.asarray(size) / 4 + [.137 * seed, .291 * seed, .513 * seed]) * 96).T, order=1, mode='grid-wrap')


def cells(p, size, seed=0):
    """Distance to the nearest and the second nearest of random points, in units of `size`: scale, plates, spots."""
    lo, hi = p.min(0) - 2 * size, p.max(0) + 2 * size; n = int(np.prod((hi - lo) / size)); n = min(n, 400000); q = lo + (hi - lo) * np.random.default_rng(seed).random((n, 3)); d, i = cKDTree(q).query(p, k=2); return d[:, 0] / size, d[:, 1] / size, np.random.default_rng(seed + 1).random(n)[i[:, 0]]


# The way the wood of a flat piece runs, where its form does not say it: a board as wide as long, or one that lies fused with its neighbours, gets a grain that runs into the board and shows as dots.
# {'PlankA': 'x', 'BoardWall': 'zx'}: the first way holds; the second one for a region at least three times as long along it.
GRAIN = table('GRAIN', {})
BARRED = ('wood', 'timber', 'wattle')                                           # substances of bars and boards


class Piece:
    """v metres, f, n; cav 0-1 (.5 flat, 1 deep), edge 0-1, ao 0-1 (1 open), sky 0-1 (open to above), lab index into mats, grain unit vector per vertex.
    `name`: which way its wood and straw run is then read from the tables GRAIN and CLICKS and from the function way() of the biome, and for the rest from its form.
    Hollow, edge and region change from one point to the next on a generated high (a thin double skin, cut to 420,000 triangles), and every texel takes the nearest point: it lies as a camouflage of dots over the
    relief. So the regions go by the vote of the points round, the hollows by their mean; the fine hollows come from the baked curvature. The inner skin sees no sky at all and lies a few millimetres under the
    outer one: of the points round, the open half counts."""
    def __init__(s, v, f, n, cav, edge, lab, mats, region, name=None):
        near = cKDTree(v).query(v, k=24, workers=4)[1]; row = np.repeat(np.arange(len(v)), near.shape[1])
        for _ in range(4): votes = sparse.csr_matrix((np.ones(near.size, np.float32), (row, region[near].ravel())), (len(v), int(region.max()) + 1)); region = np.asarray(votes.argmax(1)).ravel()
        for _ in range(3): cav, edge = cav[near].mean(1), edge[near].mean(1)
        s.v, s.f, s.n, s.cav, s.edge, s.lab, s.mats, s.region = v, f, n, cav, edge, lab, mats, region; s.h = v[:, 2].max(); s.z = v[:, 2]
        s.ao, s.sky = [np.partition(x[near], 11, axis=1)[:, 12:].mean(1)[near].mean(1) for x in occlusion(v, n)]; s.grain, s.way = grain(v, f, n, region)
        if name: s.way = ways(name, v, n, lab, mats, region, s.way.copy())
        g = s.way - n * (s.way * n).sum(1, keepdims=True); l = np.linalg.norm(g, axis=1, keepdims=True); s.grain = np.where(l > .15, g / np.maximum(l, 1e-6), s.grain)
    def of(s, m): return s.lab == s.mats.index(m) if m in s.mats else np.zeros(len(s.v), bool)
    def below(s, m, reach=.6, wide=.05):
        """How much stands just under material m: the way of its rust, wax or blood."""
        a = s.of(m); out = np.zeros(len(s.v))
        if a.sum() < 20: return out
        q = s.v[a]; q = q[np.random.default_rng(2).choice(len(q), min(len(q), 60000), False)]; k = np.array([1, 1, wide / reach])
        for drop in (.0, .35, .8): d, i = cKDTree(q * k).query((s.v + [0, 0, reach * drop * .5]) * k, distance_upper_bound=wide * 2.2); ok = np.isfinite(d); dz = np.zeros(len(d)); dz[ok] = q[i[ok], 2] - s.v[ok, 2]; g = np.exp(-(np.where(ok, d, 9) / wide) ** 2) * (dz > -.02) * np.clip(1 - dz / reach, 0, 1); out = np.maximum(out, g)
        return out


def ways(name, v, n, lab, mats, region, way):
    """The way the wood runs on a named piece: GRAIN for flat boards; else along the poles that were clicked, or along every rail, spoke and rim, read on the form, while boards and blocks keep the way of their
    region. way(name, v, n, lab, mats) of the biome has the last word: directions, or (directions, where), or None."""
    if name in GRAIN:
        axes = np.eye(3)[['xyz'.index(c) for c in GRAIN[name]]]
        for k in np.unique(region):
            r = region == k; size = np.ptp(v[r] @ axes.T, 0); way[r] = axes[1] if len(axes) > 1 and size[1] > 3 * size[0] else axes[0]
        return way
    wood = np.isin(lab, [i for i, m in enumerate(mats) if m in BARRED])
    if name in areas.POLES: w, on = areas.along(name, v); way[on] = w[on]
    elif wood.any():
        w, long = areas.local_way(v[wood]); wide = long < 2.2; far, more = areas.local_way(v[wood], .42, .05); w[wide], long[wide] = far[wide], more[wide]          # a shaft or a post is as wide as the first look reaches
        sure, rest = np.flatnonzero(wood)[long > 2.2], np.flatnonzero(wood)[long <= 2.2]
        if len(sure): way[sure] = areas.settled(w[long > 2.2])
        # where a brace meets a leg the look finds no bar, and the leg went on in the way of its region, 25 degrees off: a line across it with other wood above and below.
        # Such a point goes on as the nearest sure one of its region does
        for k in np.unique(region[rest]):
            here, know = rest[region[rest] == k], sure[region[sure] == k]
            if len(know) > 200: d, i = cKDTree(v[know]).query(v[here], distance_upper_bound=.5, workers=4); way[here[d < .5]] = way[know[i[d < .5]]]
    told = getattr(TABLES, 'way', lambda *a: None)(name, v, n, lab, mats)
    if told is not None:
        w, on = told if isinstance(told, tuple) else (told, np.ones(len(v), bool)); way[on] = w[on]
    way[(way * [.83, .47, .30]).sum(1) < 0] *= -1                           # one sense for all: where it turned round, the photograph was laid mirrored from one side of a line to the other
    return way


def occlusion(v, n, N=56, res=220):
    """Openness from depth views all round the piece."""
    g = (np.arange(N) + .5) / N; ph = np.arange(N) * 2.399963; D = np.stack([np.sqrt(1 - (1 - 1.8 * g) ** 2) * np.cos(ph), np.sqrt(1 - (1 - 1.8 * g) ** 2) * np.sin(ph), 1 - 1.8 * g], 1); L = np.ptp(v, 0).max() * 1.02; c = (v.min(0) + v.max(0)) / 2; ao, wa, sk, ws = (np.zeros(len(v)) for _ in range(4))
    for d in D:
        a = np.cross(d, [0, 0, 1] if abs(d[2]) < .9 else [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a); q = v - c; px = np.clip(((q @ a / L + .5 * 1.42) / 1.42 * res), 0, res - 1).astype(int); py = np.clip(((q @ b / L + .5 * 1.42) / 1.42 * res), 0, res - 1).astype(int); k = py * res + px; t = q @ d; far = np.full(res * res, -np.inf); np.maximum.at(far, k, t); far = ndi.maximum_filter(far.reshape(res, res), 3).ravel(); w = np.clip(n @ d, 0, 1); open_ = np.exp(-np.clip(far[k] - t - L * 1.42 / res * 2.2, 0, None) / (.10 * L)); ao += w * open_; wa += w; u = w * max(d[2], 0); sk += u * open_; ws += u
    return ao / np.maximum(wa, 1e-3), np.where(ws > .05, sk / np.maximum(ws, 1e-3), 0) * np.clip(ws / (N * .08), 0, 1)


def grain(v, f, n, region):
    """The long way of every region (plank, bar, rope): the direction along which its normals change least."""
    e = np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]; d = n[e[:, 0]] - n[e[:, 1]]; t = v[e[:, 1]] - v[e[:, 0]]; L = np.linalg.norm(t, axis=1) + 1e-9; k = int(region.max()) + 1; r = region[e[:, 0]]; T = np.zeros((k, 3, 3)); w = 1 / L
    for a in range(3):
        for b in range(3): T[:, a, b] = np.bincount(r, d[:, a] * d[:, b] * w, k)
    C = np.zeros((k, 3, 3)); cnt = np.bincount(region, minlength=k); m = np.stack([np.bincount(region, v[:, a], k) for a in range(3)], 1) / np.maximum(cnt, 1)[:, None]; q = v - m[region]
    for a in range(3):
        for b in range(3): C[:, a, b] = np.bincount(region, q[:, a] * q[:, b], k) / np.maximum(cnt, 1)
    T /= np.maximum(np.trace(T, axis1=1, axis2=2), 1e-9)[:, None, None]; C /= np.maximum(np.trace(C, axis1=1, axis2=2), 1e-12)[:, None, None]; g = np.linalg.eigh(C - T * .8)[1][:, :, -1]; way = g[region]
    g = way - n * (way * n).sum(1, keepdims=True); l = np.linalg.norm(g, axis=1, keepdims=True); up = np.cross(n, [1., 0, 0]); return np.where(l > .15, g / np.maximum(l, 1e-6), up / np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6)), way


def unfold(P):
    """UV0 in metres for the detail texture: u runs along the grain of the region, v across it, on the side of the region each face belongs to."""
    k = P.f[:, 0]; g = P.way[k]; a = np.cross(g, np.where(np.abs(g[:, 2:]) < .8, [[0, 0, 1.]], [[1., 0, 0]])); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(g, a); p = P.v[P.f]; fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); side = np.abs((fn * b).sum(1)) > np.abs((fn * a).sum(1)); c = np.where(side[:, None], a, b)
    return np.stack([np.einsum('fij,fj->fi', p, g), np.einsum('fij,fj->fi', p, c) + (P.region[k] % 97)[:, None] * .37], -1).astype(np.float32)


# ------------------------------------------------ materials: colour, roughness, metal, heat
def stone(P, warm=1.0, soot=0.0):
    v, c, e = P.v, P.cav, P.edge; big, mid, fine = noise(v, .9, 1), noise(v, .22, 2), noise(v, .05, 3, 1.4)
    C = mix(rgb(62, 55, 52), rgb(96, 86, 81), ss(-1.3, 1.5, .8 * big + .6 * mid + .35 * fine)); C = mix(C, rgb(45, 42, 44), ss(.5, 1.6, noise(v, .5, 4)) * .7)      # burnt, denser stone in clouds
    ox = ss(.55, 1.5, .7 * noise(v, .35, 5) + .6 * noise(v, .08, 6, 1.6) + .5 * (P.z < .3)); C = mix(C, rgb(116, 72, 47), ox * .55 * warm)                                 # iron in the stone bleeds out as brown bloom
    run = ss(.5, 1.6, noise(v, (.05, .05, 1.1), 7)) * (np.abs(P.n[:, 2]) < .5); C = mix(C, rgb(40, 35, 33), run * .55); C = mix(C, rgb(136, 126, 117), ss(1.0, 1.9, noise(v, (.04, .04, .8), 8)) * (np.abs(P.n[:, 2]) < .4) * .35)          # soot and lime runs
    chip = np.clip(e * 1.5, 0, 1) * ss(-.6, .8, mid + .5 * fine); C = mix(C, rgb(140, 127, 117), chip * .62); C = mix(C, rgb(27, 23, 22), ss(.60, .95, c) * .80)
    r = .86 - .10 * ss(.3, 1.4, mid) + .06 * chip; return C, r, np.zeros(len(v)), np.zeros(len(v))


def iron(P, rust=1.0, polish=0.0):
    v, c, e = P.v, P.cav, P.edge; mid, fine = noise(v, .16, 11), noise(v, .035, 12, 1.4); d0, _, pick = cells(v, .022, 13)
    C = mix(rgb(56, 48, 46), rgb(82, 70, 66), ss(-1, 1.2, mid + .5 * fine)); wet = ss(-.5, 1.1, .7 * noise(v, .30, 14) + .5 * fine + 1.1 * (c - .5) - .4 * P.sky + .25) * rust
    C = mix(C, rgb(96, 55, 38), wet * .85); C = mix(C, rgb(146, 82, 45), ss(.45, 1.3, .8 * noise(v, .09, 15) + .7 * fine) * wet * .75); C = mix(C, rgb(62, 32, 25), ss(.5, 1.2, noise(v, .12, 16)) * wet * .6)     # brown rust, live orange bloom, old dark scale
    flake = (pick > .70) * ss(.75, .35, d0) * ss(-.4, .8, mid); C = mix(C, rgb(44, 36, 35), flake * .5); bare = np.clip(e * 1.7 - .25, 0, 1) * ss(-.8, .6, fine + .4 * mid); C = mix(C, rgb(158, 142, 131), bare * (.55 + .35 * polish)); C = mix(C, rgb(24, 18, 16), ss(.62, .95, c) * .8)
    if polish: C = mix(C, rgb(120, 112, 107), polish * ss(.3, 1.0, P.n[:, 2] + .3 * mid) * .7)
    r = .62 + .28 * wet - .22 * bare - .10 * polish; m = np.clip(.55 - .5 * wet + .5 * bare + .3 * polish, 0, 1); return C, r, m, np.zeros(len(v))


def wood(P, char=.35, pale=0.0):
    v, c, e, g = P.v, P.cav, P.edge, P.grain; along = (v * g).sum(1, keepdims=True); q = v - g * along * .94; plank = np.random.default_rng(21).random(int(P.region.max()) + 1)[P.region]
    fib, vein, blot = noise(q, .028, 21, 1.3), noise(q, .085, 22, 1.7), noise(v, .30, 23); C = mix(rgb(50, 38, 32), rgb(112, 88, 72), ss(-1.5, 1.6, .9 * fib + .8 * vein + .4 * blot + 1.6 * (plank - .5))); C = mix(C, rgb(138, 122, 108), ss(.4, 1.6, blot + .5 * vein + .5 * fib + P.sky * .8 - .3) * (.38 + pale)); C = mix(C, rgb(104, 64, 40), ss(.5, 1.5, noise(v, .2, 24) + .4 * vein) * .45)          # weathered silver, tannin red
    burnt = ss(.35, 1.2, noise(v, .45, 25) + .3 * fib + 1.6 * (char - .5)); d0, d1, _ = cells(q * [1, 1, 1], .045, 26); C = mix(C, rgb(30, 26, 26), burnt * .9); C = mix(C, rgb(72, 66, 63), burnt * ss(.10, .02, d1 - d0) * .55)                                      # charcoal with its checked skin
    C = mix(C, rgb(150, 126, 104), np.clip(e * 1.4 - .15, 0, 1) * ss(-.6, .8, fib) * .55 * (1 - burnt)); C = mix(C, rgb(25, 18, 15), np.maximum(ss(.60, .9, c), .8 * ss(.8, 1.7, fib + .35 * vein)) * .88); foot = ss(.22, .0, P.z) * .5; C = mix(C, rgb(40, 32, 28), foot)
    rust = P.below('iron', .28, .025); C = mix(C, rgb(88, 48, 31), rust * .6 * ss(-1, .6, vein)); return C, .84 - .16 * burnt * ss(0, 1, fib), np.zeros(len(v)), np.zeros(len(v))


def cloth(P, dye=(98, 62, 54), fade=(128, 98, 84), dirt=(44, 33, 29)):
    v, c, e = P.v, P.cav, P.edge; mid, fine, thr = noise(v, .22, 31), noise(v, .04, 32, 1.4), noise(v, (.012, .012, .3), 33, 1.2); C = mix(rgb(*dye), rgb(*fade), ss(-.2, 1.5, .8 * mid + .5 * fine + 1.2 * e + .4 * thr)); C = mix(C, rgb(*dirt), ss(.45, .9, c + .10 * mid) * .8)
    low = ss(.42, .05, P.z / P.h + .06 * mid); C = mix(C, rgb(*dirt), low * .75); C = mix(C, rgb(24, 19, 18), ss(1.0, 1.7, noise(v, .5, 34) + .3 * fine + .6 * low) * .8); C = mix(C, rgb(120, 78, 50), ss(.9, 1.7, noise(v, .13, 35)) * .4)                    # soaked hem, burns, old stains
    return C, .92 - .05 * fine.clip(-1, 1), np.zeros(len(v)), np.zeros(len(v))


def rope(P):
    v = P.v; C = mix(rgb(82, 60, 42), rgb(158, 126, 92), ss(-1.2, 1.4, noise(v, .10, 41) + .7 * noise(v, .02, 42, 1.2) + 1.2 * P.edge)); return mix(C, rgb(34, 25, 20), ss(.52, .85, P.cav) * .85), np.full(len(v), .93), np.zeros(len(v)), np.zeros(len(v))


def bone(P, age=1.0):
    v, c, e = P.v, P.cav, P.edge; big, mid, fine = noise(v, .35, 51), noise(v, .10, 52), noise(v, .025, 53, 1.3); C = mix(rgb(104, 78, 60), rgb(168, 140, 113), ss(-1.1, 1.7, .7 * big + .7 * mid + .4 * fine)); C = mix(C, rgb(90, 52, 35), ss(.0, 1.3, noise(v, .16, 54) + .6 * fine + .6 * (1 - P.ao)) * .8 * age)
    C = mix(C, rgb(46, 33, 26), ss(.54, .86, c) * .88); C = mix(C, rgb(196, 172, 144), np.clip(e * 1.4 - .2, 0, 1) * .5); C = mix(C, rgb(52, 42, 37), ss(.30, .0, P.z / P.h + .08 * mid) * .55); C = mix(C, rgb(38, 32, 30), ss(1.1, 1.9, noise(v, .28, 55) + .3 * fine) * .7); return C, .66 + .12 * ss(0, 1, mid) - .10 * np.clip(e, 0, 1), np.zeros(len(v)), np.zeros(len(v))


def wax(P, lit=1.0):
    v = P.v; C = mix(rgb(118, 88, 62), rgb(176, 148, 116), ss(-1, 1, noise(v, .06, 61) + .5 * noise(v, .015, 62, 1.2))); C = mix(C, rgb(222, 198, 162), .55 * lit); C = mix(C, rgb(74, 50, 35), ss(.5, .85, P.cav) * .75); C = mix(C, rgb(70, 52, 42), ss(.4, 1.5, noise(v, .09, 63)) * (.6 - .3 * lit)); return C, np.full(len(v), .46), np.zeros(len(v)), lit * (ss(.4, .95, P.n[:, 2]) * .5 + .12)


def coal(P, glow=1.0):
    v, c = P.v, P.cav; d0, d1, pick = cells(v, .05, 71); C = mix(rgb(22, 19, 19), rgb(48, 43, 42), pick); C = mix(C, rgb(142, 134, 128), ss(.35, .9, P.n[:, 2] + .35 * noise(v, .06, 72)) * ss(-.2, .9, noise(v, .09, 73)) * (.25 + .5 * min(glow, 1))); return C, .88 - .3 * (pick > .8), np.zeros(len(v)), glow * np.clip(ss(.58, .95, c) + ss(.07, .0, d1 - d0) * .55, 0, 1) * ss(-.7, .9, noise(v, .12, 74) + .3 + .5 * ss(.8, .3, P.ao))


def clay(P):
    v, c, e = P.v, P.cav, P.edge; mid, fine = noise(v, .2, 81), noise(v, .04, 82, 1.4); throw = noise(v, (.6, .6, .03), 83, 1.2); pot = np.random.default_rng(84).random(int(P.region.max()) + 1)[P.region]; C = mix(rgb(80, 54, 43), rgb(132, 88, 64), ss(-1.2, 1.3, .7 * mid + .5 * throw + .4 * fine + 1.6 * (pot - .5))); C = mix(C, rgb(44, 37, 35), ss(.1, 1.1, noise(v, .32, 85) + .25 * throw) * .75); C = mix(C, rgb(166, 128, 100), np.clip(e * 1.5 - .2, 0, 1) * .6); C = mix(C, rgb(28, 21, 18), ss(.6, .92, c) * .75); C = mix(C, rgb(120, 110, 102), ss(.5, 1.0, P.n[:, 2] + .3 * mid) * .4); return C, .70 + .12 * ss(0, 1, mid), np.zeros(len(v)), np.zeros(len(v))


def bronze(P):
    v, c, e = P.v, P.cav, P.edge; mid, fine = noise(v, .25, 91), noise(v, .04, 92, 1.4); run = noise(v, (.05, .05, .9), 93); C = mix(rgb(62, 50, 36), rgb(108, 88, 62), ss(-1.2, 1.2, mid + .5 * fine)); g = ss(.5, 1.7, .7 * run + .6 * mid + 1.0 * (c - .5) + .2 * fine); C = mix(C, rgb(78, 88, 78), g * .6); C = mix(C, rgb(112, 122, 108), ss(1.1, 2.0, run + .4 * fine) * .35); bare = np.clip(e * 1.6 - .2, 0, 1); C = mix(C, rgb(176, 140, 92), bare * .6); C = mix(C, rgb(26, 22, 18), ss(.62, .95, c) * .8); return C, .50 + .32 * g - .16 * bare, np.clip(.85 - .75 * g + .3 * bare, 0, 1), np.zeros(len(v))


def paper(P):
    v, c = P.v, P.cav; C = mix(rgb(164, 132, 96), rgb(208, 180, 142), ss(-1.2, 1.2, noise(v, .12, 95) + .4 * noise(v, .02, 96, 1.2))); C = mix(C, rgb(92, 62, 40), np.maximum(ss(.5, .85, c), ss(.8, 1.7, noise(v, .10, 97))) * .7); line = (np.sin(v[:, 0] * 2 * np.pi / .055) * 0 + ss(.35, .75, np.sin(((v * [0, .8, .6]).sum(1)) * 2 * np.pi / .034))) * ss(-.6, .3, noise(v, (.02, 9, 9), 98, 1.2)) * (np.abs(np.abs(v[:, 0]) - .16) < .10); return mix(C, rgb(66, 44, 32), line * .55), np.full(len(v), .88), np.zeros(len(v)), np.zeros(len(v))


def resin(P):
    v, c, e = P.v, P.cav, P.edge; mid, fine = noise(v, .25, 101), noise(v, .05, 102, 1.4); thin = np.clip(e * 1.5 + .35 * mid - .1, 0, 1); C = mix(rgb(48, 26, 19), rgb(96, 52, 34), ss(-1, 1.2, mid + .5 * fine)); C = mix(C, rgb(172, 104, 48), thin * .75); C = mix(C, rgb(22, 13, 12), ss(.58, .92, c) * .85); C = mix(C, rgb(64, 48, 44), ss(.7, 1.6, noise(v, .4, 103)) * .5); return C, .34 + .22 * ss(0, 1.2, fine) + .2 * ss(.6, .9, c), np.zeros(len(v)), thin * .10


def egg(P, thin=(118, 74, 56), full=(172, 126, 98), blood=(104, 28, 24)):
    v, c, e = P.v, P.cav, P.edge; mid, fine = noise(v, .22, 111), noise(v, .05, 112, 1.4); vein = np.maximum(np.clip(e * 1.9 - .15, 0, 1), ss(.12, .02, np.abs(noise(v, .16, 113, 1.8)))); C = mix(rgb(*thin), rgb(*full), ss(-1.1, 1.2, .8 * mid + .4 * fine)); C = mix(C, rgb(74, 34, 27), ss(.4, 1.5, noise(v, .33, 114)) * .5); C = mix(C, rgb(*blood), vein * .78); C = mix(C, rgb(50, 24, 20), ss(.58, .9, c) * .8); return C, .28 + .16 * ss(0, 1, fine), np.zeros(len(v)), (1 - .6 * vein) * ss(-.2, .5, .75 - c) * (.55 + .45 * ss(-1, 1, mid))


def crust(P):
    v, c, e = P.v, P.cav, P.edge; big, mid, fine = noise(v, .7, 121), noise(v, .18, 122), noise(v, .04, 123, 1.4); C = mix(rgb(36, 32, 34), rgb(70, 63, 63), ss(-1.2, 1.4, .6 * big + .6 * mid + .4 * fine)); C = mix(C, rgb(82, 50, 40), ss(.3, 1.5, noise(v, .45, 124) + .4 * mid + 1.2 * (c - .5)) * .5); C = mix(C, rgb(126, 116, 112), np.clip(e * 1.5 - .15, 0, 1) * .5); C = mix(C, rgb(18, 14, 14), ss(.62, .95, c) * .85); return C, .50 + .34 * ss(-.4, .9, noise(v, .45, 124) + .4 * mid), np.zeros(len(v)), np.zeros(len(v))


RECIPE = {k: globals()[k] for k in ('stone', 'iron', 'wood', 'cloth', 'rope', 'bone', 'wax', 'coal', 'clay', 'bronze', 'paper', 'resin', 'egg', 'crust')}
import paint_country, paint_flesh; RECIPE.update(paint_country.RECIPE); RECIPE.update(paint_flesh.RECIPE)          # they look `mix` up here at every call, because prop_paint.py puts its recorder in its place


# ------------------------------------------------ what every substance gets: the match to its picture, and the relief of the bake in its colour
# The colour of its hollows, and how strong the grain of its photograph stands over the flat colours: twenty of them, one on the other, bury it, and a sheet of 4096 looks like one of 2048.
DEEP = {'stone': (27, 24, 20), 'fieldstone': (27, 24, 20), 'wood': (25, 17, 12), 'timber': (25, 17, 12), 'bark': (25, 17, 12), 'wattle': (25, 17, 12), 'straw': (38, 26, 15), 'rope': (38, 26, 15), 'moss': (21, 21, 10), 'leaf': (21, 21, 10),
        'plaster': (92, 73, 52), 'wax': (70, 42, 22), 'clay': (40, 25, 17), 'soil': (40, 25, 17), 'horn': (30, 24, 16), 'linen': (46, 37, 28), 'iron': (15, 12, 10)}
FINE = {'stone': .85, 'fieldstone': .85, 'bone': .85, 'moss': .85, 'leaf': .85, 'cloth': .50, 'linen': .50, **dict.fromkeys(('wood', 'timber', 'bark', 'wattle', 'rope', 'straw', 'paper', 'plaster', 'clay', 'soil', 'iron'), .55)}
DEEP, FINE = table('DEEP', DEEP), table('FINE', FINE)


def hollows(Q, m, C, tones):
    """The relief of the bake drawn into the colour: joints, cracks and the gaps between straws dark in two steps, the shade of closed corners, worn light edges, and the cracks of the photograph itself."""
    if not hasattr(Q, 'cur'): return                                            # the raw high has no bake: try_paint.py, match_tones.py, the stand-in
    d, light = rgb(*DEEP.get(m, (24, 18, 15))), np.clip(rgb(*(tones or ((0, 0, 0), (0, 0, 0), (176, 162, 142)))[2]) * 1.10, 0, 1); photo = getattr(Q, 'photo', None)
    if photo and m in FINE: g = photo()['fine'][:, 0]; C = mix(C, d, ss(.25, 2.1, -g) * FINE[m]); C = mix(C, light, ss(.35, 2.4, g) * FINE[m] * .45)
    if photo and m in ('wood', 'timber', 'bark', 'wattle', 'straw', 'rope'):
        h = photo()['height'][:, 0]; low, high, half = np.percentile(h, (6, 38, 50)); loose = m in ('straw', 'rope'); C = mix(C, d, ss(high, low, h) * (.75 if loose else .30))
        if not loose: C = mix(C, d, ss(.78 * half, .30 * half, h) * .92)              # only a crack goes far below the rest (swatches.py)
        C = mix(C, light, ss(*np.percentile(h, (74, 97)), h) * .35)
    C = mix(C, light, ss(.30, 1.15, Q.cur) * .55); C = mix(C, d, ss(.82, .40, Q.ao) * .55); C = mix(C, d, ss(.06, .50, -Q.cur) * .65); mix(C, d, ss(.35, .95, -Q.cur))


def dressed(lay, m):
    """The substance with every flat colour moved by `tone` = (shift 0-255 of red, green, blue; factor), and the hollows over it."""
    def substance(Q, tone=None, **how):
        global mix
        Q.tone, keep = tone, mix
        if tone: k, s = tone[3], np.asarray(tone[:3]) / 255; move = lambda c: np.clip(np.asarray(c) * k + s, 0, 1) if np.ndim(c) == 1 else c; mix = lambda a, b, t: keep(move(a), move(b), t)
        try: out = lay(Q, **how)
        finally: mix = keep
        hollows(Q, m, out[0], how.get('tones')); return out
    return substance


MATERIAL = {m: dressed(lay, m) for m, lay in RECIPE.items()}


def paint(P, how=None):
    """All materials of the piece, then what settles on everything: contact dirt, soot, ash."""
    how = how or {}; N = len(P.v); C, r, m, h = np.zeros((N, 3)), np.zeros(N), np.zeros(N), np.zeros(N)
    for i, name in enumerate(P.mats):
        k = P.lab == i
        if not k.any(): continue
        a = MATERIAL[name](P, **how.get(name, {})); C[k], r[k], m[k], h[k] = a[0][k], a[1][k], a[2][k], a[3][k]
    bleed = P.below('iron', .7, .035) * ~P.of('iron') * ~P.of('coal'); C = mix(C, C * rgb(214, 132, 86), bleed * .55 * ss(-.8, .6, noise(P.v, (.03, .03, .5), 131))); gore = how.get('gore')                  # rust water under every nail and chain
    if gore: d = np.linalg.norm((P.v - np.array(gore[0])) * [1, 1, .45], axis=1) / gore[1]; g = ss(1, .3, d + .30 * noise(P.v, .12, 132) + .34 * noise(P.v, (.04, .04, .7), 133)) * ~P.of('iron'); C = mix(C, C * rgb(150, 70, 60) + rgb(8, 0, 0), g * .8); r = r * (1 - .3 * g)
    C = mix(C, C * rgb(120, 108, 102), ss(.75, .25, P.ao) * .75); C = mix(C, rgb(36, 31, 29), ss(.16, .0, P.z + .03 * noise(P.v, .1, 134)) * .55)                                                                                            # shade in the depths, splashed foot
    fire = how.get('soot')
    if fire: s = ss(fire[1], 0, np.abs(P.z - fire[0]) + .10 * noise(P.v, .12, 135)) * .55 * ~P.of('coal'); C = mix(C, rgb(26, 23, 23), s); r = r + .1 * s
    dust = ss(.62, .96, P.n[:, 2] + .16 * noise(P.v, .10, 136)) * P.sky * ss(-.9, .8, noise(P.v, .35, 137)) * how.get('dust', .5); dust *= ~np.logical_or.reduce([P.of(k) for k in ('egg', 'coal', 'wax', *paint_flesh.WET)]); C = mix(C, rgb(126, 117, 111), dust); r = r + (.94 - r) * dust; m = m * (1 - dust); return np.clip(C, .035, 1), np.clip(r, .12, .98), np.clip(m, 0, 1), np.clip(h, 0, 1)
