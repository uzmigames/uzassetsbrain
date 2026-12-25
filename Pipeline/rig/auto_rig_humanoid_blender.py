"""Inside Blender (headless, --factory-startup): rig an UNBOUND generated humanoid mesh to a UE-named skeleton.

  blender -b --factory-startup --python Pipeline/rig/auto_rig_humanoid_blender.py -- \
      --mesh IN.blend|IN.glb [--object NAME] --skeleton SKELETON.blend --armature MH_Base --out OUT_DIR \
      [--bones main|ue|all] [--influences 4] [--fingers 5] [--method auto|heat|proxy|distance] [--voxel M]
      [--no-symmetric] [--ground] [--no-render] [--rigid-ids 5,6,8]

The mesh is read in Blender's frame: metres, Z up, the character facing -Y, its left toward +X (the MetaHuman/UE
convention), in an A-pose (arms down and out, hands clear of the thighs). Without --object every mesh object of the input
is joined into one. The input files are only read; everything is written to OUT_DIR.

Steps:
  1. Landmarks by horizontal slices of the surface (area-weighted samples, 2D connected components per slice):
     crotch (the trunk splits into two legs), arm runs (lateral components, hand bottom to armpit), the arm axis and its
     radius profile (shoulder above the armpit by one arm radius, wrist at the narrowest section before the hand, elbow
     at the skeleton's own upper-arm/forearm ratio), finger tips (geodesic maxima from the wrist over the mesh edges),
     legs (hip at 0.15 of crotch->armpit, ankle where the leg depth drops to 1.25x the shin depth, knee at the
     skeleton's thigh/calf ratio, ball at 0.68 of ankle->toe), neck (narrowest trunk section between shoulders and head),
     chin and crown. Left and right are averaged into one symmetric set unless --no-symmetric.
  2. The skeleton's bones (by --bones: main = body chain with 5-finger hands, ue = main + twist + toe bones (default),
     all = every bone, the extras following their nearest placed ancestor) are re-placed on the landmarks in rest pose:
     UE names and hierarchy are kept, and each bone keeps its source orientation relative to its limb segment (the source
     frame turned by the minimal rotation from the source segment to the new one), so the bone-roll convention survives.
     Hands map by a Kabsch fit of the 5 source finger tips onto the measured ones, then one rotation per finger.
  3. Weights on the main chain only (no twist, toe or facial weights): bone heat on a helper armature whose bones run
     along the limb segments (the UE bones themselves point sideways); if heat leaves vertices or bones without weight,
     bone heat on a voxel-remeshed proxy transferred to the mesh (inverse-distance of the 4 nearest proxy vertices);
     last resort, inverse distance to the segments. Remaining unweighted vertices copy their nearest weighted neighbour;
     then at most --influences per vertex, normalized. With --rigid-ids (FACE id_layer values of rigid materials), a
     plate of them (a FACE part_id region, else a connected piece) whose weight is split over a joint is bound 100%
     to the joint's parent bone so it moves as one solid (rigid_plates.py).
  4. OUT_DIR/rig.blend: the mesh parented to the armature with an Armature modifier, rest pose.
  5. ROM evidence: rest + 6 poses (arms_up, arms_forward, squat, twist, head_turn, fist) rendered front and side
     (Workbench clay) to OUT_DIR/rom/<pose>-<view>.png, and OUT_DIR/rig-report.json with the bone count, landmarks,
     weights and the numeric checks: every vertex weighted, every main-chain bone weighted, max influences, symmetric
     weights (mirrored weights interpolated at the mirrored position), finger tips per hand == --fingers.
Exit 0 when every check passes, 1 when one fails, 2 on bad input. The last stdout line `AUTO_RIG_REPORT {...}` repeats
the report. Numeric checks and clay renders are evidence; they never grant visual acceptance of the rig.
"""
import argparse
import heapq
import itertools
import json
import math
import re
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lbs_weights import PRIMARY  # noqa: E402  (UE/Manny primary body bones, shared with the weight tools)
from rigid_plates import joint_caps  # noqa: E402

FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky')
TWIST = re.compile(r'_twist_0\d_[lr]$')
TOE = re.compile(r'^(bigtoe|indextoe|middletoe|ringtoe|littletoe)_')
SIDES = {'l': 1.0, 'r': -1.0}
POSES = ('rest', 'arms_up', 'arms_forward', 'squat', 'twist', 'head_turn', 'fist')
VIEWS = ('front', 'side')


class BadInput(Exception):
    pass


# ---------------------------------------------------------------- small math helpers (numpy, armature space = world)
def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v * 0.0


def axis_angle(axis, angle):
    x, y, z = unit(axis)
    c, s, t = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return np.array([[t*x*x + c, t*x*y - s*z, t*x*z + s*y],
                     [t*x*y + s*z, t*y*y + c, t*y*z - s*x],
                     [t*x*z - s*y, t*y*z + s*x, t*z*z + c]])


def rot_between(a, b):
    """Minimal rotation taking direction a to direction b."""
    a, b = unit(a), unit(b)
    if not a.any() or not b.any():
        return np.eye(3)
    c = float(np.clip(a @ b, -1, 1))
    axis = np.cross(a, b)
    if np.linalg.norm(axis) < 1e-9:
        if c > 0:
            return np.eye(3)
        perp = np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0])
        return axis_angle(perp, math.pi)
    return axis_angle(axis, math.acos(c))


def kabsch(A, B, w):
    """Rotation R minimizing sum w |R a - b|^2."""
    Hm = (np.asarray(A) * np.asarray(w)[:, None]).T @ np.asarray(B)
    U, _, Vt = np.linalg.svd(Hm)
    d = np.sign(np.linalg.det(Vt.T @ U.T)) or 1.0
    return Vt.T @ np.diag([1, 1, d]) @ U.T


def side_of(name):
    return name[-1] if name[-2:] in ('_l', '_r') else None


def mirror_name(name):
    return name[:-1] + {'l': 'r', 'r': 'l'}[name[-1]] if side_of(name) else name


# ---------------------------------------------------------------- input
def load_mesh(path, object_name):
    path = Path(path)
    if not path.is_file():
        raise BadInput(f'mesh file not found: {path}')
    before = set(bpy.data.objects)
    if path.suffix.lower() == '.blend':
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            dst.objects = list(src.objects)
        for ob in dst.objects:
            if ob is not None:
                bpy.context.scene.collection.objects.link(ob)
    elif path.suffix.lower() in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif path.suffix.lower() == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(path))
    else:
        raise BadInput(f'unsupported mesh format: {path.suffix}')
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH' and (object_name is None or o.name == object_name)]
    if not meshes:
        raise BadInput(f'no mesh object {object_name or ""} in {path}')
    notes = []
    for ob in meshes:
        ob.data = ob.data.copy()
        ob.data.transform(ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)
        if ob.data.shape_keys:
            raise BadInput(f'{ob.name} has shape keys; an unbound mesh without shape keys is expected')
        for mod in list(ob.modifiers):
            if mod.type == 'ARMATURE':
                ob.modifiers.remove(mod)
                notes.append(f'removed armature modifier of {ob.name}')
        if ob.vertex_groups:
            notes.append(f'cleared {len(ob.vertex_groups)} vertex groups of {ob.name}')
            ob.vertex_groups.clear()
    for ob in new:
        if ob not in meshes:
            bpy.data.objects.remove(ob, do_unlink=True)
    if len(meshes) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for ob in meshes:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        notes.append(f'joined {len(meshes)} mesh objects')
    mesh = bpy.context.view_layer.objects.active if len(meshes) > 1 else meshes[0]
    mesh.name = object_name or path.stem
    return mesh, notes


