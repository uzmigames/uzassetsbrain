"""The refined paint of a prop, built like the paint of a creature, for pieces that are looked at from close or have a story:
  PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python prop_refine.py Name ... [--masks | --uz] [--into FOLDER] [--log2 12]          FOLDER beside Project/paint, `paint-refined` if not given
What is different from prop_paint.py, whose places on the piece (Texels) it uses:
- the photograph of the substance is seen: tones tint it (.2 to .5), they do not cover it;
- every layer brings its own roughness, and metal where there is any;
- relief is made in the height channel at three scales (form, cut or flake, fibre) and is measured against the bake (the wood of a table: median 9.8 degrees of difference; 15.1 was too much);
- the piece tells what was done with it: a STORY of its own adds cuts, blood, grease and wear where they belong;
- masks and master at 4096.
To switch it on for a piece: its name in the table REFINED of the biome; prop_paint.py then paints it from here, into Project/paint.
A substance without a function here gets other(): its old steps as tints. A piece without a STORY is refined all the same, only without marks of its use.
STORY, a table of the biome: {piece: (tell, {substance: more})}. tell(P) gets all texels of the piece (P.v in metres, P.n, P.of('wood')) and returns {substance: {name: 0-1 per texel of that substance}}; more(L, s)
lays its layers. segments() draws cuts, drops() splashes; the names `used`, `pool` (wood), `blade` (iron), `lies` (meat: where it lies in its blood) are known to the recipes here. Example: examples/props_tables.py.
A layer is a dict: label, op, and what it changes: color (sRGB 0-255), rough, metal, relief (a height map with its op); mask (0-1 per texel). No colour is made outside UzPainter."""
import json, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from prop_home import HOME, swatches
import prop_paint as B
import paint, props
S = 4096; ss = paint.ss; F = np.float32; POOL = ThreadPoolExecutor(6)


def noise(p, size, seed=0, beta=2.1):
    """paint.noise in parts side by side."""
    paint.noise(p[:4], size, seed, beta); return np.concatenate(list(POOL.map(lambda q: paint.noise(q, size, seed, beta).astype(F), np.array_split(p, 24))))


def near(points, q, k=1, **o): return cKDTree(points).query(q, k=k, workers=6, **o)
def line(n, wide): return ss(wide, wide * .25, np.abs(n))          # the thin line where a noise changes its sign


class Layers(list):
    """The layers of one substance, bottom to top. P: its texels (prop_paint.Texels.sub)."""
    def __init__(s, name, swatch, cm, relief): s.name, s.swatch, s.cm, s.relief, s.way = name, swatch, cm, relief, None
    def __call__(s, label, op, mask=None, **o): s.append({'label': label, 'op': op, 'mask': mask, **o})


