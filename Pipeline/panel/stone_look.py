"""The look of the stones, ash, iron and melt of an environment, for the scenes of UzCatalog.

Their meshes carry no colour, only a mask on the vertices (R cavity, .5 is flat; G worn edge; B heat of the glowing cracks):
the engine dresses them with tiling textures. This is that material on the points of a surface, without the parts that move
or that need the place in the level: `rock`, `ash`, `iron` and `lava` of the Dungeon's
Project/arena/unreal/ue_materials.py, with the numbers of its instances. Metres here, centimetres there.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

# first word found in the name wins, as FINAL of ue_materials.py; the melt of the dungeon as MELT of ue_look.py
KINDS = (('Cavern', 'cave'), ('LavaFall', 'fall'), ('Lava', 'melt'), ('MagmaBed', 'bed'), ('AshDrift', 'ash'), ('Gravel', 'grit'), ('Chain', 'iron'),
         ('Basalt', 'basalt'), ('Rock', 'basalt'))
OPEN = ('melt', 'bed', 'fall', 'ash')   # sheets, not closed bodies: the engine sees one side, the catalogue goes round them
SHELL = 'cave'                           # and this one is only seen from inside there
ROCK = {   # tile in metres, ash, tint, glow of the cracks
    'stone': (2.4, .55, (1, .97, .94), .12), 'basalt': (3.6, .45, (.80, .76, .82), 0), 'cave': (9, .3, (.60, .56, .64), 0), 'grit': (.9, .36, (.85, .82, .80), 0)}
ASH = np.array((.125, .115, .112))
RELIEF, FINE = 1.1, (.23, .55)            # strength of the relief; the fine relief on top: its repeat as a part of the tile, its strength
RAMP = ((0, .10, .35, .65, .95), ((0, 0, 0), (.10, .004, .0005), (.62, .045, .003), (1, .20, .018), (1, .52, .12)))   # of the melt, by heat


def kind(name):
    return next((k for word, k in KINDS if word in name), 'stone')


@lru_cache(maxsize=None)
def texture(folder, name, side):
    """A tiling texture at `side` pixels, 0 to 1: made smaller first, so that a coarse surface does not pick single pixels of it."""
    from PIL import Image
    with Image.open(Path(folder) / f'{name}.png') as im:
        im = im if im.width == side else im.resize((side, side), Image.BOX)
        a = np.asarray(im, np.float32) / 255
    return a.reshape(side, side, -1)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-20)


def smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def linear(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def glow(heat, strength):
    return srgb(np.stack([np.interp(heat, RAMP[0], [c[k] for c in RAMP[1]]) for k in range(3)], 1) * strength)


class Surface:
    """Points of a surface and how far apart they are, in metres."""
    def __init__(self, at, normal, apart, folder):
        self.at, self.n, self.apart, self.folder = at, normal, apart, folder
        w = np.abs(normal) ** 6
        self.w = w / np.maximum(w.sum(1, keepdims=True), 1e-4)

    def sample(self, name, u, v, tile):
        side = 2048
        while side > 32 and tile / side < self.apart * .7:
            side //= 2
        t = texture(self.folder, name, side)
        x, y = np.asarray(u) * side - .5, np.asarray(v) * side - .5
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        a, b = (x - i)[:, None], (y - j)[:, None]
        px = lambda dj, di: t[(j + dj) % side, (i + di) % side]   # noqa: E731
        return (px(0, 0) * (1 - a) + px(0, 1) * a) * (1 - b) + (px(1, 0) * (1 - a) + px(1, 1) * a) * b

    def planes(self, name, tile):
        x, y, z = (self.at / tile).T
        return [self.sample(name, u, v, tile) for u, v in ((y, -z), (x, -z), (x, y))]

    def tri(self, name, tile):
        return sum(p * self.w[:, k:k + 1] for k, p in enumerate(self.planes(name, tile)))

    def relief(self, name, tile, strength):
        x, y, z = (p[:, :3] * 2 - 1 for p in self.planes(name, tile))
        o = np.zeros(len(x))
        d = self.w[:, :1] * np.stack([o, x[:, 0], -x[:, 1]], 1) + self.w[:, 1:2] * np.stack([y[:, 0], o, -y[:, 1]], 1) + self.w[:, 2:] * np.stack([z[:, 0], z[:, 1], o], 1)
        return unit(self.n + d * strength)


def rock(s, mask, tile, ash, tint, cracks):
    r, g, b = mask.T
    orm, macro = s.tri('T_Stone_ORMH', tile), s.tri('T_Stone_ORMH', tile * 4.3)
    soot = s.sample('T_Stone_ORMH', (s.at[:, 0] + s.at[:, 1]) / 2.6, s.at[:, 2] / 21, 2.6)[:, 2]
    up = np.clip((s.n[:, 2] - .30) / .45, 0, 1)
    lies = up * smoothstep(.34, .66, ash + (macro[:, 2] - .5) * .9 + (r - .5) * .9 - (orm[:, 2] - .5) * .35 - g * .35)
    c = linear(s.tri('T_Stone_BaseColor', tile)) * tint * (.6 + .8 * macro[:, 2:3])
    c += (np.array((.17, .15, .14)) - c) * (np.clip(g, 0, 1) * .45)[:, None]
    c += (np.array((.006, .005, .005)) - c) * np.clip((r - .5) * 1.5, 0, 1)[:, None]
    c *= 1 - .7 * (.8 * smoothstep(.46, .66, soot) * (1 - np.clip(s.n[:, 2] * 1.6, 0, 1)))[:, None]
    c += (ASH * (.72 + .48 * orm[:, 2:3]) - c) * lies[:, None]
    heat = np.clip(np.clip(b, 0, 1) ** 1.7 * smoothstep(.42, .72, macro[:, 2]) * cracks * (1 - .9 * lies), 0, 1)
    rough = np.clip(orm[:, 1] * .95, 0, 1)
    return c, orm[:, 0] * (1 - .6 * np.clip((r - .5) * 1.5, 0, 1)), rough + (.96 - rough) * lies, 0, glow(heat, 3.5), s.relief('T_Stone_Normal', tile, RELIEF)


def ash(s, _mask):
    a, m = s.tri('T_Stone_ORMH', .75), s.tri('T_Stone_ORMH', 8.2)
    return ASH * (.65 + .6 * a[:, 2:3]) * (.8 + .4 * m[:, 2:3]), 1, .97, 0, 0, s.relief('T_Stone_Normal', .6, .45)


def iron(s, mask):
    orm = s.tri('T_Stone_ORMH', .7)
    rust = smoothstep(.35, .65, orm[:, 2] + (mask[:, 0] - .5) * .8 - mask[:, 1] * .3)[:, None]
    dust = smoothstep(.55, .95, s.n[:, 2:3]) * .75
    c = np.array((.20, .17, .155)) * (1 - rust) + np.array((.095, .035, .016)) * rust
    return c + (ASH - c) * dust, 1, (.42 + .43 * np.maximum(rust, dust))[:, 0], ((.95 - .90 * rust) * (1 - dust))[:, 0], 0, s.relief('T_Stone_Normal', .7, .5)


def melt(s, _mask, gain, sharp, bias, strength):
    x, y = s.at[:, 0], s.at[:, 1]
    h = s.sample('T_Lava_Heat', x / 72 + .5, -y / 72 + .5, 72)[:, 0]
    d, e = (s.sample('T_LavaDetail', x / t, -y / t, t) for t in (3., 1.7))
    boil = d[:, 0] * e[:, 0] * 4
    heat = np.clip((h ** sharp * gain + bias * np.clip(d[:, 1] * .9 + e[:, 0] * .9 - .35, 0, 1)) * (.35 + .65 * boil), 0, 1)
    crust = smoothstep(.35, .7, d[:, 0]) * (1 - np.clip(h * 3, 0, 1))
    n = s.sample('T_Lava_Normal', x / 72 + .5, -y / 72 + .5, 72) * 2 - 1
    c = np.array((.006, .005, .005)) + np.array((.054, .049, .047)) * crust[:, None]
    return c, 1, .55 + .35 * crust, 0, glow(heat, strength), unit(np.stack([n[:, 0], n[:, 1], np.maximum(n[:, 2], .05)], 1))


def fall(s, _mask):
    along, z = s.at[:, 0] + s.at[:, 1], s.at[:, 2]
    a, b = (s.sample('T_LavaDetail', along / w, z / h, w) for w, h in ((1.5, 11.), (.63, 5.2)))
    c = s.sample('T_Lava_Heat', along / 26, z / 52, 26)[:, 0]
    crust = smoothstep(.30, .62, a[:, 0] * .6 + b[:, 0] * .4)
    return np.tile((.01, .007, .006), (len(z), 1)), 1, .6, 0, glow(np.clip(.70 - crust * .55 + .45 * (c - .35) + .12 * (b[:, 1] - .5), 0, 1), 1.9), s.n


def tiling(name):
    """What the viewer needs to lay the stone of a piece over its small square, sharp as the engine has it: for `extras.tiling` of its material, without the pictures. None for what is no stone."""
    rock = ROCK.get(kind(name))
    return rock and {'repeat': rock[0], 'fine': FINE[0], 'normalStrength': RELIEF, 'fineStrength': FINE[1]}


def look(name, at, normal, mask, apart, folder):
    """(N, 12) for the surface of the mesh `name`: colour and glow in sRGB, occlusion, roughness, metal, and its normal with
    the relief of the texture. `mask` are its vertex colours there, `apart` is the distance between two points."""
    s, what = Surface(at, normal, apart, folder), kind(name)
    if what in ROCK:
        parts = rock(s, mask, *ROCK[what])
    elif what in ('melt', 'bed'):
        parts = melt(s, mask, *((.86, 1.55, 0, 2.4) if what == 'melt' else (.35, 1.35, .22, 2.5)))
    else:
        parts = {'ash': ash, 'iron': iron, 'fall': fall}[what](s, mask)
    c, occlusion, rough, metal, hot, n = parts
    column = lambda a, wide: np.broadcast_to(np.asarray(a, float).reshape((-1, wide) if np.ndim(a) else (1, 1)), (len(at), wide))   # noqa: E731
    return np.concatenate([srgb(c), column(occlusion, 1), column(rough, 1), column(metal, 1), column(hot, 3), n], 1)
