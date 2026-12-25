"""Anatomical power grip (no contact search): finger joint angles from CT measurements of cylinder gripping
(Shimawaki et al. 2019, Applied Bionics and Biomechanics, doi:10.1155/2019/2839648, PMC6339738, table 2: MP/PIP/DIP per
finger for 10, 60 and 120 mm cylinders), interpolated at the flesh-equivalent diameter; then the item axis is FITTED to the
curled hand (socket derived from the grip, not the grip from the socket).
A flesh hand gripping D has its bones on a circle ~D + 2*8 mm (finger pad / palm soft tissue, assumption); a bare-bone hand
touching an item of diameter Db therefore grips like a flesh hand on D = Db - 16 mm.
Use inside Blender: angles_for(diameter), apply_grip(armature, side, angles), then fit_axis(Hand(armature, body, side), ...)."""
import math
import numpy as np
from mathutils import Euler, Matrix, Vector

CT = {10: {"index": (65.6, 105.5, 48.2), "middle": (75.9, 104.8, 64.8), "ring": (76.6, 110.5, 57.2), "pinky": (64.1, 93.0, 65.8)},
      60: {"index": (39.7, 48.0, 35.2), "middle": (46.3, 48.1, 34.5), "ring": (38.7, 48.7, 27.1), "pinky": (35.2, 32.8, 30.0)},
      120: {"index": (32.2, 24.2, 18.9), "middle": (22.9, 25.9, 20.0), "ring": (15.1, 24.7, 16.1), "pinky": (12.6, 15.2, 11.9)}}
SOFT = 0.016
# thumb: MP and IP flexion measured in the same group's CT study of cylinder pinching (Shimawaki 2020, doi:10.1155/2020/8883866):
# MP 13.9, IP 46.8 deg. Used as the thumb flexion; the CMC (thumb_01) is oriented to lay the thumb over the index middle phalanx.
THUMB_MP_IP = (13.9, 46.8)
FINGERS = ("index", "middle", "ring", "pinky")

class Hand:
    def __init__(self, arm, body, side):
        self.arm, self.side = arm, side; self.pb = arm.pose.bones
        self.rest = {}; co = np.empty(len(body.data.vertices) * 3); body.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        Mb = np.array(body.matrix_world); co = co @ Mb[:3, :3].T + Mb[:3, 3]
        gi = {g.index: g.name for g in body.vertex_groups}; self.verts = {}
        names = [f"{f}_{k}_{side}" for f in ("index", "middle", "ring", "pinky", "thumb") for k in ("01", "02", "03")]
        names += [f"hand_{side}"] + [f"{f}_metacarpal_{side}" for f in ("index", "middle", "ring", "pinky")]
        for v in body.data.vertices:
            for g in v.groups:
                n = gi[g.group]
                if n in names and g.weight > 0.5: self.verts.setdefault(n, []).append(v.index)
        self.P = {n: co[ix] for n, ix in self.verts.items()}
        self.Rinv = {n: np.array((arm.matrix_world @ arm.data.bones[n].matrix_local).inverted()) for n in names}
    def posed(self, n):
        M = np.array(self.arm.matrix_world @ self.pb[n].matrix) @ self.Rinv[n]; P = self.P.get(n)
        return None if P is None else P @ M[:3, :3].T + M[:3, 3]
    def dist(self, names, A, u):
        ds = []
        for n in names:
            P = self.posed(n)
            if P is None: continue
            v = P - A; ds.append(np.linalg.norm(v - np.outer(v @ u, u), axis=1).min())
        return min(ds) if ds else 9.0

def angles_at(d_mm):
    d = max(10.0, min(120.0, d_mm))
    lo, hi = (10, 60) if d <= 60 else (60, 120); t = (d - lo) / (hi - lo)
    return {f: tuple(a + t * (b - a) for a, b in zip(CT[lo][f], CT[hi][f])) for f in FINGERS}

def angles_for(item_diam_m):
    d = max(10.0, min(120.0, (item_diam_m - SOFT) * 1000))
    lo, hi = (10, 60) if d <= 60 else (60, 120); t = (d - lo) / (hi - lo)
    return {f: tuple(a + t * (b - a) for a, b in zip(CT[lo][f], CT[hi][f])) for f in FINGERS}, d

def set_fingers(pb, side, ang, flex_sign=1.0):
    for f in FINGERS:
        for k, a in zip(("01", "02", "03"), ang[f]): pb[f"{f}_{k}_{side}"].rotation_euler = Euler((math.radians(flex_sign * a), 0, 0), "XYZ")

def fit_axis(H, axis_dir, r, guess, span=0.05, step=0.001):
    """Item axis parallel to axis_dir (world) fitted to the curled hand: 2D search in the plane normal to it for the centre
    whose distance to the phalanges' and metacarpal heads' vertices is closest to r (each bone contributes its nearest 30 %),
    with no vertex inside r."""
    u = np.array(axis_dir) / np.linalg.norm(axis_dir); e1 = np.cross(u, [0, 0, 1.0]);
    if np.linalg.norm(e1) < 1e-6: e1 = np.cross(u, [1.0, 0, 0])
    e1 /= np.linalg.norm(e1); e2 = np.cross(u, e1)
    names = [f"{f}_{k}_{H.side}" for f in FINGERS for k in ("01", "02", "03")] + [f"{f}_metacarpal_{H.side}" for f in FINGERS]
    sets = [H.posed(n) for n in names if H.P.get(n) is not None]
    allp = np.concatenate(sets); g = np.array(guess); best = None
    for a in np.arange(-span, span + 1e-9, step):
        for b in np.arange(-span, span + 1e-9, step):
            c = g + a * e1 + b * e2; v = allp - c; d = np.linalg.norm(v - np.outer(v @ u, u), axis=1)
            if d.min() < r: continue
            cost = 0.0; i0 = 0
            for S in sets:
                ds = np.sort(d[i0:i0 + len(S)]); i0 += len(S); k = max(1, int(0.3 * len(ds))); cost += (ds[:k].mean() - r) ** 2
            if best is None or cost < best[0]: best = (cost, c)
    return best[1], math.sqrt(best[0] / len(sets))

def rest_flexion(arm, child, parent):
    """Signed rest angle (deg) of the joint at the child's head, about the child's local X (+ = flexion, as +X rotation)."""
    bc, bp = arm.data.bones[child], arm.data.bones[parent]
    cx = np.array(bc.matrix_local.col[0][:3]); cy = np.array(bc.matrix_local.col[1][:3]); py = np.array(bp.matrix_local.col[1][:3])
    return math.degrees(math.atan2(np.dot(np.cross(py, cy), cx), np.dot(py, cy)))

def apply_grip(arm, side, ang):
    """Set the anatomical joint angles: local rotation = target flexion - rest flexion of that joint."""
    pb = arm.pose.bones; rep = {}
    for f in FINGERS:
        chain = [f"{f}_metacarpal_{side}"] + [f"{f}_{k}_{side}" for k in ("01", "02", "03")]
        for j, k in enumerate(("01", "02", "03")):
            n = chain[j + 1]; rf = rest_flexion(arm, n, chain[j])
            pb[n].rotation_euler = Euler((math.radians(ang[f][j] - rf), 0, 0), "XYZ"); rep[n] = [round(ang[f][j], 1), round(rf, 1)]
    return rep