# ------------------------------------------------ substances
def wood(P, story):
    v, n, g = P.v, P.n, P.way; t = (v * g).sum(1, keepdims=True); q = v - g * t * .95; end = ss(.62, .85, np.abs((n * g).sum(1)))          # q: long along the grain; end: sawn across it
    fib, vein, broad = noise(q, .022, 21, 1.5), noise(q, .07, 22, 1.8), noise(v, .40, 23); mid = noise(v, .10, 24); check = noise(q + noise(v, .2, 27)[:, None] * .0015, .16, 26, 2.6); gate = ss(-.1, .9, noise(v, .45, 28)) * (1 - end)
    split = line(check, .035) * gate; fine = line(noise(q, .05, 29, 1.9), .06) * ss(-.4, .8, mid) * (1 - end); ring = ss(.35, .95, np.sin(np.linalg.norm(v - g * t - np.median(v - g * t, 0), axis=1) / .0021 + 2.2 * noise(v, .12, 30))) * end
    L = Layers('wood', 'wood', 62, .030); L.way = g; none = np.zeros(len(v), F); calm = 1 - np.maximum(.75 * story.get('used', none), .92 * story.get('pool', none))
    L('Old oak', .36, color=(88, 69, 53), rough=.70)
    L('Dark heart of the grain', .46, ss(.1, 1.3, vein + .5 * broad), color=(44, 28, 20), rough=.74)
    L('Pale young wood', .36, ss(.2, 1.4, -vein - .3 * broad + .3 * fib) * (1 - .4 * end), color=(150, 114, 78), rough=.66)
    L('Silver of old age', .34, ss(-.2, 1.2, .8 * broad + .5 * mid) * ss(.2, .8, P.ao) * calm * (1 - end), color=(128, 118, 106), rough=.86)
    L('Smoke and years', .56, ss(-.3, 1.1, .8 * noise(v, .55, 33) + .45 * mid + .3 * vein - .5 * P.sky), color=(33, 26, 22), rough=.52); L('Smoke worn off again', .34, ss(.1, 1.1, noise(v, .30, 34) + .5 * fib) * ss(-.4, .8, mid), color=(134, 108, 82), rough=.72)
    L('Rings of the sawn end', .55, ring, color=(46, 30, 21), rough=.86); L('Sawn end drinks the dirt', .42, end, color=(52, 36, 27), rough=.88)
    L('Fibre gaps', .62, fine * calm, color=(26, 16, 11), rough=.90)
    L('Drying splits', .95, split * calm, color=(11, 7, 5), rough=.95)
    L('Lips of the splits', .38, line(check, .11) * gate * (1 - split) * ss(-.8, .6, fib) * calm, color=(158, 124, 88), rough=.68)
    edge = np.clip(P.edge * 1.7 - .30, 0, 1); L('Splintered edges', .62, edge * ss(-.9, .5, fib + .4 * mid), color=(166, 130, 92), rough=.60)
    L('Rubbed edges shine', .45, np.clip(P.edge * 2.2 - .9, 0, 1), rough=.40)
    L('Grime in the hollows', .70, ss(.58, .92, P.cav + .06 * mid), color=(22, 14, 11), rough=.62)
    rust = P.below('iron', .30, .030); L('Rust water under the iron', .62, rust * ss(-.9, .5, vein + .5 * fib), color=(92, 44, 22), rough=.78)
    char = P.how.get('char', .15); burnt = ss(.35, 1.1, noise(v, .45, 25) + .3 * fib + 1.6 * (char - .5)); d0, d1, _ = paint.cells(q * [1, 1, 1], .045, 26); scale = ss(.12, .03, d1 - d0) * burnt
    if burnt.max() > .05: L('Charred', .90, burnt, color=(24, 21, 21), rough=.78); L('Checked skin of the char', .70, scale, color=(8, 7, 7), rough=.95); L('Grey ash on the char', .42, burnt * (1 - scale) * ss(.3, 1.2, mid + .4 * fine), color=(112, 106, 102), rough=.96); L('Char, relief', .040, relief=.75 - .55 * scale)
    foot = ss(.26, .02, P.z + .05 * mid); L('Damp foot', .60, foot, color=(30, 23, 19), rough=.58); L('Mud splashed on the foot', .5, foot * ss(.4, 1.3, noise(v, .03, 31, 1.3) + .5 * mid), color=(74, 60, 47), rough=.95)
    h = .5 + .16 * fib * calm + .10 * vein * calm - .42 * fine * calm; L('Fibre, relief', .020, relief=h); L('Splits and rings, relief', .050, relief=.85 - .8 * split * calm - .18 * ring); L('Dents and tool marks, relief', .06, relief=.5 + .11 * mid + .13 * noise(v, .05, 32, 2.6))
    return L


def iron(P, story):
    v = P.v; blade = story.get('blade', np.zeros(len(v), F)); mid, fine = noise(v, .12, 11), noise(v, .022, 12, 1.4); wet = .7 * noise(v, .22, 14) + .55 * fine + .9 * (P.cav - .5) - .35 * P.sky; rust = ss(-.15, .35, wet - 1.0 * blade - .9 * (1 - P.how.get('rust', 1.))); bloom = ss(.55, 1.0, .8 * noise(v, .07, 15) + .7 * fine) * rust
    d0, _, pick = paint.cells(v, .009, 13); pit = ss(.55, .25, d0) * (pick > .55) * ss(-.6, .6, mid + .5 * wet) * (1 - .6 * blade); ham = paint.cells(v, .035, 17)[0]; edge = np.clip(P.edge * 1.8 - .35, 0, 1) * ss(-1., .3, fine + .3 * mid)
    L = Layers('iron', 'iron', 22, .030); L('Forged iron', .50, color=(112, 104, 98), rough=.46, metal=1.); L('Metal everywhere', 1., metal=1.)
    L('Dark skin of the forge', .60, ss(-.6, .5, mid + .4 * fine) * (1 - .4 * blade), color=(54, 48, 46), rough=.60, metal=.85)
    L('Brown rust', .74, rust, color=(88, 47, 29), rough=.86, metal=.05); L('Orange bloom', .66, bloom, color=(156, 84, 40), rough=.92, metal=0.)
    L('Old dark scale', .60, ss(.35, .7, noise(v, .09, 16) + .4 * fine) * rust, color=(46, 25, 20), rough=.72, metal=.15); L('Rim of the scale', .42, line(noise(v, .09, 16) + .4 * fine - .5, .12) * rust, color=(170, 104, 58), rough=.9, metal=0.)
    L('Pits', .86, pit, color=(25, 16, 13), rough=.92, metal=0.); L('Grime in the recesses', .85, ss(.58, .88, P.cav), color=(22, 15, 13), rough=.80, metal=0.)
    L('Worn bright edges', .85, edge, color=(198, 188, 176), rough=.27, metal=1.); L('Handled, smooth', .5, ss(.1, 1.2, mid) * (1 - rust), rough=.34); L('Polished by use', .7 * P.how.get('polish', 0.), ss(.1, .9, P.n[:, 2] + .4 * mid) * (1 - .8 * rust), color=(150, 142, 134), rough=.30, metal=1.)
    L('Pits and flakes, relief', .034, relief=.62 - .5 * pit + .20 * rust + .07 * fine); L('Hammer marks, relief', .060, relief=np.clip(.9 - .8 * ham, 0, 1)); return L