def load_skeleton(path, name):
    path = Path(path)
    if not path.is_file():
        raise BadInput(f'skeleton file not found: {path}')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if name not in src.objects:
            raise BadInput(f'no object {name} in {path}')
        dst.objects = [name]
    ob = dst.objects[0]
    if ob.type != 'ARMATURE':
        raise BadInput(f'{name} is not an armature')
    m = np.array(ob.matrix_world)
    bones = {}
    for b in ob.data.bones:
        h = m[:3, :3] @ np.array(b.head_local) + m[:3, 3]
        t = m[:3, :3] @ np.array(b.tail_local) + m[:3, 3]
        z_arm = np.array(b.matrix_local)[:3, 2]       # Bone.z_axis is parent-relative; the rest frame is matrix_local
        bones[b.name] = {'parent': b.parent.name if b.parent else None, 'head': h, 'tail': t,
                         'z': unit(m[:3, :3] @ z_arm), 'deform': b.use_deform}
    order = [b.name for b in ob.data.bones]           # parents come before children
    bpy.data.objects.remove(ob, do_unlink=True)
    return bones, order


def mesh_arrays(ob):
    me = ob.data
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', T)
    E = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', E)
    return V, T.reshape(-1, 3), E.reshape(-1, 2)


def sample_surface(V, T, count, seed=0):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if area.sum() <= 0:
        raise BadInput('mesh has no surface area')
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(T), size=count, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    return (1 - r1)[:, None] * a[pick] + (r1 * (1 - r2))[:, None] * b[pick] + (r1 * r2)[:, None] * c[pick]


# ---------------------------------------------------------------- landmarks
def slice_components(P, idx, cell, min_points=8):
    keys = np.floor(P[idx, :2] / cell).astype(np.int64)
    uniq, inv = np.unique(keys, axis=0, return_inverse=True)
    cells = uniq.tolist()
    lookup = {tuple(k): i for i, k in enumerate(cells)}
    label = [-1] * len(cells)
    count = 0
    for start in range(len(cells)):
        if label[start] >= 0:
            continue
        label[start] = count
        stack = [start]
        while stack:
            cx, cy = cells[stack.pop()]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    j = lookup.get((cx + dx, cy + dy))
                    if j is not None and label[j] < 0:
                        label[j] = count
                        stack.append(j)
        count += 1
    per_point = np.asarray(label)[inv.ravel()]
    comps = []
    for c in range(count):
        members = idx[per_point == c]
        if len(members) < min_points:
            continue
        q = P[members]
        comps.append({'idx': members, 'xmin': q[:, 0].min(), 'xmax': q[:, 0].max(), 'ymin': q[:, 1].min(),
                      'ymax': q[:, 1].max(), 'cx': q[:, 0].mean(), 'cy': q[:, 1].mean()})
    return comps


def geodesic(V, E, verts, seeds):
    """Dijkstra over mesh edges restricted to `verts` (bool mask) from `seeds` (indices)."""
    keep = verts[E[:, 0]] & verts[E[:, 1]]
    e = E[keep]
    length = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    adj = {}
    for (i, j), w in zip(e.tolist(), length.tolist()):
        adj.setdefault(i, []).append((j, w))
        adj.setdefault(j, []).append((i, w))
    dist = {int(s): 0.0 for s in seeds}
    heap = [(0.0, int(s)) for s in seeds]
    heapq.heapify(heap)
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist.get(i, math.inf):
            continue
        for j, w in adj.get(i, ()):
            nd = d + w
            if nd < dist.get(j, math.inf):
                dist[j] = nd
                heapq.heappush(heap, (nd, j))
    return dist, adj


def finger_tips(V, E, wrist, tip_far, side, xc):
    """Geodesic maxima from the wrist over the hand's mesh vertices: one per separated finger."""
    hl = float(np.linalg.norm(tip_far - wrist))
    u = unit(tip_far - wrist)
    rel = V - wrist
    proj = rel @ u
    mask = (proj > -0.05 * hl) & (np.linalg.norm(rel, axis=1) < 1.6 * hl) & ((V[:, 0] - xc) * side > 0)
    # seeds on the wrist cross-section only: the wrist-plane band also cuts the trunk and skirt beside a hand held close
    # to the body, and seeds there grow trunk/skirt hems into false finger tips
    seeds = np.nonzero(mask & (proj < 0.04 * hl) & (np.linalg.norm(rel, axis=1) < 0.5 * hl))[0]
    if len(seeds) == 0 or mask.sum() < 20:
        return [], 0
    dist, adj = geodesic(V, E, mask, seeds)
    if not dist:
        return [], 0
    dmax = max(dist.values())
    radius = 0.15 * hl
    candidates = [i for i, d in dist.items() if d >= 0.3 * dmax and all(dist.get(j, 0) <= d for j, _ in adj.get(i, ()))]
    peaks = []
    for i in sorted(candidates, key=lambda k: -dist[k]):
        # geodesic local maximum within `radius`: no reachable vertex nearby along the surface is farther from the wrist
        local, heap, best = {i: 0.0}, [(0.0, i)], True
        while heap and best:
            d, a = heapq.heappop(heap)
            for b, w in adj.get(a, ()):
                nd = d + w
                if nd <= radius and nd < local.get(b, math.inf):
                    local[b] = nd
                    if dist.get(b, 0) > dist[i] + 1e-9:
                        best = False
                        break
                    heapq.heappush(heap, (nd, b))
        if best and all(np.linalg.norm(V[i] - V[p]) > 0.08 * hl for p in peaks):
            peaks.append(i)
    return [V[i].copy() for i in peaks], len(peaks)


