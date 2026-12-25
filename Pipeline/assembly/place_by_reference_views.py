"""Places a rigid piece from the calibrated reference views: material mask on the photo, orientation search,
box fit with a fixed rotation, per-axis proportion and a silhouette+shading score. System Python (numpy, scipy, Pillow).
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "assembly-place-by-reference-views",
  "stages": ["fit"],
  "status": "candidate",
  "runtime": "System Python 3; numpy, scipy, Pillow",
  "inputs": {
    "views": "JSON of calibrated views (list of {name, kind:'ref', W, H, px_per_m, col0, row0, z0, z_offset, right, dir, crop[, image]}); Blender coordinates, Z up, metres",
    "refdir": "folder of the equipped reference images (ref_<Name> -> <prefix><Name>.png) when the view has no 'image'",
    "mesh": "npz {v, f} of the piece (triangles); for orient/place/score, centred on its own mean; for proportion, already in world coordinates"
  },
  "outputs": {
    "masks": "mask_<view>.npy (bool, in the 'crop' region) and masks_preview.png",
    "params": "JSON {params: [rotvec(3), t(3), log scale]} for orient/place; {t, s(3), mean} for proportion"
  },
  "effects": {"files": "writes only to --out", "shared_app": false},
  "usage": "python Pipeline/assembly/place_by_reference_views.py <masks|orient|place|proportion|score> --views V.json ...",
  "archetypes": ["plate-armour", "shoulder-accessory"],
  "limits": [
    "Depth (front-back axis) is not observed by Frontal/Back alone: pin it with --fix-y on the bone (lesson card: depth measured on the bone)",
    "The material mask (luminance < lmax and saturation < smax) works for dark metal; other materials need new thresholds",
    "The silhouette score does not replace the gate's visual review; the right orientation can have a lower IoU than a wrong one"
  ]
}
CATALOG_JSON_END

Subcommands
  common: --exclude ref_26 (views without orthographic calibration)
  masks       --views V --refdir D [--ref-prefix Walker-] --out DIR [--lmax 118 --smax 0.32]
  orient      --views V --masks DIR --refdir D --mesh M.npz --start-t x,y,z --start-scale S --out P.json [--fix-y Y]
              24 axis-aligned orientations x 3 scales, local Powell on the best 3; score = mean(IoU + 0.6 * shading NCC)
  place       --views V --masks DIR --mesh M.npz --rot rx,ry,rz (degrees, world axes, xyz order) --t x,y,z --out P.json [--max-rot 20]
              scale and translation from the mask boxes with the rotation fixed; then local refinement (accepted if it rotates < --max-rot)
  proportion  --views V --masks DIR --mesh M_world.npz --out P.json [--fix-y Y --tie-xy]
              per-world-axis scale + translation from the boxes (builds the proportion of the piece ITSELF; not for deforming
              an approved piece to fit another)
  score       --views V --masks DIR --refdir D --mesh M.npz --params P.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation as Rot


EXCLUDE = set()


def load_views(path):
    return [v for v in json.load(open(path, encoding="utf-8")) if v.get("kind") == "ref" and v["name"] not in EXCLUDE]


def ref_image(v, refdir, prefix):
    if v.get("image"):
        return Path(v["image"])
    return Path(refdir) / f"{prefix}{v['name'][4:]}.png"


def project(P, v):
    x0, y0 = v["crop"][:2]
    s = v["px_per_m"]
    r = np.asarray(v["right"], float)
    col = v["col0"] + s * (P @ r) - x0
    row = v["row0"] + s * (v["z0"] + v.get("z_offset", 0.0) - P[:, 2]) - y0
    return col, row


def key_light(v):
    r = np.asarray(v["right"], float)
    d = np.asarray(v["dir"], float)
    L = -d * np.cos(np.radians(45)) * np.cos(np.radians(6)) - r * np.cos(np.radians(45)) * np.sin(np.radians(6)) + np.array([0, 0, np.sin(np.radians(45))])
    return L / np.linalg.norm(L)


class Scene:
    def __init__(self, a, need_lum=False):
        self.views = load_views(a.views)
        self.masks = {v["name"]: np.load(Path(a.masks) / f"mask_{v['name']}.npy") for v in self.views}
        self.lum = {}
        if need_lum:
            for v in self.views:
                img = Image.open(ref_image(v, a.refdir, a.ref_prefix)).convert("L").crop(tuple(v["crop"]))
                self.lum[v["name"]] = np.asarray(img, float)
        D = np.load(a.mesh)
        self.mean = D["v"].mean(0)
        self.V0 = D["v"] - self.mean
        self.F = D["f"]
        self.target = {}
        for v in self.views:
            ys, xs = np.nonzero(self.masks[v["name"]])
            self.target[v["name"]] = np.array([np.percentile(xs, 1), np.percentile(xs, 99), np.percentile(ys, 1), np.percentile(ys, 99)])

    def place(self, p):
        R = Rot.from_rotvec(p[:3]).as_matrix()
        return (self.V0 * np.exp(p[6])) @ R.T + p[3:6]

    def render(self, P, v, shade=True):
        m = self.masks[v["name"]]
        col, row = project(P, v)
        c2 = np.stack([col, row], 1)[self.F]
        sil = Image.new("1", (m.shape[1], m.shape[0]), 0)
        ds = ImageDraw.Draw(sil)
        img = None
        if shade:
            T = P[self.F]
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
            d = np.asarray(v["dir"], float)
            n[(n @ -d) < 0] *= -1
            sh = 40 + 200 * np.clip(n @ key_light(v), 0, 1)
            order = np.argsort(-(T.mean(1) @ d))
            img = Image.new("L", (m.shape[1], m.shape[0]), 0)
            dr = ImageDraw.Draw(img)
            for i in order:
                poly = [tuple(q) for q in c2[i]]
                dr.polygon(poly, fill=int(sh[i]))
                ds.polygon(poly, fill=1)
            img = np.asarray(img, float)
        else:
            for t in c2:
                ds.polygon([tuple(q) for q in t], fill=1)
        return img, np.asarray(sil, bool)

    def scores(self, P):
        out = {}
        for v in self.views:
            m = self.masks[v["name"]]
            img, rs = self.render(P, v, shade=bool(self.lum))
            iou = (rs & m).sum() / max((rs | m).sum(), 1)
            ncc = 0.0
            both = rs & m
            if self.lum and both.sum() > 50:
                a = img[both] - img[both].mean()
                b = self.lum[v["name"]][both] - self.lum[v["name"]][both].mean()
                ncc = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9))
            out[v["name"]] = (float(iou), ncc)
        return out

    def box_loss(self, P, verbose=False):
        L, rep = 0.0, {}
        for v in self.views:
            col, row = project(P, v)
            b = np.array([np.percentile(col, 1), np.percentile(col, 99), np.percentile(row, 1), np.percentile(row, 99)])
            t = self.target[v["name"]]
            L += np.sum(((b - t) / 100.0) ** 2)
            rep[v["name"]] = (b - t).round(1).tolist()
        return (L, rep) if verbose else L


def cmd_masks(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tiles, stats = [], {}
    for v in load_views(a.views):
        x0, y0, x1, y1 = v["crop"]
        im = np.asarray(Image.open(ref_image(v, a.refdir, a.ref_prefix)).convert("RGB")).astype(float)[y0:y1, x0:x1]
        mx, mn = im.max(2), im.min(2)
        S = (mx - mn) / np.maximum(mx, 1)
        L = 0.2126 * im[..., 0] + 0.7152 * im[..., 1] + 0.0722 * im[..., 2]
        m = nd.binary_opening((L < a.lmax) & (S < a.smax), iterations=1)
        lab, n = nd.label(m)
        if n:
            m = lab == (np.argmax(nd.sum(m, lab, range(1, n + 1))) + 1)
        m = nd.binary_fill_holes(nd.binary_closing(m, iterations=3))
        np.save(out / f"mask_{v['name']}.npy", m)
        stats[v["name"]] = int(m.sum())
        ov = im.copy()
        ov[m] = ov[m] * 0.4 + np.array([0, 255, 0]) * 0.6
        tiles.append(Image.fromarray(ov.astype(np.uint8)).resize((240, int(240 * im.shape[0] / im.shape[1]))))
    W = sum(t.width for t in tiles)
    H = max(t.height for t in tiles)
    board = Image.new("RGB", (W, H))
    x = 0
    for t in tiles:
        board.paste(t, (x, 0))
        x += t.width
    board.save(out / "masks_preview.png")
    print("MASKS", json.dumps(stats))


def cmd_orient(a):
    sc = Scene(a, need_lum=True)
    t0 = np.array([float(x) for x in a.start_t.split(",")])
    ls0 = np.log(a.start_scale)

    def loss(p):
        val = -np.mean([i + 0.6 * n for i, n in sc.scores(sc.place(p)).values()])
        if a.fix_y is not None:
            val += 400 * (p[4] - a.fix_y) ** 2
        return val

    cands = []
    for R in Rot.create_group("O"):
        for ds in (0.9, 1.0, 1.1):
            p = np.r_[R.as_rotvec(), t0, ls0 + np.log(ds)]
            cands.append((loss(p), p))
    cands.sort(key=lambda c: c[0])
    best = None
    for _, p0 in cands[:3]:
        r = minimize(loss, p0, method="Powell", options={"maxiter": 1500, "xtol": 1e-4, "ftol": 1e-5})
        if best is None or r.fun < best.fun:
            best = r
    s = sc.scores(sc.place(best.x))
    json.dump({"params": best.x.tolist(), "scores": s, "mesh_mean": sc.mean.tolist()}, open(a.out, "w"), indent=1)
    print("ORIENT", json.dumps({k: [round(i, 3), round(n, 3)] for k, (i, n) in s.items()}))


def cmd_place(a):
    sc = Scene(a)
    R = Rot.from_euler("xyz", [float(x) for x in a.rot.split(",")], degrees=True).as_rotvec()
    t0 = np.array([float(x) for x in a.t.split(",")])
    p = np.r_[R, t0, np.log(0.2 / np.ptp(sc.V0, 0).max())]
    r1 = minimize(lambda q: sc.box_loss(sc.place(np.r_[R, q])), p[3:], method="Powell", options={"maxiter": 4000, "xtol": 1e-6, "ftol": 1e-9})
    p = np.r_[R, r1.x]
    r2 = minimize(lambda q: sc.box_loss(sc.place(q)), p, method="Powell", options={"maxiter": 6000, "xtol": 1e-6, "ftol": 1e-9})
    dR = float(np.degrees((Rot.from_rotvec(r2.x[:3]) * Rot.from_rotvec(R).inv()).magnitude()))
    q = r2.x if dR < a.max_rot else p
    L, rep = sc.box_loss(sc.place(q), True)
    json.dump({"params": q.tolist(), "rot_change_deg": dR, "box_residual_px": rep, "mesh_mean": sc.mean.tolist()}, open(a.out, "w"), indent=1)
    print("PLACE", "rot change deg", round(dR, 1), "scale", round(float(np.exp(q[6])), 4), json.dumps(rep))


def cmd_proportion(a):
    sc = Scene(a)

    def unpack(q):
        s = np.exp(q[3:6])
        if a.tie_xy:
            s[1] = s[0]
        t = q[:3].copy()
        if a.fix_y is not None:
            t[1] = a.fix_y
        return t, s

    def loss(q):
        t, s = unpack(q)
        return sc.box_loss(sc.V0 * s + t)

    q0 = np.r_[sc.mean, 0, 0, 0]
    r = minimize(loss, q0, method="Powell", options={"maxiter": 6000, "xtol": 1e-6, "ftol": 1e-10})
    t, s = unpack(r.x)
    L, rep = sc.box_loss(sc.V0 * s + t, True)
    json.dump({"t": t.tolist(), "s": s.tolist(), "mean": sc.mean.tolist(), "box_residual_px": rep}, open(a.out, "w"), indent=1)
    print("PROPORTION", "scale xyz", s.round(3).tolist(), json.dumps(rep))


def cmd_score(a):
    sc = Scene(a, need_lum=True)
    p = np.array(json.load(open(a.params))["params"])
    s = sc.scores(sc.place(p))
    print("SCORE", json.dumps({k: [round(i, 3), round(n, 3)] for k, (i, n) in s.items()}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("masks", "orient", "place", "proportion", "score"):
        p = sub.add_parser(name)
        p.add_argument("--views", required=True)
        p.add_argument("--refdir")
        p.add_argument("--ref-prefix", default="", help="what the picture names begin with: ref_Front is <refdir>/<ref-prefix>Front.png")
        p.add_argument("--exclude", default="", help="views to ignore, comma-separated (e.g. ref_26, perspective)")
        if name != "masks":
            p.add_argument("--masks", required=True)
            p.add_argument("--mesh", required=True)
        if name in ("masks", "orient", "place", "proportion"):
            p.add_argument("--out", required=True)
        if name == "masks":
            p.add_argument("--lmax", type=float, default=118)
            p.add_argument("--smax", type=float, default=0.32)
        if name == "orient":
            p.add_argument("--start-t", required=True)
            p.add_argument("--start-scale", type=float, required=True)
            p.add_argument("--fix-y", type=float)
        if name == "place":
            p.add_argument("--rot", required=True)
            p.add_argument("--t", required=True)
            p.add_argument("--max-rot", type=float, default=20.0)
        if name == "proportion":
            p.add_argument("--fix-y", type=float)
            p.add_argument("--tie-xy", action="store_true")
        if name == "score":
            p.add_argument("--params", required=True)
    a = ap.parse_args()
    EXCLUDE.update(x for x in a.exclude.split(",") if x)
    {"masks": cmd_masks, "orient": cmd_orient, "place": cmd_place, "proportion": cmd_proportion, "score": cmd_score}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