def meat(P, story):
    v, n = P.v, P.n; g = P.way; q = v - g * (v * g).sum(1, keepdims=True) * .94; big, mid, fine = noise(v, .28, 141), noise(v, .075, 142), noise(v, .02, 143, 1.4); strand, band = noise(q, .016, 144, 1.5), noise(q, .06, 145, 1.8); up = ss(-.1, .7, n[:, 2]); deep = ss(.52, .86, P.cav); high = np.clip(P.edge * 1.5 - .2, 0, 1)
    sheet = ss(.35, .9, noise(v, .17, 146) + .35 * band + .35 * high); net = line(noise(v, .055, 147, 1.9), .07) * ss(-.3, .7, mid)
    L = Layers('meat', 'meat', 30, .022); L.way = g; L('Deep red muscle', .50, color=(98, 22, 21), rough=.30); L('Purple where the air dried it', .55, ss(.0, 1.1, big + .4 * mid), color=(70, 20, 28), rough=.36)
    L('Fresh cut, bright', .42, ss(.5, 1.2, -big + .4 * band), color=(156, 34, 30), rough=.22); L('Dark between the bundles', .72, ss(.5, 1.3, -band - .2 * strand), color=(44, 7, 10), rough=.20)
    L('Silver skin over the muscle', .32, sheet * (1 - deep), color=(188, 158, 158), rough=.20); L('Sinew threads', .62, ss(.9, 1.5, strand + .5 * band + .7 * high) * (1 - deep), color=(214, 188, 168), rough=.26)
    seam = .8 * noise(q, .05, 148, 1.9) + .55 * noise(v, .15, 150) + .8 * high + .25 * strand; fat = ss(1.05, 1.6, seam) * ss(.25, .6, P.ao) * (1 - deep); L('Fat, yellowed', .66, fat * (.75 + .25 * np.clip(strand, -1, 1)), color=(196, 156, 122), rough=.32); L('Rim of the fat, pink', .42, ss(.6, 1.05, seam) * (1 - fat) * ss(.25, .6, P.ao) * (1 - deep), color=(150, 74, 66), rough=.26)
    L('Vessels', .55, net * (1 - .5 * fat), color=(84, 16, 34), rough=.18); L('Dried crust at the edges', .60, ss(.35, .9, P.edge) * ss(.1, .9, mid + .3 * fine), color=(58, 20, 17), rough=.46)
    L('Clotted in the hollows', .86, deep, color=(32, 4, 6), rough=.14); L('Contact shade', .7, ss(.42, .12, P.ao), color=(17, 3, 5), rough=.30)
    low = story.get('lies', np.zeros(len(v))); L('Lies in its blood', .70, low, color=(62, 6, 8), rough=.10); L('Wet film', .78, ss(.0, .7, noise(v, .11, 149) + .5 * fine + .5 * deep), rough=.12); L('Drier skin', .6, ss(.6, 1.4, big) * up, rough=.42)
    L('Bundles and threads, relief', .040, relief=.5 + .12 * strand + .14 * band - .12 * deep); L('Fat and vessels, relief', .042, relief=.35 + .34 * fat + .22 * net); L('Pores, relief', .012, relief=.5 + .16 * fine); return L


