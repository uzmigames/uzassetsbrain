"""python Pipeline/creature/skin_check.py BASE.png ORM.png NORMAL.png MASK.png --ppc 45 [--hollows AO.png]: does a near-human skin keep the limits of Docs/Near-Human-Guide.md, section 2?

MASK: white where bare skin is, without lips, make-up and what clothes cover; the same UV as the maps. --ppc: pixels a cm of BASE on the face. --hollows: the occlusion as it was BAKED, not the opened one of the ORM:
with it the check finds shade that was painted into the colour. A value outside its limits ends with exit code 1. It replaces paint_bar.py on skin of this kind, whose floors ask for more noise than such skin has.
It finds known faults and proves nothing else: the judge is the picture beside the concept and a reference human. The limits were set on one good man and one faulty paint.
"""
import argparse
import sys
import cv2
import numpy as np

MM = (1, 4, 16)      # a band holds what is finer than its size and coarser than the one before; the rest is the change from zone to zone


def bands(a, skin, ppc):
    w = skin.astype(np.float32); a = a.reshape(*skin.shape, -1).astype(np.float32); out, last = [], a
    for mm in MM:
        blur = lambda x: cv2.GaussianBlur(x, (0, 0), max(mm / 10 * ppc / 2.355, .3)).reshape(*skin.shape, -1)
        g = blur(a * w[..., None]) / np.maximum(blur(w), 1e-3)
        out.append((last - g)[skin]); last = g
    return out + [last[skin]]


def spread(b):
    return float(np.sqrt(((b - b.mean(0)) ** 2).sum(-1).mean()))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ('base', 'orm', 'normal', 'mask'): p.add_argument(n)
    p.add_argument('--ppc', type=float, required=True); p.add_argument('--hollows')
    a = p.parse_args()

    def read(path, like=None):
        i = cv2.imread(path)
        if i is None: sys.exit(f'cannot read {path}')
        return i if like is None or i.shape[:2] == like.shape[:2] else cv2.resize(i, like.shape[1::-1], interpolation=cv2.INTER_AREA if i.shape[0] > like.shape[0] else cv2.INTER_LINEAR)
    base = read(a.base); skin = cv2.erode((read(a.mask, base)[..., 0] > 127).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    if skin.sum() < 1000: sys.exit('the mask holds no skin')
    lab = cv2.cvtColor(base.astype(np.float32) / 255, cv2.COLOR_BGR2LAB); orm = read(a.orm, base).astype(np.float32) / 255
    n = read(a.normal, base)[..., ::-1].astype(np.float32) / 127.5 - 1; slope = n[..., :2] / np.maximum(n[..., 2:], .2)
    colour, rough, relief = bands(lab, skin, a.ppc), bands(orm[..., 1], skin, a.ppc), bands(slope, skin, a.ppc)
    said = [('spots in the colour, 4 to 16 mm (Lab)', spread(colour[2]), 0, 1.0), ('fine change of the colour, under 1 mm (Lab)', spread(colour[0]), .3, 2.0), ('zones of the colour (Lab)', spread(colour[3]), 2.0, 9.0),
            ('pores in the roughness, under 1 mm', spread(rough[0]), 0, .005), ('zones of the roughness', spread(rough[3]), .012, .10),
            ('pores in the normal map, under 1 mm (slope)', spread(relief[0]), .03, .13), ('occlusion of the ORM, mean', float(orm[..., 2][skin].mean()), .95, 1)]
    if a.hollows:
        h = bands(read(a.hollows, base)[..., 0].astype(np.float32) / 255, skin, a.ppc); light = np.concatenate([colour[2][:, 0], colour[3][:, 0] - colour[3][:, 0].mean()]); deep = np.concatenate([h[2][:, 0], h[3][:, 0] - h[3][:, 0].mean()])
        said.append(('shade in the colour: Lab lightness lost where the baked occlusion falls by .5', float(np.polyfit(deep, light, 1)[0]) * .5, -99, 6.0))
    bad = 0
    for name, v, lo, hi in said:
        ok = lo <= v <= hi; bad += not ok
        print(f'{"ok  " if ok else "BAD "} {name}: {v:.3f}' + ('' if ok else f'   (limits {max(lo, 0):g} to {hi:g})'))
    print('median colour (Lab):', np.median(lab[skin], 0).round(1))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