def measure(V, E, P, ratios, xc):
    z0, ztop = float(P[:, 2].min()), float(P[:, 2].max())
    H = ztop - z0
    n = 160
    dz, cell = H / n, H / 90
    S = []
    for k in range(n):
        lo = z0 + k * dz
        idx = np.nonzero((P[:, 2] >= lo) & (P[:, 2] < lo + dz))[0]
        S.append(slice_components(P, idx, cell) if len(idx) else [])

    def zk(k):
        return z0 + (k + 0.5) * dz

    def spans(c):
        return c['xmin'] < xc - cell and c['xmax'] > xc + cell

    def central(k):
        found = [c for c in S[k] if spans(c)]
        return max(found, key=lambda c: len(c['idx'])) if found else None

    notes = []
    # crotch: from the trunk downward, the first slice where no component crosses the midline
    k = int(0.5 * n)
    while k < int(0.85 * n) and central(k) is None:
        k += 1
    kc = k
    while kc > 0 and central(kc) is not None:
        kc -= 1
    legs_separated = kc > 2 and central(kc) is None
    if not legs_separated:
        notes.append('legs not separated by slices (robe or fused legs): leg joints from trunk proportions')

    def leg_comp(k, s):
        if not legs_separated or k > kc:
            return None
        found = [c for c in S[k] if not spans(c) and (c['cx'] - xc) * s > 0]
        return min(found, key=lambda c: abs(c['cx'] - xc)) if found else None

    L = {}
    for sname, s in SIDES.items():
        # arm run: per slice the outermost lateral component that is not the leg
        hits = {}
        for k in range(n):
            leg = leg_comp(k, s)
            found = [c for c in S[k] if not spans(c) and (c['cx'] - xc) * s > 0 and c is not leg]
            if found:
                hits[k] = max(found, key=lambda c: abs(c['cx'] - xc))
        runs, cur = [], []
        for k in sorted(hits):
            if cur and k - cur[-1] > 2:
                runs.append(cur)
                cur = []
            cur.append(k)
        if cur:
            runs.append(cur)
        runs = [r for r in runs if len(r) >= 4]
        if not runs:
            raise BadInput(f'no arm found on side {sname}: the arms must hang clear of the body (A-pose)')
        # the arm is the longest lateral run (hand bottom to armpit); short runs are leg-top, tasset or skirt fragments
        # beside the crotch, never the lowest run by default
        run = max(runs, key=len)
        k_bot, k_top = run[0], run[-1]
        z_armpit = zk(k_top) + dz / 2
        pts = np.concatenate([P[hits[k]['idx']] for k in run])
        cents = np.array([[hits[k]['cx'], hits[k]['cy'], zk(k)] for k in run])
        upper = cents[[i for i, k in enumerate(run) if k >= k_bot + 0.45 * (k_top - k_bot)]]
        if len(upper) < 3:
            upper = cents
        c0 = upper.mean(0)
        u = np.linalg.svd(upper - c0)[2][0]
        if u @ np.array([s, 0, -1.0]) < 0:
            u = -u
        dist_axis = np.linalg.norm((upper - c0) - np.outer((upper - c0) @ u, u), axis=1)
        top_pts = pts[pts[:, 2] > zk(k_bot) + 0.45 * (z_armpit - zk(k_bot))]
        rel = top_pts - c0
        r_arm = float(np.median(np.linalg.norm(rel - np.outer(rel @ u, u), axis=1))) if len(top_pts) else 0.03 * H
        # the shoulder joint sits about two arm radii above the armpit (MetaHuman: glenohumeral 8-11 cm over the axilla)
        z_sh = z_armpit + 2.0 * r_arm
        t_sh = (z_sh - c0[2]) / u[2] if abs(u[2]) > 0.2 else -float(np.max((pts - c0) @ -u))
        shoulder = c0 + u * t_sh
        s_pts = (pts - shoulder) @ u
        tip_far = pts[int(np.argmax(s_pts))]
        Lt = float(s_pts.max())
        bins = 40
        width = Lt / bins
        radial = np.linalg.norm((pts - shoulder) - np.outer(s_pts, u), axis=1)
        prof = np.full(bins, np.nan)
        for b in range(bins):
            m = (s_pts >= b * width) & (s_pts < (b + 1) * width)
            if m.sum() >= 10:
                prof[b] = np.percentile(radial[m], 90)     # spread, not median: separated fingers stay wide
        smooth = np.array([np.nanmean(prof[max(0, b - 1):b + 2]) if not np.all(np.isnan(prof[max(0, b - 1):b + 2]))
                           else np.nan for b in range(bins)])
        # wrist: the narrowest section just before the hand flares (the first bin past mid-arm wider than 1.3x the
        # narrowest forearm section so far)
        s_w = None
        start = int(0.4 * bins)
        for b in range(int(0.55 * bins), bins):
            ref = smooth[start:b]
            if not np.isfinite(smooth[b]) or not np.isfinite(ref).any():
                continue
            if smooth[b] > 1.3 * np.nanmin(ref):
                lo = max(start, b - int(0.15 * bins))
                window = smooth[lo:b]
                low = np.nanmin(window)
                b_w = lo + max(i for i, v in enumerate(window) if np.isfinite(v) and v <= 1.05 * low)
                s_w = (b_w + 1.0) * width
                break
        if s_w is None:
            s_w = ratios['wrist_of_tip'] * Lt
            notes.append(f'{sname}: no wrist constriction; wrist at the skeleton ratio {ratios["wrist_of_tip"]:.2f}')

        def snap(s_val, fallback):
            m = np.abs(s_pts - s_val) < width
            return pts[m].mean(0) if m.sum() >= 10 else fallback

        wrist = snap(s_w, shoulder + u * s_w)
        s_e = ratios['elbow'] * s_w
        elbow = snap(s_e, shoulder + u * s_e)
        tips, count = finger_tips(V, E, wrist, tip_far, s, xc)
        L[sname] = {'shoulder': shoulder, 'elbow': elbow, 'wrist': wrist, 'tip_far': tip_far, 'tips': tips,
                    'tip_count': count, 'z_armpit': z_armpit, 'z_hand_bottom': zk(k_bot) - dz / 2,
                    'arm_radius': r_arm, 'arm_samples': np.concatenate([hits[k]['idx'] for k in run])}

    z_armpit = 0.5 * (L['l']['z_armpit'] + L['r']['z_armpit'])
    k_arm = min(n - 1, int((z_armpit - z0) / dz))
    if legs_separated:
        z_crotch = zk(kc) + dz / 2
    else:
        z_crotch = z0 + 0.45 * (z_armpit - z0)
        kc = int((z_crotch - z0) / dz)
    z_hip = z_crotch + 0.15 * (z_armpit - z_crotch)
    k_hip = int((z_hip - z0) / dz)
    trunk = central(k_hip) or central(min(n - 1, k_hip + 2))
    y_hip = trunk['cy'] if trunk else float(np.median(P[:, 1]))
    half = (trunk['xmax'] - trunk['xmin']) / 2 if trunk else 0.1 * H
    for sname, s in SIDES.items():
        cols = {k: leg_comp(k, s) for k in range(kc + 1)}
        cols = {k: c for k, c in cols.items() if c is not None}
        if cols:
            top = max(cols)
            hip = np.array([cols[top]['cx'], y_hip, z_hip])
            mid = [cols[k]['ymax'] - cols[k]['ymin'] for k in cols if 0.35 * kc <= k <= 0.65 * kc]
            d_ref = float(np.median(mid)) if mid else None
            k_an = None
            low = [k for k in cols if k <= 0.5 * kc]
            k_foot = max(low, key=lambda k: cols[k]['ymax'] - cols[k]['ymin']) if low else min(cols)
            for k in sorted(cols):                    # from the foot's deepest section up to the shin
                if k > k_foot and d_ref and cols[k]['ymax'] - cols[k]['ymin'] <= 1.25 * d_ref:
                    k_an = k
                    break
            z_an = zk(k_an) if k_an is not None else z0 + 0.06 * H
            z_an = float(np.clip(z_an, z0 + 0.03 * H, z0 + 0.45 * (z_crotch - z0)))
            k_an = int((z_an - z0) / dz)
            c_an = cols.get(k_an) or cols[min(cols, key=lambda k: abs(k - k_an))]
            ankle = np.array([c_an['cx'], c_an['cy'], z_an])
            foot = np.concatenate([P[cols[k]['idx']] for k in cols if zk(k) <= z_an + dz])
        else:
            hip = np.array([xc + s * 0.45 * half, y_hip, z_hip])
            ankle = np.array([hip[0], y_hip, z0 + 0.06 * H])
            foot = P[(P[:, 2] < ankle[2]) & ((P[:, 0] - xc) * s > 0)]
            if len(foot) == 0:
                foot = ankle[None]
        knee = hip + ratios['knee'] * (ankle - hip)
        k_kn = int((knee[2] - z0) / dz)
        if k_kn in cols:
            knee[:2] = cols[k_kn]['cx'], cols[k_kn]['cy']
        toe = foot[int(np.argmin(foot[:, 1]))]
        heel = foot[int(np.argmax(foot[:, 1]))]
        ball_y = ankle[1] + 0.68 * (toe[1] - ankle[1])
        near = foot[np.abs(foot[:, 1] - ball_y) < 0.02 * H]
        # ball joint: 0.45 of the foot's own thickness there (a stylized boot is much thicker than a bare foot), never
        # lower than the skeleton's ball/ankle height ratio
        top = float(near[:, 2].max()) if len(near) else ankle[2]
        ball = np.array([near[:, 0].mean() if len(near) else ankle[0], ball_y,
                         max(z0 + 0.45 * (min(top, ankle[2]) - z0), z0 + ratios['ball_height'] * (ankle[2] - z0))])
        L[sname].update({'hip': hip, 'knee': knee, 'ankle': ankle, 'ball': ball, 'toe': toe, 'heel': heel})
        if (heel[1] - ankle[1]) > 1.5 * max(ankle[1] - toe[1], 1e-6) and legs_separated:
            raise BadInput('the feet point toward +Y: the character must face -Y (rotate the mesh 180 degrees)')

    widths = {k: (central(k)['xmax'] - central(k)['xmin'], central(k)['cy']) for k in range(k_arm, n) if central(k)}
    ks = [k for k in widths if zk(k) < ztop - 0.05 * H]
    if not ks:
        raise BadInput('no trunk above the armpits')
    k_n = min(ks, key=lambda k: widths[k][0])
    w_min = widths[k_n][0]
    above = [k for k in widths if k > k_n]
    below = [k for k in widths if k <= k_n]
    w_head = max(widths[k][0] for k in above) if above else w_min
    w_sh = max(widths[k][0] for k in below)
    k_chin = next((k for k in sorted(above) if widths[k][0] >= w_min + 0.5 * (w_head - w_min)), k_n)
    k_base = next((k for k in sorted(below, reverse=True) if widths[k][0] >= w_min + 0.5 * (w_sh - w_min)), k_n)
    if w_min > 0.85 * min(w_head, w_sh):
        k_chin = k_base = k_n
        notes.append('no distinct neck: neck bones packed at the head-trunk junction')
    sh_z = max(L['l']['shoulder'][2], L['r']['shoulder'][2])
    z_base = max(zk(k_base), sh_z + 0.01 * H)
    z_head = max(zk(k_chin), z_base + 0.02 * H)
    y_neck = widths[k_n][1]
    C = {'pelvis_hip': np.array([xc, y_hip, z_hip]), 'neck_base': np.array([xc, widths[k_base][1], z_base]),
         'head': np.array([xc, y_neck, z_head]), 'crown': np.array([xc, y_neck, ztop]),
         'crotch_point': np.array([xc, y_hip, z_crotch]), 'z_crotch': z_crotch, 'z_armpit': z_armpit,
         'floor': z0, 'height': H, 'xc': xc}
    return L, C, notes