def stone(P, story):
    """Hewn, burnt stone: pores, flakes that sprang off, hairline cracks with pale lips, the marks of the chisel, soot that ran down, ash that lies on top."""
    v, n = P.v, P.n; warm, sooty = P.how.get('warm', 1.), P.how.get('soot', 0.); big, mid, fine, grit = noise(v, .9, 1), noise(v, .22, 2), noise(v, .05, 3, 1.4), noise(v, .014, 4, 1.2); wall = ss(.75, .35, np.abs(n[:, 2])); up = ss(.35, .85, n[:, 2]); hollow = ss(.58, .90, P.cav)
    d0, _, pick = paint.cells(v, .012, 5); pore = ss(.52, .22, d0) * (pick > .62) * ss(-.7, .5, noise(v, .13, 6)); web = noise(v + .03 * noise(v, .12, 7)[:, None], .55, 8, 2.4); where = ss(.1, .9, noise(v, .60, 9) + .25 * mid); crack = line(web, .020) * where
    f = noise(v, .30, 10, 1.9) + .16 * fine + .9 * P.edge; flake = ss(1.02, 1.12, f); step = line(f - 1.06, .07); edge = np.clip(P.edge * 1.7 - .30, 0, 1); chip = edge * ss(-.5, .6, fine + .5 * mid)
    t = np.cross(n, [[.31, .17, .93]]); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6); cut = noise(v - t * (v * t).sum(1, keepdims=True) * .93, .020, 11, 1.5); tooled = ss(.2, 1., noise(v, .42, 12)) * (1 - flake) * (1 - edge); groove = ss(.55, 1.3, cut) * tooled
    L = Layers('stone', 'stone', 60, .045); L('Burnt stone', .34, color=(84, 75, 70), rough=.84); L('Dark beds', .50, ss(.0, 1.4, .8 * big + .5 * noise(v, .5, 13)), color=(43, 40, 42), rough=.76); L('Pale mineral', .34, ss(.3, 1.5, -.7 * big + .6 * mid + .3 * fine), color=(128, 117, 108), rough=.88)
    L('Iron bleeds out of the stone', .46 * warm, ss(.55, 1.5, .7 * noise(v, .35, 14) + .6 * noise(v, .08, 15, 1.6) + .5 * (P.z < .3)), color=(116, 70, 45), rough=.90); L('Speckle of the grain', .34, ss(.9, 1.6, grit), color=(150, 138, 128), rough=.70); L('Dark grains', .40, ss(.9, 1.6, -grit), color=(26, 23, 24), rough=.80)
    L('Grooves of the chisel', .34, groove, color=(36, 32, 31), rough=.90); L('Flake sprang off, fresh stone', .44, flake, color=(136, 121, 110), rough=.92); L('Shadow at the step of the flake', .66, step, color=(28, 24, 23), rough=.92); L('Pores', .80, pore, color=(20, 17, 17), rough=.95)
    L('Lips of the cracks', .42, line(web, .055) * where * (1 - crack) * ss(-.8, .5, fine), color=(146, 132, 121), rough=.90); L('Cracks', .92, crack, color=(12, 10, 10), rough=.95); L('Chipped edges', .58, chip, color=(158, 144, 132), rough=.88); L('Edges rubbed smooth', .55, np.clip(P.edge * 2.2 - 1., 0, 1) * ss(.3, -.6, fine), rough=.44)
    L('Soot ran down', .52, ss(.5, 1.5, noise(v, (.05, .05, 1.1), 16) + .35 * fine) * wall, color=(33, 29, 28), rough=.70); L('Lime runs', .24, ss(1.0, 1.8, noise(v, (.045, .045, .7), 17) + .35 * fine) * wall * ss(.5, 1.3, noise(v, .8, 19) + .3 * mid), color=(150, 140, 130), rough=.82); L('Smoke of the fires', .34 + .4 * min(sooty, 1), ss(.1, 1.2, .8 * noise(v, .7, 18) + .3 * mid - .6 * P.sky + .5 * sooty), color=(22, 20, 20), rough=.80)
    L('Grime in the hollows', .80, hollow, color=(19, 16, 15), rough=.86); L('Contact shade', .55, ss(.45, .12, P.ao), color=(14, 12, 12), rough=.88); L('Ash that lies on top', .55, up * ss(-.4, .7, .6 * mid + .5 * fine + P.sky - .3) * (1 - edge), color=(116, 108, 103), rough=.97); foot = ss(.30, .02, P.z + .06 * mid); L('Damp foot', .50, foot, color=(27, 24, 23), rough=.54)
    L('Form, relief', .060, relief=.5 + .15 * mid); L('Flakes, relief', .085, relief=.72 - .50 * flake - .10 * step); L('Chisel, relief', .035, relief=.62 - .42 * groove + .05 * cut * tooled); L('Pores and grain, relief', .034, relief=.62 - .52 * pore + .09 * grit); L('Cracks, relief', .070, relief=.85 - .80 * crack); return L


