"""Proportions of a standing full-body figure in a reference image (plain light background), before image-to-3D.

python measure_figure.py REF.png [OTHER.png ...] [--height-cm 176] [--json out.json]

Measures the silhouette (pixels that differ from the border colour), normalized by the figure height, so two images of the
same character in the same pose can be compared (concept vs. unclothed anatomy, for example):
  crotch      height of the gap between the legs above the ground (fraction of height)
  shoulder    widest row in the band 15-25 % below the top, arms excluded by taking the central run (fraction of height)
  hip         central-run width at the crotch level + 4 % (fraction of height)
  head        width of the central run at 6 % below the top (fraction of height)
  tip_l/r     fingertip height above the ground, image left/right (fraction of height)
  span        widest row of the whole silhouette (fraction of height)
With --height-cm the same values are also given in cm. The first image is the baseline; the others report the relative
difference to it per measure. Silhouette only: clothing widens shoulder/hip, so compare like with like or read the
difference as clothing thickness.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "generation-measure-figure",
  "stages": ["generation"],
  "status": "candidate",
  "runtime": "System Python 3; numpy, Pillow",
  "inputs": {"images": "full-body figure images on a plain studio background; the first is the baseline", "height_cm": "optional character height to report cm"},
  "outputs": {"stdout": "per-image proportions and relative difference to the baseline", "json": "optional --json file with every measure"},
  "effects": {"files": "writes only the optional --json file", "shared_app": false},
  "usage": "python Pipeline/generation/measure_figure.py REF.png OTHER.png [...] [--height-cm 176] [--json out.json]",
  "archetypes": [],
  "limits": [
    "Front or back views with the arms clear of the torso (A-pose); not for profiles",
    "Silhouette only: clothing widens shoulder and hip and loose trousers lower the crotch",
    "Background must be plain; the contact shadow is removed as darkened background colour"
  ]
}
CATALOG_JSON_END
"""
import argparse, json
import numpy as np
from PIL import Image


def mask(path, thr=28, shadow_cos=0.9995):
    """Figure pixels: colour distance to the background of the same row, taken from the left and right borders
    (the studio backgrounds have a vertical gradient). Small specks are removed by keeping the largest component
    column-wise is not needed: the threshold plus a 3x3 majority filter is enough on plain studio images."""
    im = np.asarray(Image.open(path).convert("RGB")).astype(float)
    w = max(8, im.shape[1] // 40)
    bg = np.median(np.concatenate([im[:, :w], im[:, -w:]], 1), 1)  # one colour per row
    m = np.linalg.norm(im - bg[:, None, :], axis=2) > thr
    # contact shadow = background darkened: same colour direction, lower value
    b = np.broadcast_to(bg[:, None, :], im.shape)
    cos = (im * b).sum(2) / (np.linalg.norm(im, axis=2) * np.linalg.norm(b, axis=2) + 1e-6)
    m &= ~((cos > shadow_cos) & (im.sum(2) < b.sum(2)))
    k = sum(np.roll(np.roll(m, dy, 0), dx, 1).astype(np.int8) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    return k >= 5


def runs(row):
    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def central_run(row, cx):
    rs = runs(row)
    if not rs:
        return None
    return min(rs, key=lambda r: 0 if r[0] <= cx < r[1] else min(abs(r[0] - cx), abs(r[1] - cx)))


def measure(path):
    m = mask(path)
    ys = np.where(m.sum(1) > 2)[0]
    top, bot = ys.min(), ys.max()
    H = bot - top
    cols = np.where(m[top:bot].any(0))[0]
    cx = int(np.median(np.where(m[top + int(.1 * H):top + int(.5 * H)])[1]))
    at = lambda f: top + int(f * H)
    # crotch: scanning up from the feet, first row where the centre column is filled
    crotch = None
    for y in range(bot - int(.05 * H), top + int(.3 * H), -1):
        if m[y, cx - 1:cx + 2].all():
            crotch = (bot - y) / H; break
    sh = max((central_run(m[y], cx) for y in range(at(.15), at(.25))), key=lambda r: (r[1] - r[0]) if r else 0)
    hy = bot - int(((crotch or .45) + .04) * H)
    hip = central_run(m[hy], cx)
    head = central_run(m[at(.06)], cx)
    # fingertips: trace each arm from the first row (25-50 % below the top) where it is clear of the torso, row by row, through runs that overlap the
    # previous row's run; stop when the run vanishes or gets wider than 12 % of the height (the hand touching the thigh).
    def fingertip(side):
        wide = lambda y: [r for r in runs(m[y]) if r[1] - r[0] >= .015 * H]  # ignore specks
        def outer(y):  # this side's outermost wide run, if it is clear of the body centre
            rs = wide(y)
            r = (rs[0] if side < 0 else rs[-1]) if len(rs) >= 3 else None  # arm, torso, arm
            return r if r and not r[0] <= cx < r[1] else None
        y0 = next((y for y in range(at(.25), at(.5)) if outer(y)), None)  # this arm clear of the torso
        if y0 is None:
            return None
        cur = outer(y0); low = y0
        y, gap = y0, 0
        while y < bot - 1:
            y += 1
            nxt = [r for r in runs(m[y]) if r[0] < cur[1] and r[1] > cur[0]]
            if not nxt:
                gap += 1
                if gap > .01 * H:  # short mask holes (cloth close to the background colour) are bridged
                    break
                continue
            gap = 0
            r = max(nxt, key=lambda r: min(r[1], cur[1]) - max(r[0], cur[0]))
            if r[0] <= cx < r[1] or (r[1] - r[0]) > .12 * H:
                break
            cur, low = r, y
        return (bot - low) / H
    span = max(r[1] - r[0] for r in [(c[0], c[-1]) for c in [np.where(m[y])[0] for y in range(top, bot)] if len(c)])
    return {"image": str(path), "height_px": int(H), "crotch": crotch,
            "shoulder": (sh[1] - sh[0]) / H if sh else None, "hip": (hip[1] - hip[0]) / H if hip else None,
            "head": (head[1] - head[0]) / H if head else None,
            "tip_l": fingertip(-1), "tip_r": fingertip(1), "span": span / H}


KEYS = ("crotch", "shoulder", "hip", "head", "tip_l", "tip_r", "span")


def main():
    a = argparse.ArgumentParser(); a.add_argument("images", nargs="+"); a.add_argument("--height-cm", type=float)
    a.add_argument("--json"); o = a.parse_args()
    res = [measure(p) for p in o.images]
    base = res[0]
    for r in res:
        line = [f"{r['image']}: H={r['height_px']}px"]
        for k in KEYS:
            v = r[k]
            if v is None:
                line.append(f"{k}=n/a"); continue
            s = f"{k}={v:.3f}" + (f" ({v * o.height_cm:.1f} cm)" if o.height_cm else "")
            if r is not base and base[k]:
                d = (v - base[k]) / base[k]; r[k + "_rel"] = d; s += f" [{d:+.1%}]"
            line.append(s)
        print("  ".join(line))
    if o.json:
        open(o.json, "w", encoding="utf-8").write(json.dumps({"height_cm": o.height_cm, "figures": res}, indent=1))


if __name__ == "__main__":
    main()