def symmetrize(L, xc):
    def m(p):
        return np.array([2 * xc - p[0], p[1], p[2]])
    for key in ('shoulder', 'elbow', 'wrist', 'tip_far', 'hip', 'knee', 'ankle', 'ball', 'toe', 'heel'):
        avg = 0.5 * (L['l'][key] + m(L['r'][key]))
        L['l'][key], L['r'][key] = avg, m(avg)
    for key in ('arm_radius',):
        L['l'][key] = L['r'][key] = 0.5 * (L['l'][key] + L['r'][key])


# ---------------------------------------------------------------- skeleton placement
def select_bones(src, order, mode):
    def wanted(name):
        if mode == 'all':
            return True
        if not PRIMARY.match(name):
            return False
        return mode == 'ue' or not (TWIST.search(name) or TOE.match(name))
    keep = [b for b in order if wanted(b)]
    for need in ('pelvis', 'head', 'clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l', 'thigh_l', 'calf_l', 'foot_l'):
        for name in (need, mirror_name(need)):
            if name not in src:
                raise BadInput(f'skeleton lacks the UE bone {name}')
    parents = {}
    kept = set(keep)
    for b in keep:
        p = src[b]['parent']
        while p is not None and p not in kept:
            p = src[p]['parent']
        parents[b] = p
    return keep, parents


def chain(src, prefix):
    return sorted(b for b in src if re.fullmatch(prefix + r'_0\d', b))


def finger_bones(keep, finger, side):
    return [b for b in keep if b.startswith(finger + '_') and b.endswith('_' + side)
            and (re.search(r'_0[123]_', b) or '_metacarpal_' in b)]


def src_tip(src, finger, side):
    ph = sorted(b for b in src if re.fullmatch(f'{finger}_0[123]_{side}', b))
    if len(ph) < 2:
        return None
    a, b = src[ph[-2]]['head'], src[ph[-1]]['head']
    return b + 0.9 * (b - a)


def assign_hand(src, side, Ls):
    """Rotation, scale and finger->tip assignment mapping the source hand onto the measured one."""
    wrist_s = src[f'hand_{side}']['head']
    fore_s = unit(wrist_s - src[f'lowerarm_{side}']['head'])
    fore_t = unit(Ls['wrist'] - Ls['elbow'])
    tips_s = {f: src_tip(src, f, side) for f in FINGERS}
    tips_s = {f: t for f, t in tips_s.items() if t is not None}
    hl_s = max((np.linalg.norm(t - wrist_s) for t in tips_s.values()), default=0.1)
    hl_t = float(np.linalg.norm(Ls['tip_far'] - Ls['wrist']))
    s0 = hl_t / hl_s
    measured = [np.asarray(t) for t in Ls['tips']]
    names = list(tips_s)
    R0 = rot_between(fore_s, fore_t)
    best = (math.inf, np.eye(3) @ R0, {})
    if measured and names:
        for step in range(36):
            R = axis_angle(fore_t, math.radians(10 * step)) @ R0
            mapped = {f: Ls['wrist'] + R @ (s0 * (tips_s[f] - wrist_s)) for f in names}
            k = min(len(measured), len(names))
            for perm in itertools.permutations(names, k):
                cost = sum(float(np.sum((mapped[f] - measured[i]) ** 2)) for i, f in enumerate(perm))
                if cost < best[0]:
                    best = (cost, R, {f: measured[i] for i, f in enumerate(perm)})
    _, R, match = best
    if match:
        s_h = float(np.median([np.linalg.norm(match[f] - Ls['wrist']) / np.linalg.norm(tips_s[f] - wrist_s)
                               for f in match]))
    else:
        s_h = s0
    if len(match) >= 2:
        A = [s_h * (tips_s[f] - wrist_s) for f in match] + [fore_s * hl_t]
        B = [match[f] - Ls['wrist'] for f in match] + [fore_t * hl_t]
        R = kabsch(A, B, [1.0] * len(match) + [0.5])
    return R, s_h, match, tips_s