def old_bone(P, story):
    """Bone that has lain for years: yellowed, stained brown from its hollows, split along the fibre, black where smoke reached it."""
    v = P.v; g = P.way; q = v - g * (v * g).sum(1, keepdims=True) * .92; big, mid, fine, fibre = noise(v, .35, 51), noise(v, .10, 52), noise(v, .022, 53, 1.4), noise(q, .020, 54, 1.5); split = line(noise(q, .09, 56, 2.2), .035) * ss(.1, 1., noise(v, .22, 57)); d0, _, pick = paint.cells(v, .008, 58); pore = ss(.55, .25, d0) * (pick > .6) * ss(.1, .9, mid); edge = np.clip(P.edge * 1.5 - .25, 0, 1)
    L = Layers('bone', 'bone', 18, .022); L.way = g; L('Old ivory', .44, color=(168, 141, 108), rough=.60); L('Bleached', .42, ss(.2, 1.4, .7 * big + .5 * mid), color=(204, 184, 154), rough=.66); L('Brown stain', .62, ss(.0, 1.3, noise(v, .16, 55) + .5 * fine + .7 * (1 - P.ao)), color=(98, 60, 38), rough=.58); L('Fibre lines', .46, ss(.7, 1.5, fibre), color=(92, 62, 44), rough=.70)
    L('Pores', .72, pore, color=(38, 25, 19), rough=.85); L('Splits', .90, split, color=(24, 16, 13), rough=.90); L('Rubbed pale', .52, edge * ss(-.9, .4, fine), color=(214, 194, 164), rough=.42); L('Dirt in the hollows', .86, ss(.54, .86, P.cav), color=(33, 23, 18), rough=.82); L('Contact shade', .55, ss(.42, .12, P.ao), color=(20, 14, 12), rough=.80)
    L('Smoke', .60, ss(.9, 1.8, noise(v, .28, 59) + .3 * fine), color=(30, 26, 25), rough=.76); L('Earth from below', .5, ss(.30, .0, P.z / P.h + .08 * mid), color=(50, 39, 32), rough=.90); L('Fibre, relief', .017, relief=.5 + .13 * fibre + .07 * fine); L('Splits and pores, relief', .040, relief=.82 - .70 * split - .34 * pore); return L


def bone(P, story):
    if not P.top.of('meat').any(): return old_bone(P, story)
    v = P.v; g = P.way; q = v - g * (v * g).sum(1, keepdims=True) * .92; mid, fine, fibre = noise(v, .09, 52), noise(v, .02, 53, 1.4), noise(q, .02, 54, 1.5); d = near(P.top.v[P.top.of('meat')][::9], v)[0] if P.top.of('meat').any() else np.full(len(v), 9.); red = ss(.075, .0, d + .018 * mid)
    L = Layers('bone', 'bone', 18, .020); L.way = g; L('Fresh bone, ivory', .46, color=(196, 172, 140), rough=.38); L('Pink from the marrow', .40, ss(.1, 1.2, mid + .3 * fine), color=(176, 116, 98), rough=.32); L('Grey periosteum', .34, ss(.3, 1.3, -mid + .3 * fibre), color=(150, 136, 128), rough=.26)
    L('Fibre lines', .5, ss(.8, 1.5, fibre), color=(112, 74, 54), rough=.48); L('Scraped pale ridges', .5, np.clip(P.edge * 1.5 - .3, 0, 1), color=(226, 206, 174), rough=.34)
    L('Blood stain near the flesh', .72, red, color=(116, 24, 20), rough=.22); L('Shreds of flesh', .85, red * ss(.3, .8, fibre + .7 * mid), color=(98, 14, 16), rough=.16); L('Blood in the hollows', .85, ss(.56, .86, P.cav), color=(46, 8, 8), rough=.18); L('Thin runs', .7, ss(1.0, 1.35, noise(v * [1, 1, .1], .03, 55, 1.6)) * ss(.35, .05, d), color=(104, 12, 12), rough=.14)
    L('Fibre and scrapes, relief', .026, relief=.5 + .15 * fibre + .08 * fine); L('Shreds, relief', .026, relief=.3 + .6 * red * ss(.3, .8, fibre + .7 * mid)); return L


def hide(P, story):
    v = P.v; mid, fine = noise(v, .06, 172), noise(v, .015, 173, 1.4); d0, d1, _ = paint.cells(v, .012, 174); crack = ss(.10, .02, d1 - d0) * ss(-.3, .8, mid); L = Layers('hide', 'hide', 16, .020)
    L('Dark leather', .52, color=(62, 40, 31), rough=.52); L('Sweat and grease', .55, ss(-.2, .8, mid), color=(34, 21, 17), rough=.30); L('Cracks', .7, crack, color=(16, 10, 8), rough=.74); L('Worn pale', .6, np.clip(P.edge * 1.6 - .25, 0, 1) * ss(-.9, .5, fine), color=(140, 98, 70), rough=.42); L('Blood of the hand', .7, ss(.5, 1.0, noise(v, .05, 175) + .3 * fine), color=(66, 12, 11), rough=.24); L('Grime', .8, ss(.56, .88, P.cav), color=(14, 9, 8), rough=.66)
    L('Cracks, relief', .022, relief=.8 - .6 * crack + .06 * fine); return L


def other(m, P, how):
    """A substance that has no refined recipe yet: the steps of paint.py as tints over its photograph, each with a roughness of its own, and relief from the noise of the same sizes."""
    rec = B.Steps(); keep, paint.mix = paint.mix, rec
    try: _, r, me, heat = paint.MATERIAL[m](P, **how)
    finally: paint.mix = keep
    cm, tone, later, relief = B.SKIN[m]; r, me = np.broadcast_to(r, (len(P.v),)), np.broadcast_to(me, (len(P.v),)); L = Layers(m, B.PHOTO.get(m, m), cm, min(relief, .04)); L.way = P.way if m in B.GRAINED else None
    if me.max() > .02: L('Bare metal', 1., me, metal=1.)
    for j, (c, t) in enumerate(rec):
        w = None if t is None else np.broadcast_to(np.asarray(t, F), (len(P.v),)); L(f'{m} {j:02d}', (tone if j < 2 else later) * (.62 if j < 2 else .8), w, color=tuple(int(round(x * 255)) for x in c), rough=float(np.average(r, weights=w + 1e-6) if w is not None else np.median(r)))
    mid, fine = noise(P.v, .08, 191), noise(P.v, .02, 192, 1.4); L('Matt and smooth places', .45, ss(-.2, 1.2, mid + .4 * fine), rough=float(max(.12, np.median(r) - .22))); L('Rubbed edges', .45, np.clip(P.edge * 1.8 - .5, 0, 1), rough=float(max(.15, np.median(r) - .3)))
    L('Form, relief', .05, relief=.5 + .14 * mid); L('Grain, relief', .016, relief=.5 + .16 * fine)
    if np.max(heat) > .02 and m in B.GLOW: L('Glow', B.GLOW[m][1], np.asarray(heat), glow=B.GLOW[m][0])
    return L


SUBSTANCE = {'stone': stone, 'wood': wood, 'iron': iron, 'meat': meat, 'bone': bone, 'hide': hide}


# ------------------------------------------------ stories
def segments(xy, a, b, wide):
    """Nearest of many short cuts: distance over its half width (tapered to the ends), and the number of the cut. xy in the plane, wide per cut."""
    best, which = np.full(len(xy), 9., F), np.full(len(xy), -1); T = cKDTree(xy)
    for i in range(len(a)):
        c, u = (a[i] + b[i]) / 2, b[i] - a[i]; l = np.linalg.norm(u); k = np.array(T.query_ball_point(c, l / 2 + wide[i] * 4))
        if len(k) == 0: continue
        d = xy[k] - c; x = d @ u / l; y = np.abs(d @ [-u[1], u[0]]) / l; w = wide[i] * np.sqrt(np.clip(1 - (2 * x / l) ** 2, .02, 1)); r = np.where(np.abs(x) < l / 2, y / w, 9); m = r < best[k]; best[k[m]], which[k[m]] = r[m], i
    return best, which


def drops(p, at, r, stretch=None):
    """Splashed drops: 1 inside a drop, soft at its rim."""
    d, i = near(at, p, 3); return (1 - ss(.8, 1.1, d / r[i])).max(1)


STORY = B.table('STORY', {})