def place(src, keep, L, C):
    """New head, frame rotation and length scale for every kept bone."""
    T = {}           # name -> (head_src, head_new, R, s)

    def put(name, head_new, R, s):
        T[name] = (src[name]['head'], np.asarray(head_new, float), R, float(s))

    def sim(a_s, b_s, a_t, b_t):
        R = rot_between(b_s - a_s, b_t - a_t)
        s = np.linalg.norm(b_t - a_t) / max(np.linalg.norm(b_s - a_s), 1e-9)
        return R, s, (lambda p: a_t + R @ (s * (p - a_s)))

    spine, neck = chain(src, 'spine'), chain(src, 'neck')
    floor_s = src['root']['head'][2] if 'root' in src else 0.0
    thigh_s = 0.5 * (src['thigh_l']['head'] + src['thigh_r']['head'])
    leg_scale = (C['pelvis_hip'][2] - C['floor']) / max(thigh_s[2] - floor_s, 1e-6)
    pelvis_t = C['pelvis_hip'] + np.array([0, 0, (src['pelvis']['head'][2] - thigh_s[2]) * leg_scale])
    top_s = src[neck[0]]['head'] if neck else src['head']['head']
    top_t = C['neck_base'] if neck else C['head']
    R, s, f = sim(src['pelvis']['head'], top_s, pelvis_t, top_t)
    put('pelvis', pelvis_t, R, s)
    for b in spine:
        put(b, f(src[b]['head']), R, s)
    if neck:
        put(neck[0], C['neck_base'], R, s)
        R2, s2, f2 = sim(src[neck[0]]['head'], src['head']['head'], C['neck_base'], C['head'])
        for b in neck[1:]:
            put(b, f2(src[b]['head']), R2, s2)
        put('head', C['head'], R2, s2)
    else:
        put('head', C['head'], R, s)
    if 'root' in src:
        # UE convention: the root is the actor origin, translation exactly 0 (the engine check refuses anything else);
        # the pelvis x/y measured from the slices sits a few millimetres off it
        put('root', np.array([0.0, 0.0, C['floor']]), np.eye(3), leg_scale)
    hands = {}
    for side in 'lr':
        Ls = L[side]
        put(f'upperarm_{side}', Ls['shoulder'], np.eye(3), 1.0)
        top_spine = spine[-1] if spine else 'pelvis'
        Rc, sc, fc = sim(src[top_spine]['head'], src[f'upperarm_{side}']['head'], T[top_spine][1], Ls['shoulder'])
        put(f'clavicle_{side}', fc(src[f'clavicle_{side}']['head']), Rc, sc)
        put(f'lowerarm_{side}', Ls['elbow'], np.eye(3), 1.0)
        R_h, s_h, match, tips_s = assign_hand(src, side, Ls)
        put(f'hand_{side}', Ls['wrist'], R_h, s_h)
        wrist_s = src[f'hand_{side}']['head']
        tips_t = {}
        for finger in FINGERS:
            bones = finger_bones(keep, finger, side)
            if not bones:
                continue
            R_f, s_f = np.eye(3), 1.0
            if finger in match:
                a = R_h @ (s_h * (tips_s[finger] - wrist_s))
                b = match[finger] - Ls['wrist']
                R_f, s_f = rot_between(a, b), np.linalg.norm(b) / max(np.linalg.norm(a), 1e-9)
            Rt, st = R_f @ R_h, s_h * s_f
            for b in bones:
                put(b, Ls['wrist'] + Rt @ (st * (src[b]['head'] - wrist_s)), Rt, st)
            if finger in tips_s:
                tips_t[finger] = Ls['wrist'] + Rt @ (st * (tips_s[finger] - wrist_s))
        hands[side] = {'match': sorted(match), 'tips': tips_t, 'scale': s_h}
        put(f'thigh_{side}', Ls['hip'], np.eye(3), 1.0)
        put(f'calf_{side}', Ls['knee'], np.eye(3), 1.0)
        if f'ball_{side}' in src:
            R_ft, s_ft, _ = sim(src[f'foot_{side}']['head'], src[f'ball_{side}']['head'], Ls['ankle'], Ls['ball'])
            put(f'foot_{side}', Ls['ankle'], R_ft, s_ft)
            put(f'ball_{side}', Ls['ball'], R_ft, s_ft)
        else:
            put(f'foot_{side}', Ls['ankle'], np.eye(3), 1.0)
    # frames of the limb and trunk bones: minimal rotation of their own segment
    seg = {'pelvis': spine[0] if spine else (neck[0] if neck else 'head')}
    trunk = spine + neck + ['head']
    for a, b in zip(trunk, trunk[1:]):
        seg[a] = b
    for side in 'lr':
        seg.update({f'clavicle_{side}': f'upperarm_{side}', f'upperarm_{side}': f'lowerarm_{side}',
                    f'lowerarm_{side}': f'hand_{side}', f'thigh_{side}': f'calf_{side}', f'calf_{side}': f'foot_{side}'})
    for a, b in seg.items():
        if a in T and b in T:
            hs, ht, _, _ = T[a]
            d_s, d_t = T[b][0] - hs, T[b][1] - ht
            R = rot_between(d_s, d_t)
            T[a] = (hs, ht, R, np.linalg.norm(d_t) / max(np.linalg.norm(d_s), 1e-9))
    for b in keep:   # everything else (twist, toes, extras) follows its nearest placed ancestor's segment similarity
        if b in T:
            continue
        a = src[b]['parent']
        while a is not None and a not in T:
            a = src[a]['parent']
        if a is None:
            put(b, src[b]['head'], np.eye(3), 1.0)
            continue
        hs, ht, Ra, sa = T[a]
        put(b, ht + Ra @ (sa * (src[b]['head'] - hs)), Ra, sa)
    return T, hands, seg


def build_armature(name, src, keep, parents, T, min_len):
    data = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    for b in keep:
        hs, ht, R, s = T[b]
        vec = src[b]['tail'] - hs
        length = max(np.linalg.norm(vec) * s, min_len)
        eb = data.edit_bones.new(b)
        eb.head = Vector(ht)
        eb.tail = Vector(ht + unit(R @ vec) * length)
        eb.align_roll(Vector(R @ src[b]['z']))
        eb.use_deform = src[b]['deform']
    for b in keep:
        if parents[b]:
            data.edit_bones[b].parent = data.edit_bones[parents[b]]
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


# ---------------------------------------------------------------- weights
def heat_segments(T, keep, seg, hands, L, C, src):
    """(start, end) of every main-chain bone along its limb segment, for bone heat and the distance fallback."""
    head = {b: T[b][1] for b in T}
    out = {}
    for b in keep:
        if not src[b]['deform'] or b == 'root' or TWIST.search(b) or TOE.match(b) or not PRIMARY.match(b):
            continue
        side = side_of(b)
        end = None
        if b in seg and seg[b] in head:
            end = head[seg[b]]
        elif b == 'head':
            end = C['crown'] - 0.1 * (C['crown'] - head['head'])
        elif b.startswith('hand_'):
            firsts = [head[n] for n in head if re.fullmatch(rf'(index|middle|ring|pinky)_01_{side}', n)]
            end = head[b] + 0.5 * (np.mean(firsts, 0) - head[b]) if firsts else head[b] + 0.3 * (L[side]['tip_far'] - head[b])
        elif b.startswith('foot_') and f'ball_{side}' in head:
            end = head[f'ball_{side}']
        elif b.startswith('ball_'):
            toe = np.array([L[side]['toe'][0], L[side]['toe'][1], head[b][2]])
            end = head[b] + 0.85 * (toe - head[b])
        else:
            finger = b.split('_')[0]
            if finger in FINGERS:
                if '_metacarpal_' in b:
                    nxt = f'{finger}_01_{side}'
                else:
                    num = int(re.search(r'_0(\d)_', b).group(1))
                    nxt = f'{finger}_0{num + 1}_{side}'
                end = head.get(nxt)
                if end is None:
                    end = hands[side]['tips'].get(finger)
        if end is None:
            hs, ht, R, s = T[b]
            end = ht + R @ ((src[b]['tail'] - hs) * s)
        start = head[b]
        if b == 'pelvis':
            start = np.array([head[b][0], head[b][1], C['z_crotch']])
        if np.linalg.norm(end - start) < 0.004 * C['height']:
            end = start + unit(end - start if np.linalg.norm(end - start) > 0 else [0, 0, 1]) * 0.004 * C['height']
        out[b] = (start, end)
    return out