# ------------------------------------------------ files and UzPainter
def laid(P, name, cm):
    """The photograph laid along the grain at its own size: B.along with every texel of the picture."""
    g = P.way; a = np.cross(g, np.where(np.abs(g[:, 2:]) < .8, [[0, 0, 1.]], [[1., 0, 0]])); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(g, a); shift = np.random.default_rng(5).random((int(P.region.max()) + 1, 2))[P.region]; at = lambda x, y: np.stack([y, x], 1) / (cm / 100) + shift; along_, x, y = (P.v * g).sum(1), (P.v * a).sum(1), (P.v * b).sum(1)
    w = np.stack([np.abs((P.n * k).sum(1)) ** 7 for k in (b, a, g)], 1); w[:, 2] *= .7; w /= w.sum(1, keepdims=True); q = [at(x, along_), at(y, along_), at(x, y)]; out = {}
    def pick(im, q, w): h = -(-len(q) // 8192); m = [np.pad((q[:, i] % 1) * im.shape[0] + 8, (0, h * 8192 - len(q))).astype(F).reshape(h, 8192) for i in (1, 0)]; r = cv2.remap(np.pad(im, ((8, 8), (8, 8), (0, 0)), 'wrap'), *m, cv2.INTER_LINEAR); return r.reshape(h * 8192, -1)[:len(q)] * w[:, None]
    for k in ('tile', 'height', 'rough'): im = cv2.imread(str(swatches(f'{name}_{k}.png')), cv2.IMREAD_UNCHANGED).astype(F); im = im if im.ndim == 3 else im[..., None]; im = cv2.GaussianBlur(im, (0, 0), max(.3, .4 * im.shape[0] / (cm * P.density))).reshape(im.shape); out[k] = sum(pick(im, q[i], w[:, i]) for i in range(3))
    return out


def joined(P, raw):
    """A crack finer than the vertices of the high comes out of it as a row of beads: the hollows are closed over one and a half spacings. bridge: what was added between the beads."""
    v = np.load(raw)['v']; gap = np.median(cKDTree(v).query(v[::max(len(v) // 20000, 1)], k=2)[0][:, 1]) * 100; r = int(np.clip(round(gap * P.density * .75), 1, 12))
    im = np.zeros((S, S), F); im[P.on] = P.cav; out = cv2.morphologyEx(im, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))[P.on]; P.bridge = np.where(out > .55, out - P.cav, 0).astype(F); P.cav = out


def masks(name, into='paint-refined', log2=12):
    global S
    S = 2 ** log2; t0 = time.time(); D = HOME / f'Props/{name}/Project'; O = D / into; M = O / 'masks'; shutil.rmtree(M, ignore_errors=True); M.mkdir(parents=True); B.S = S; P = B.Texels(name); how = props.how(name); tell, more = STORY.get(name, (lambda P: {}, {})); story = tell(P)
    p = np.load(D / 'packed.npz'); area = lambda e, f: np.sqrt(np.maximum((e * e).sum(1) * (f * f).sum(1) - (e * f).sum(1) ** 2, 0)).sum(); co, uv = p['co'][p['tri']], p['uv']; P.density = S * np.sqrt(area(uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]) / area(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0])) / 100          # texels in a centimetre
    joined(P, HOME / f'Project/kit/raw/{name}.npz')
    d, i = ndi.distance_transform_edt(~P.on, return_indices=True); r, c = np.where(d <= 12, i, np.indices((S, S))); full = np.zeros(int(P.on.sum()), F); jobs = []
    def picture(k, x): full[:] = 0; full[k] = x; im = np.zeros((S, S), F); im[P.on] = full; return im[r, c]
    def save(tag, k, x, deep=False): im = picture(k, x); f = M / f'{tag}.png'; jobs.append(POOL.submit(cv2.imwrite, str(f), (np.clip(im, 0, 1) * (65535 if deep else 255) + .5).astype(np.uint16 if deep else np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])); return f.name
    groups = []; print('TEXELS', len(P.v), f'{P.density:.1f} px/cm {time.time() - t0:.0f} s', flush=True)
    for l in P.legend:
        m = l['material']; k = P.of(m)
        if k.sum() < 20: continue
        Q = P.sub(k); Q.how = how.get(m, {}); s = story.get(m, {}); L = SUBSTANCE[m](Q, s) if m in SUBSTANCE else other(m, Q, how.get(m, {}))
        L.swatch = how.get('swatch', {}).get(m, L.swatch)
        if m in more: more[m](L, s)
        if m in ('stone', 'bone', 'horn', 'crust', 'egg', 'wood') and np.percentile(Q.bridge, 99.9) > .1: L('Sculpted cracks joined, relief', .045, relief=.8 - .7 * np.clip(Q.bridge * 1.6, 0, 1))
        G = {'name': m, 'rgb': l['rgb'], 'tile_cm': L.cm, 'swatch': L.swatch, 'relief': L.relief, 'layers': []}
        if L.way is not None: a = laid(Q, L.swatch, L.cm); im = np.dstack([picture(k, a['tile'][:, i]) for i in range(3)]); cv2.imwrite(str(M / f'{m}_tile.png'), im.astype(np.uint8)); G['laid'] = [save(f'{m}_height', k, a['height'][:, 0] / 65535, True), save(f'{m}_rough', k, a['rough'].mean(1) / (65535 if a['rough'].max() > 255 else 255))]
        for j, x in enumerate(L):
            o = {q: x[q] for q in ('label', 'op', 'color', 'rough', 'metal', 'glow') if q in x}
            if x['mask'] is not None:
                if np.max(x['mask']) < .02: continue
                o['mask'] = save(f'{m}_{j:02d}', k, x['mask'])
            if 'relief' in x: o['relief'] = save(f'{m}_{j:02d}_relief', k, x['relief'], True)
            G['layers'].append(o)
        groups.append(G); print(' ', m, int(k.sum()), len(G['layers']), 'layers', f'{time.time() - t0:.0f} s', flush=True)
    [j.result() for j in jobs]; (O / 'stack.json').write_text(json.dumps({'name': name, 'extent_cm': float(np.ptp(co.reshape(-1, 3), 0).max() * 100), 'groups': groups, 'sharp': log2}, indent=1)); return f'MASKS {name} {sum(len(g["layers"]) for g in groups)} layers {time.time() - t0:.0f} s'


# prop_paint.py's own beginning (project, maps, helpers) and end (save, export); between them the layers of here
CODE = B.CODE[:B.CODE.index('for G in K["groups"]:')].replace('K["groups"][0]["layers"][0]["color"]', '(60, 45, 38)') + r'''
def triplanar(node, scale):
    node.set_projection_mode(ls.ProjectionMode.Triplanar); p = node.get_projection_parameters(); p.uv_transformation.scale = [scale, scale]; node.set_projection_parameters(p)
for G in K["groups"]:
    g = ls.insert_group(ls.InsertPosition.above_node(top)); g.set_name(G["name"]); top = g; g.add_mask(ls.MaskBackground.Black); cs = ls.insert_color_selection_effect(ls.InsertPosition.inside_node(g, ls.NodeStack.Mask)); cs.set_parameters(dataclasses.replace(cs.get_parameters(), colors=[cm.Color(*[enc(v / 255) for v in G["rgb"]])], tolerance=.12, hardness=1.0, output_value=1.0))
    n = fill(g, None, "Photograph of " + G["name"], (BC, RO, ME, HE)); laid = G.get("laid"); W = A["swatches"][G["name"]]; Z = A["masks"] + "/"
    space(n.set_source(BC, res(Z + G["name"] + "_tile.png" if laid else W + "_tile.png")), True); space(n.set_source(RO, res(Z + laid[1] if laid else W + "_rough.png")), False); space(n.set_source(HE, res(Z + laid[0] if laid else W + "_height.png")), False); n.set_source(ME, grey(0.0))
    if laid: n.set_projection_mode(ls.ProjectionMode.UV)
    else: triplanar(n, K["extent_cm"] / G["tile_cm"])
    n.set_blending_mode(ls.BlendingMode.LinearDodge, HE); n.set_opacity(G["relief"], HE); prev = n
    for L in G["layers"]:
        ch = [c for c, k in ((BC, "color"), (RO, "rough"), (ME, "metal"), (HE, "relief"), (EM, "glow")) if k in L]; n = fill(g, prev, L["label"], ch); prev = n; made += 1
        if "color" in L: n.set_source(BC, srgb(L["color"])); n.set_opacity(L["op"], BC)
        if "rough" in L: n.set_source(RO, grey(L["rough"])); n.set_opacity(L["op"], RO)
        if "metal" in L: n.set_source(ME, grey(L["metal"])); n.set_opacity(L["op"], ME)
        if "relief" in L: space(n.set_source(HE, res(Z + L["relief"])), False); n.set_projection_mode(ls.ProjectionMode.UV); n.set_blending_mode(ls.BlendingMode.LinearDodge, HE); n.set_opacity(L["op"], HE)
        if "glow" in L: n.set_source(EM, srgb(L["glow"])); n.set_opacity(L["op"], EM)
        if "mask" in L: mask(n, L["mask"])
''' + B.CODE[B.CODE.index('idle(); t1 = time.time()'):].replace('any("glow" in G for G in K["groups"])', 'any("glow" in L for G in K["groups"] for L in G["layers"])')


def uz(name, into='paint-refined', log2=12):
    """prop_paint.uz with this stack, this program and this folder."""
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; O = D / into; stack = json.loads((O / 'stack.json').read_text()); u = B.u
    a = {'name': name, 'stack': stack, 'mesh': u(B.low_fbx(D, name)), 'masks': u(O / 'masks'), 'swatches': {g['name']: u(swatches(f"{g['swatch']}_tile.png"))[:-9] for g in stack['groups']}, 'uzp': u(O / f'{name}.uzp'), 'out': u(O / 'out'), 'log2': log2, 'maps': {k: u(D / f'maps/{name}_{f}.png') for k, f in {'Normal': 'Normal', 'AO': 'AO', 'WorldSpaceNormal': 'WorldNormal', 'Curvature': 'Curvature', 'ID': 'ID'}.items()}}
    (O / 'paint.py').write_text('ARGS = ' + repr(json.dumps(a)) + '\n' + CODE, encoding='utf-8'); p = subprocess.run([str(B.UZ), 'run', str(O / 'paint.py'), '--evaluator-profile', 'uzp-production-1'], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=B.FLAGS); (O / 'uz.log').write_text(p.stdout + p.stderr, encoding='utf-8'); i = p.stdout.find('RESULT')
    assert i >= 0, (p.stdout + p.stderr)[-1500:]; r = json.JSONDecoder().raw_decode(p.stdout[i + 6:].replace('\\"', '"'))[0]; assert 'Success' in r['export'], r; return f'PAINT {name} {r["layers"]} layers {r["seconds"]} s, all {time.time() - t0:.0f} s'


if __name__ == '__main__':
    import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)          # below normal: somebody works on this machine
    a = sys.argv[1:]; log2 = int(a.pop(a.index('--log2') + 1)) if '--log2' in a else 12; into = a.pop(a.index('--into') + 1) if '--into' in a else 'paint-refined'; do = [f for f in ('--masks', '--uz') if f in a] or ['--masks', '--uz']
    for name in [x for x in a if not x.startswith('-')]:
        if '--masks' in do: print(masks(name, into, log2), flush=True)
        if '--uz' in do: print(uz(name, into, log2), flush=True)