def heat_armature(segments, parents):
    data = bpy.data.armatures.new('HeatSegments')
    ob = bpy.data.objects.new('HeatSegments', data)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    for b, (h, t) in segments.items():
        eb = data.edit_bones.new(b)
        eb.head, eb.tail = Vector(h), Vector(t)
        eb.use_deform = True
    for b in segments:
        p = parents.get(b)
        while p is not None and p not in segments:
            p = parents.get(p)
        if p:
            data.edit_bones[b].parent = data.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def read_weights(ob, names):
    col = {n: i for i, n in enumerate(names)}
    gmap = {g.index: col.get(g.name) for g in ob.vertex_groups}
    W = np.zeros((len(ob.data.vertices), len(names)), np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            c = gmap.get(g.group)
            if c is not None:
                W[v.index, c] = g.weight
    return W


def bone_heat(ob, arm, names):
    ob.vertex_groups.clear()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    W = read_weights(ob, names)
    for mod in list(ob.modifiers):
        if mod.type == 'ARMATURE':
            ob.modifiers.remove(mod)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    ob.vertex_groups.clear()
    return W


def proxy_heat(ob, arm, names, voxel):
    tmp = ob.copy()
    tmp.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(tmp)
    mod = tmp.modifiers.new('voxel', 'REMESH')
    mod.mode = 'VOXEL'
    mod.voxel_size = voxel
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    if len(me.vertices) == 0:
        return None, 0
    proxy = bpy.data.objects.new('HeatProxy', me)
    bpy.context.scene.collection.objects.link(proxy)
    Wp = bone_heat(proxy, arm, names)
    Pv = np.array([v.co[:] for v in me.vertices])
    count = len(Pv)
    bpy.data.objects.remove(proxy, do_unlink=True)
    weighted = np.nonzero(Wp.sum(1) > 0)[0]
    if len(weighted) == 0:
        return None, count
    kd = KDTree(len(weighted))
    for i, j in enumerate(weighted):
        kd.insert(Pv[j], i)
    kd.balance()
    V = np.array([v.co[:] for v in ob.data.vertices])
    W = np.zeros((len(V), len(names)), np.float32)
    for i, co in enumerate(V):
        hits = kd.find_n(co, 4)
        w = np.array([1.0 / (d + 1e-6) ** 2 for _, _, d in hits])
        W[i] = (w[:, None] * Wp[weighted[[h[1] for h in hits]]]).sum(0) / w.sum()
    return W, count


def distance_weights(V, segments, names):
    D = np.zeros((len(V), len(names)))
    for j, n in enumerate(names):
        a, b = segments[n]
        ab = b - a
        t = np.clip(((V - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        D[:, j] = np.linalg.norm(V - (a + t[:, None] * ab), axis=1)
    W = 1.0 / (D + 1e-4) ** 4
    return (W / W.sum(1, keepdims=True)).astype(np.float32)


def fill_and_limit(V, W, influences, min_weight=1e-4):
    weighted = W.sum(1) > 1e-6
    filled = int((~weighted).sum())
    if filled and weighted.any():
        idx = np.nonzero(weighted)[0]
        kd = KDTree(len(idx))
        for i, j in enumerate(idx):
            kd.insert(V[j], i)
        kd.balance()
        for i in np.nonzero(~weighted)[0]:
            W[i] = W[idx[kd.find(V[i])[1]]]
    order = np.argsort(-W, axis=1)[:, :influences]
    keep = np.zeros(W.shape, bool)
    np.put_along_axis(keep, order, True, axis=1)
    W = np.where(keep & (W > min_weight), W, 0).astype(np.float32)
    s = W.sum(1)
    W[s > 0] /= s[s > 0, None]
    return W, filled


def face_arrays(me):
    """Per face: its vertices, its part region (FACE int `part_id`, else the connected piece) and its material id
    (FACE int `id_layer`, None when the mesh has none)."""
    n = len(me.polygons)
    loops = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', loops)
    start, total = np.empty(n, np.int64), np.empty(n, np.int64)
    me.polygons.foreach_get('loop_start', start)
    me.polygons.foreach_get('loop_total', total)
    verts = [loops[s:s + t] for s, t in zip(start, total)]

    def face_int(name):
        a = me.attributes.get(name)
        if a is None or a.domain != 'FACE' or a.data_type != 'INT':
            return None
        out = np.empty(n, np.int64)
        a.data.foreach_get('value', out)
        return out
    region = face_int('part_id')
    if region is None:                             # connected pieces: union of the vertices of every face
        root = np.arange(len(me.vertices))

        def find(x):
            while root[x] != x:
                root[x] = root[root[x]]
                x = root[x]
            return x
        for vs in verts:
            r0 = find(vs[0])
            for v in vs[1:]:
                rv = find(v)
                if rv != r0:
                    root[rv] = r0
        region = np.array([find(vs[0]) for vs in verts])
    return verts, region, face_int('id_layer')


def write_weights(ob, W, names):
    ob.vertex_groups.clear()
    groups = [ob.vertex_groups.new(name=n) for n in names]
    rows, cols = np.nonzero(W > 0)
    for i, j in zip(rows.tolist(), cols.tolist()):
        groups[j].add([i], float(W[i, j]), 'REPLACE')


def weight_symmetry(V, W, names, xc, H):
    col = {n: i for i, n in enumerate(names)}
    swap = [col.get(mirror_name(n), i) for i, n in enumerate(names)]
    kd = KDTree(len(V))
    for i, co in enumerate(V):
        kd.insert(co, i)
    kd.balance()
    left = np.nonzero(V[:, 0] - xc > 0.01 * H)[0]
    diffs, matched = [], 0
    for i in left:
        target = (2 * xc - V[i, 0], V[i, 1], V[i, 2])
        hits = kd.find_n(target, 4)
        if not hits or hits[0][2] > 0.01 * H:
            continue
        matched += 1
        w = np.array([1.0 / (d + 1e-6) for _, _, d in hits])
        wm = (w[:, None] * W[[h[1] for h in hits]]).sum(0) / w.sum()
        diffs.append(0.5 * float(np.abs(W[i] - wm[swap]).sum()))
    if not diffs:
        return {'matched_fraction': 0.0}
    d = np.array(diffs)
    return {'matched_fraction': round(matched / max(len(left), 1), 3), 'mean': round(float(d.mean()), 4),
            'p95': round(float(np.percentile(d, 95)), 4), 'max': round(float(d.max()), 4)}


# ---------------------------------------------------------------- ROM
def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def turn(arm, name, R3):
    """Rotate a pose bone about its head by an armature-space rotation."""
    if name not in arm.pose.bones:
        return
    pb = arm.pose.bones[name]
    M = pb.matrix.copy()
    h = M.translation.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix(R3.tolist()).to_4x4() @ Matrix.Translation(-h) @ M
    bpy.context.view_layer.update()


def aim(arm, name, child, direction):
    if name not in arm.pose.bones or child not in arm.pose.bones:
        return
    cur = np.array(arm.pose.bones[child].head) - np.array(arm.pose.bones[name].head)
    turn(arm, name, rot_between(cur, direction))


def palm_side(arm, side, finger):
    """Unit vector toward which the finger curls (its rest bend; else toward the body midline)."""
    ph = [f'{finger}_0{i}_{side}' for i in (1, 2, 3)]
    if not all(p in arm.data.bones for p in ph):
        return None
    p = [np.array(arm.pose.bones[n].head) for n in ph]
    d1 = unit(p[1] - p[0])
    bend = (p[2] - p[1]) - ((p[2] - p[1]) @ d1) * d1
    if np.linalg.norm(bend) > 0.08 * np.linalg.norm(p[2] - p[1]):
        return unit(bend)
    return None


def apply_pose(arm, pose, rest_feet):
    reset_pose(arm)
    if pose == 'arms_up':
        for side, s in SIDES.items():
            aim(arm, f'upperarm_{side}', f'lowerarm_{side}', [s * 0.3, 0, 0.95])
    elif pose == 'arms_forward':
        for side, s in SIDES.items():
            aim(arm, f'upperarm_{side}', f'lowerarm_{side}', [s * 0.15, -0.99, 0])
    elif pose == 'squat':
        for side, s in SIDES.items():
            aim(arm, f'thigh_{side}', f'calf_{side}', [s * 0.15, -0.95, -0.3])
            aim(arm, f'calf_{side}', f'foot_{side}', [0, 0.3, -0.95])
            foot = arm.pose.bones.get(f'foot_{side}')
            if foot:
                rest = arm.data.bones[foot.name].matrix_local
                foot.matrix = Matrix.Translation(foot.matrix.translation) @ rest.to_3x3().to_4x4()
                bpy.context.view_layer.update()
        now = np.mean([np.array(arm.pose.bones[f'foot_{s}'].head) for s in 'lr'], 0)
        shift = rest_feet - now
        pelvis = arm.pose.bones['pelvis']
        pelvis.matrix = Matrix.Translation(Vector(shift)) @ pelvis.matrix
        bpy.context.view_layer.update()
    elif pose == 'twist':
        for b in sorted(b.name for b in arm.pose.bones if re.fullmatch(r'spine_0\d', b.name)):
            turn(arm, b, axis_angle([0, 0, 1], math.radians(12)))
    elif pose == 'head_turn':
        for b, deg in (('neck_01', 15), ('neck_02', 15), ('head', 30)):
            turn(arm, b, axis_angle([0, 0, 1], math.radians(deg)))
    elif pose == 'fist':
        for side in 'lr':
            fallback = None
            for finger in ('middle', 'index', 'ring', 'pinky'):
                fallback = fallback if fallback is not None else palm_side(arm, side, finger)
            if fallback is None:
                fallback = np.array([-SIDES[side], 0, 0])
            for finger in FINGERS:
                angles = (20, 40, 50) if finger == 'thumb' else (70, 90, 60)
                ps = palm_side(arm, side, finger)
                ps = fallback if ps is None else ps
                axes = {}                              # curl axes measured at rest, then carried by the curl so far
                for i in (1, 2, 3):
                    name, nxt = f'{finger}_0{i}_{side}', f'{finger}_0{i + 1}_{side}'
                    if name in arm.pose.bones:
                        pb = arm.pose.bones[name]
                        d = (np.array(arm.pose.bones[nxt].head) - np.array(pb.head)) if nxt in arm.pose.bones \
                            else np.array(pb.tail) - np.array(pb.head)
                        axes[i] = np.cross(unit(d), ps)
                R_acc = np.eye(3)
                for i, deg in zip((1, 2, 3), angles):
                    if i in axes and np.linalg.norm(axes[i]) > 1e-6:
                        R = axis_angle(R_acc @ axes[i], math.radians(deg))
                        turn(arm, f'{finger}_0{i}_{side}', R)
                        R_acc = R @ R_acc


def evaluated_coords(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)


def setup_render(res):
    sc = bpy.context.scene
    for engine in ('BLENDER_WORKBENCH', 'BLENDER_WORKBENCH_NEXT'):
        try:
            sc.render.engine = engine
            break
        except TypeError:
            continue
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.color_type = 'SINGLE'
    sc.display.shading.single_color = (0.72, 0.70, 0.66)
    sc.display.shading.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.image_settings.file_format = 'PNG'
    if sc.world is None:
        sc.world = bpy.data.worlds.new('World')
    sc.world.color = (0.18, 0.18, 0.2)
    cam = bpy.data.objects.new('RomCam', bpy.data.cameras.new('RomCam'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    sc.camera = cam
    return cam


def render_views(cam, co, path_stem):
    lo, hi = co.min(0), co.max(0)
    centre = 0.5 * (lo + hi)
    out = {}
    for view in VIEWS:
        if view == 'front':
            cam.location = (centre[0], lo[1] - 10, centre[2])
            cam.rotation_euler = (math.pi / 2, 0, 0)
            extent = max(hi[0] - lo[0], hi[2] - lo[2])
        else:
            cam.location = (hi[0] + 10, centre[1], centre[2])
            cam.rotation_euler = (math.pi / 2, 0, math.pi / 2)
            extent = max(hi[1] - lo[1], hi[2] - lo[2])
        cam.data.ortho_scale = 1.1 * extent
        cam.data.clip_end = 100
        path = f'{path_stem}-{view}.png'
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        out[view] = path
    return out


# ---------------------------------------------------------------- main
def r3(v):
    return [round(float(x), 4) for x in v]


def run(a):
    started = time.time()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    mesh, notes = load_mesh(a.mesh, a.object)
    src, order = load_skeleton(a.skeleton, a.armature)
    V, T3, E = mesh_arrays(mesh)
    if len(V) < 50:
        raise BadInput('mesh too small')
    ext = V.max(0) - V.min(0)
    if ext[2] < max(ext[0], ext[1]) * 0.8:
        raise BadInput(f'the mesh is not standing Z-up (extent {r3(ext)})')
    P0 = sample_surface(V, T3, a.samples)
    translation = np.zeros(3)
    if a.ground:
        z0 = P0[:, 2].min()
        H0 = P0[:, 2].max() - z0
        feet = P0[P0[:, 2] < z0 + 0.03 * H0]
        translation = -np.array([feet[:, 0].mean(), feet[:, 1].mean(), z0])
        mesh.data.transform(Matrix.Translation(Vector(translation)))
        V, P0 = V + translation, P0 + translation
    xc = 0.5 * (P0[:, 0].min() + P0[:, 0].max())
    seg_len = lambda a_, b_: float(np.linalg.norm(src[a_]['head'] - src[b_]['head']))  # noqa: E731
    up, fore = seg_len('upperarm_l', 'lowerarm_l'), seg_len('lowerarm_l', 'hand_l')
    thigh, calf = seg_len('thigh_l', 'calf_l'), seg_len('calf_l', 'foot_l')
    tip = src_tip(src, 'middle', 'l')
    hand_len = float(np.linalg.norm(tip - src['hand_l']['head'])) if tip is not None else 0.35 * fore
    floor_s = src['root']['head'][2] if 'root' in src else 0.0
    ratios = {'elbow': up / (up + fore), 'knee': thigh / (thigh + calf),
              'wrist_of_tip': (up + fore) / (up + fore + hand_len),
              'ball_height': ((src['ball_l']['head'][2] - floor_s) / max(src['foot_l']['head'][2] - floor_s, 1e-6))
              if 'ball_l' in src else 0.15}
    L, C, mnotes = measure(V, E, P0, ratios, xc)
    notes += mnotes
    raw_tips = {s: L[s]['tip_count'] for s in 'lr'}
    if a.symmetric:
        symmetrize(L, xc)
        for s, o in (('l', 'r'), ('r', 'l')):
            if not L[s]['tips'] and L[o]['tips']:
                L[s]['tips'] = [np.array([2 * xc - p[0], p[1], p[2]]) for p in L[o]['tips']]
    keep, parents = select_bones(src, order, a.bones)
    T, hands, seg = place(src, keep, L, C)
    if a.symmetric:                                   # finger heads: average each side with the mirrored other side
        for b in keep:
            if side_of(b) == 'l' and mirror_name(b) in T and b.split('_')[0] in FINGERS:
                hs, ht, R, s = T[b]
                hs2, ht2, R2, s2 = T[mirror_name(b)]
                avg = 0.5 * (ht + np.array([2 * xc - ht2[0], ht2[1], ht2[2]]))
                T[b] = (hs, avg, R, s)
                T[mirror_name(b)] = (hs2, np.array([2 * xc - avg[0], avg[1], avg[2]]), R2, s2)
    H = C['height']
    arm = build_armature(a.armature, src, keep, parents, T, 1e-4)
    segments = heat_segments(T, keep, seg, hands, L, C, src)
    names = list(segments)
    method_log = []

    def score(W):
        return int((W.sum(1) <= 1e-6).sum()), [n for j, n in enumerate(names) if W[:, j].max() < 0.01]

    def bad(W):
        un, missing = score(W)
        return un > 0.01 * len(V) or bool(missing)

    W, method = None, None
    voxel = a.voxel or H / 200
    if a.method == 'heat' or (a.method == 'auto' and len(V) <= a.max_heat_vertices):
        heat = heat_armature(segments, parents)
        W, method = bone_heat(mesh, heat, names), 'heat'
        bpy.data.objects.remove(heat, do_unlink=True)
        un, missing = score(W)
        method_log.append({'method': 'heat', 'unweighted': un, 'bones_without_weight': missing})
    if a.method == 'proxy' or (a.method == 'auto' and (W is None or bad(W))):
        heat = heat_armature(segments, parents)
        Wp, pcount = proxy_heat(mesh, heat, names, voxel)
        bpy.data.objects.remove(heat, do_unlink=True)
        entry = {'method': 'proxy_heat', 'voxel_m': round(voxel, 5), 'proxy_vertices': pcount}
        if Wp is not None:
            un, missing = score(Wp)
            entry.update({'unweighted': un, 'bones_without_weight': missing})
            if W is None or (len(missing), un) < (len(score(W)[1]), score(W)[0]):
                W, method = Wp, 'proxy_heat'
        method_log.append(entry)
    if a.method == 'distance' or W is None:
        W, method = distance_weights(V, segments, names), 'distance'
        method_log.append({'method': 'distance', 'unweighted': 0, 'bones_without_weight': score(W)[1]})
    heat_unweighted = score(W)[0]
    # below the elbows the arms hang clear of the body (A-pose): arm-chain weight belongs only to the arm's own slice
    # components; bone heat gives a skirt or tasset beside a hand held close to the hips to the nearest finger segment,
    # and the plate then follows the arm. Those vertices take their nearest body-weighted neighbour instead.
    arm_cols = [j for j, n in enumerate(names) if re.match(r'(upperarm|lowerarm|hand|thumb|index|middle|ring|pinky)_', n)]
    on_arm = np.zeros(len(P0), bool)
    for s in 'lr':
        on_arm[L[s]['arm_samples']] = True
    kd = KDTree(len(P0))
    for i, p in enumerate(P0):
        kd.insert(p, i)
    kd.balance()
    z_elbow = min(L[s]['elbow'][2] for s in 'lr')
    body = np.array([V[i, 2] < z_elbow and not on_arm[kd.find(V[i])[1]] for i in range(len(V))])
    stripped = int((W[np.ix_(body, arm_cols)] > 0).any(1).sum())
    W[np.ix_(body, arm_cols)] = 0.0
    if stripped:
        notes.append(f'{stripped} body vertices below the elbows lost their arm-chain weight')
    W, filled = fill_and_limit(V, W, a.influences)
    caps = []
    if a.rigid_ids:                                   # rigid plates over a joint move as one solid (rigid_plates.py)
        fverts, fregion, fmaterial = face_arrays(mesh.data)
        if fmaterial is None:
            notes.append('--rigid-ids given but the mesh has no FACE id_layer: joint caps not bound')
        else:
            W, caps = joint_caps(W, names, parents, fregion, fmaterial, fverts, a.rigid_ids, V)
            W, _ = fill_and_limit(V, W, a.influences)    # the blend band can add the plate's bone as one more influence
    write_weights(mesh, W, names)
    mesh.parent = arm
    mesh.matrix_parent_inverse = Matrix.Identity(4)
    mod = mesh.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    mod.use_vertex_groups = True
    rig_path = out / 'rig.blend'

    unweighted = int((W.sum(1) <= 1e-6).sum())
    max_inf = int((W > 0).sum(1).max())
    per_bone = {n: {'max': round(float(W[:, j].max()), 4), 'vertices': int((W[:, j] > 0).sum())}
                for j, n in enumerate(names)}
    missing = [n for n in names if per_bone[n]['max'] < 0.01]
    sym = weight_symmetry(V, W, names, xc, H)
    checks = {
        'all_vertices_weighted': {'unweighted': unweighted, 'status': 'pass' if unweighted == 0 else 'fail'},
        'main_chain_weighted': {'bones': len(names), 'without_weight': missing, 'status': 'fail' if missing else 'pass'},
        'max_influences': {'max': max_inf, 'limit': a.influences, 'status': 'pass' if max_inf <= a.influences else 'fail'},
        'finger_tips': {'expected': a.fingers, 'measured': raw_tips,
                        'status': 'pass' if all(v == a.fingers for v in raw_tips.values()) else 'fail'},
    }
    if sym.get('matched_fraction', 0) >= 0.5:
        ok = sym['p95'] <= a.symmetry_tolerance
        checks['symmetric_weights'] = {**sym, 'tolerance_p95': a.symmetry_tolerance, 'status': 'pass' if ok else 'fail'}
    else:
        checks['symmetric_weights'] = {**sym, 'status': 'not_measured',
                                       'note': 'the mesh is not mirror-symmetric enough to compare'}

    rom = {}
    if not a.no_render:
        rom_dir = out / 'rom'
        rom_dir.mkdir(exist_ok=True)
        cam = setup_render(a.resolution)
        rest_co = evaluated_coords(mesh)
        rest_feet = np.mean([np.array(arm.data.bones[f'foot_{s}'].head_local) for s in 'lr'], 0)
        for pose in POSES:
            apply_pose(arm, pose, rest_feet)
            co = evaluated_coords(mesh)
            views = render_views(cam, co, str(rom_dir / pose))
            rom[pose] = {**views, 'max_displacement_m': round(float(np.linalg.norm(co - rest_co, axis=1).max()), 4)}
        reset_pose(arm)
        bpy.data.objects.remove(cam, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(rig_path))

    status = 'fail' if any(c['status'] == 'fail' for c in checks.values()) else 'pass'
    lm = {s: {k: r3(v) for k, v in L[s].items() if k in ('shoulder', 'elbow', 'wrist', 'tip_far', 'hip', 'knee',
                                                           'ankle', 'ball', 'toe', 'heel')} for s in 'lr'}
    for s in 'lr':
        lm[s]['finger_tips'] = {f: r3(p) for f, p in hands[s]['tips'].items()}
        lm[s]['fingers_matched'] = hands[s]['match']
        lm[s]['z_armpit'] = round(L[s]['z_armpit'], 4)
    lm['centre'] = {k: (r3(v) if isinstance(v, np.ndarray) else round(float(v), 4)) for k, v in C.items()}
    report = {
        'tool': 'auto_rig_humanoid_blender', 'status': status, 'mesh': str(a.mesh), 'object': mesh.name,
        'skeleton': str(a.skeleton), 'armature': a.armature, 'bones_mode': a.bones,
        'vertices': len(V), 'triangles': len(T3), 'height_m': round(H, 4), 'ground_translation_m': r3(translation),
        'bone_count': len(keep), 'bones_weighted': names, 'landmarks': lm,
        'weights': {'method': method, 'attempts': method_log, 'unweighted_before_fill': heat_unweighted,
                    'filled_from_neighbour': filled, 'unweighted_vertices': unweighted, 'max_influences': max_inf,
                    'rigid_ids': a.rigid_ids, 'joint_caps': caps,
                    'influence_limit': a.influences, 'per_bone': per_bone},
        'checks': checks, 'rom': rom, 'rig': str(rig_path), 'notes': notes,
        'limits': ['Facial bones are not placed by landmarks (mode all: they follow the head rigidly)',
                   'Twist and toe bones are placed but carry no weights',
                   'Landmarks assume Z up, facing -Y, A-pose with the hands clear of the thighs',
                   'Elbow and knee come from the skeleton ratios between measured shoulder/wrist and hip/ankle',
                   'Clay renders and numeric checks are evidence, not visual acceptance'],
        'seconds': round(time.time() - started, 1),
    }
    (out / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('AUTO_RIG_REPORT ' + json.dumps({k: report[k] for k in ('status', 'checks', 'bone_count', 'rig', 'seconds')}))
    return 0 if status == 'pass' else 1


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--mesh', required=True)
    p.add_argument('--object')
    p.add_argument('--skeleton', required=True)
    p.add_argument('--armature', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--bones', choices=('main', 'ue', 'all'), default='ue')
    p.add_argument('--influences', type=int, default=4)
    p.add_argument('--fingers', type=int, default=5, help='finger tips expected per hand (stylized counts declared)')
    p.add_argument('--method', choices=('auto', 'heat', 'proxy', 'distance'), default='auto')
    p.add_argument('--voxel', type=float, help='proxy voxel size in metres (default height / 200)')
    p.add_argument('--max-heat-vertices', type=int, default=150000, help='denser meshes go straight to the proxy')
    p.add_argument('--samples', type=int, default=250000)
    p.add_argument('--symmetry-tolerance', type=float, default=0.15)
    p.add_argument('--no-symmetric', dest='symmetric', action='store_false')
    p.add_argument('--ground', action='store_true', help='move the mesh copy so the feet centre sits at the origin')
    p.add_argument('--no-render', action='store_true')
    p.add_argument('--resolution', type=int, default=640)
    p.add_argument('--rigid-ids', type=lambda t: [int(x) for x in t.split(',') if x.strip()], default=[],
                   help='FACE id_layer values of rigid materials (metal, gem): a plate of them over a joint is bound '
                        'to the parent bone of that joint (rigid_plates.py)')
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    args = parse(argv)
    try:
        code = run(args)
    except BadInput as exc:
        print('AUTO_RIG_ERROR ' + str(exc))
        Path(args.out).mkdir(parents=True, exist_ok=True)
        (Path(args.out) / 'rig-report.json').write_text(json.dumps({'status': 'error', 'error': str(exc)}, indent=1))
        code = 2
    sys.stdout.flush()
    sys.exit(code)


if __name__ == '__main__':
    main()
