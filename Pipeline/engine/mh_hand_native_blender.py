"""Inside Blender (headless): the MetaHuman-native hand step of the low_uv tool (mh_conform_low.py --base), the route of
Epic's "From Template" conform (export the MetaHuman, edit it in a DCC, conform the MetaHuman back to it), with the DCC
edit automated.

  blender -b DONOR.blend --python mh_hand_native_blender.py -- template --base BASE.blend --high HIGH.blend --pose WRIST.json
          --out-blend T.blend --out-fbx T.fbx --report T.json
  blender -b LOW.blend --python mh_hand_native_blender.py -- adopt --donor DONOR.blend --conformed-fbx BODY.fbx
          --template-report T.json --output LOW.blend --pose-out BAKE_POSE.json --report ADOPT.json
  blender -b POSED.blend --python mh_hand_native_blender.py -- closes --high HIGH.blend --out-dir REVIEW

template, on the base's MetaHuman donor (the full body the visible base was cut from; the donor -> base similarity
fitted on the base Body by corner UVs must hold within SIMILARITY_MAX_MM):
  1. the wrist takes the fitted pose (hand_l/hand_r of WRIST.json); each high finger gets its fingertip (geodesic peak
     from the forearm end on a decimated copy) and its PIP/DIP joints (own-section centroids at the MetaHuman phalanx
     proportions between the posed MCP and the tip);
  2. each phalanx is stretched along its own axis (rest-long) and aimed at the high's joints; the donor's own weights
     carry the vertices, so every finger vertex stays on its own finger: correspondence by the skeleton, never by
     nearest surface (the wrap collapsed the fingers at a 22-33 mm residual);
  3. the remaining offset to the high is a membrane-smooth field (nearest point within a shrinking reach, agreeing
     normals, a phalanx vertex past its MCP searching only its own high finger), faded from 0.38 H to 0.49 H past the
     wrist (H wrist to the middle fingertip; the contract's cuff and hidden cut);
  4. a second pass re-derives the MCP/PIP/DIP joints from the fitted surface (each joint keeps its rest offset from its
     own cross-section ring) and the metacarpals carry the MCP move, so the finger webs do not fold;
  5. crossings left in the rest template are untangled (the crossing vertices and a growing ring take the harmonic
     fill of their neighbours' displacement); one stiff reprojection is kept only if it crosses nowhere.
  The template keeps the donor's topology, vertex order and UVs in the A pose; the FBX is in centimetres for Unreal.
  The report carries the aim rotation of every hand bone (rest -> posed, donor frame): the bake pose by construction.
adopt, on the low (the visible base after adoptbase): the Body takes the conformed body's shape by corner UVs, the hand
  subtrees take the conformed bone matrices and the Body the conformed weights, all through the donor -> base
  similarity; Head, Eyes and Teeth are untouched. The aim rotations become the bake pose JSON (local Euler XYZ).
closes: bilateral hand closes of the posed low over the high hands (dorsal, palmar, front) and the low alone, for the
  low review (a defect hidden at whole-body framing).
"""
import argparse
import heapq
import itertools
import json
import math
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mh_hand_math import membrane, owns, rmin, similarity, stretch  # noqa: E402

FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky')
NORMAL_DOT = 0.5
REACHES, STIFFNESS = (0.025, 0.015, 0.010, 0.008), (1.0, 0.5, 0.3, 0.3)   # stiff enough for the form; the bake carries the veins
SIMILARITY_MAX_MM = 0.5
CUFF, CUT = 0.38, 0.49


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    t = sub.add_parser('template')
    t.add_argument('--base', required=True)
    t.add_argument('--high', required=True)
    t.add_argument('--pose', required=True)
    t.add_argument('--out-blend', required=True)
    t.add_argument('--out-fbx', required=True)
    t.add_argument('--report', required=True)
    d = sub.add_parser('adopt')
    d.add_argument('--donor', required=True)
    d.add_argument('--conformed-fbx', required=True)
    d.add_argument('--template-report', required=True)
    d.add_argument('--output', required=True)
    d.add_argument('--pose-out', required=True)
    d.add_argument('--report', required=True)
    b = sub.add_parser('bakepose')
    b.add_argument('--template-report', required=True)
    b.add_argument('--pose-out', required=True)
    c = sub.add_parser('closes')
    c.add_argument('--high', required=True)
    c.add_argument('--out-dir', required=True)
    return parser.parse_args(argv)


def corner_map_uv(base, probe, tolerance=1e-4):
    """Vertex of `probe` for every vertex of `base` by the MetaHuman corner UVs (low_uv_blender.py adoptbase): None
    unless every base corner matches and no base vertex maps to twins at different positions."""
    from mathutils.kdtree import KDTree
    puv, buv = probe.data.uv_layers.active.data, base.data.uv_layers.active.data
    tree = KDTree(len(probe.data.loops))
    for loop in probe.data.loops:
        uv = puv[loop.index].uv
        tree.insert((uv.x, uv.y, 0.0), loop.index)
    tree.balance()
    out, unmatched, conflicts = [None] * len(base.data.vertices), 0, 0
    for loop in base.data.loops:
        uv = buv[loop.index].uv
        _, index, distance = tree.find((uv.x, uv.y, 0.0))
        if distance > tolerance:
            unmatched += 1
            continue
        q, b = probe.data.loops[index].vertex_index, loop.vertex_index
        if out[b] is None:
            out[b] = q
        elif (probe.data.vertices[out[b]].co - probe.data.vertices[q].co).length > 1e-5:
            conflicts += 1
    record = {'corners': len(base.data.loops), 'unmatched': unmatched, 'conflicts': conflicts, 'unmapped_vertices': sum(v is None for v in out)}
    return (out if not unmatched and not conflicts and all(v is not None for v in out) else None), record


def world_points(ob):
    m = np.array(ob.matrix_world)
    return np.array([v.co for v in ob.data.vertices]) @ m[:3, :3].T + m[:3, 3]


def donor_to_base(donor_body, base_path):
    """The donor -> base similarity on the base Body's vertices by corner UVs, with its residual."""
    with bpy.data.libraries.load(str(base_path)) as (src, dst):
        dst.objects = ['Body']
    base_body = dst.objects[0]
    cmap, record = corner_map_uv(base_body, donor_body)
    if cmap is None:
        raise SystemExit(f'NATIVEHANDS FAIL the donor does not match the base Body by corner UVs: {record}')
    bw, dw = world_points(base_body), world_points(donor_body)
    scale, rot, trans = similarity(dw[cmap], bw)
    resid = np.linalg.norm(scale * dw[cmap] @ rot.T + trans - bw, axis=1) * 1000
    bpy.data.objects.remove(base_body)
    rec = {'scale': round(float(scale), 6), 'residual_mm_p50_max': [round(float(np.median(resid)), 4), round(float(resid.max()), 4)], 'corners': record}
    if resid.max() > SIMILARITY_MAX_MM:
        raise SystemExit(f'NATIVEHANDS FAIL the donor is not the base\'s donor (similarity residual {rec["residual_mm_p50_max"]} mm > {SIMILARITY_MAX_MM})')
    return scale, rot, trans, rec


def template(a):
    report = {}
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    body = bpy.data.objects['Body']
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    AW = np.array(arm.matrix_world)
    scale, rot, trans, report['similarity'] = donor_to_base(body, a.base)
    with bpy.data.libraries.load(a.high) as (src, dst):
        dst.objects = ['High_hand_left', 'High_hand_right']
    highs = {}
    for s, ob in zip('lr', dst.objects):
        hv = ((world_points(ob) - trans) @ rot) / scale                     # into the donor frame
        highs[s] = {'v': hv, 'p': [list(p.vertices) for p in ob.data.polygons]}
        bpy.data.objects.remove(ob)

    pose = json.loads(Path(a.pose).read_text(encoding='utf8'))['bones']
    for s in 'lr':
        arm.pose.bones[f'hand_{s}'].rotation_euler = Euler([math.radians(x) for x in pose[f'hand_{s}']['euler_xyz_deg']], 'XYZ')
    bpy.context.view_layer.update()
    rest = {b.name: AW @ np.array(b.matrix_local) for b in arm.data.bones}
    posed = {b.name: AW @ np.array(arm.pose.bones[b.name].matrix) for b in arm.data.bones}

    def head(M):
        return M[:3, 3]

    BW = np.array(body.matrix_world)
    v0w = world_points(body)
    n = len(v0w)
    gname = {g.index: g.name for g in body.vertex_groups}
    dominant = [gname[max(v.groups, key=lambda g: g.weight).group] if len(v.groups) else '' for v in body.data.vertices]

    def decimated(s, faces=6000):
        h = highs[s]
        mesh = bpy.data.meshes.new('dec'); mesh.from_pydata([Vector(p) for p in h['v']], [], h['p'])
        ob = bpy.data.objects.new('dec_' + s, mesh); bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new('d', 'DECIMATE'); m.ratio = min(1.0, faces / max(1, len(mesh.polygons)))
        for o in bpy.context.selected_objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier='d')
        p = np.array([v.co for v in ob.data.vertices]); edges = [tuple(e.vertices) for e in ob.data.edges]
        bpy.data.objects.remove(ob)
        return p, edges

    def fingertips(s):
        """The five fingertips: local maxima (6 edge rings) of the geodesic distance from the forearm end, the five
        farthest kept at least 12 mm apart."""
        p, edges = decimated(s)
        axis = head(posed[f'hand_{s}']) - head(posed[f'lowerarm_{s}']); axis /= np.linalg.norm(axis)
        along = p @ axis
        adj = [[] for _ in range(len(p))]
        for i, j in edges:
            d = float(np.linalg.norm(p[i] - p[j])); adj[i].append((j, d)); adj[j].append((i, d))
        dist = np.full(len(p), np.inf)
        heap = [(0.0, int(i)) for i in np.flatnonzero(along <= np.percentile(along, 2))]
        for _, i in heap:
            dist[i] = 0.0
        heapq.heapify(heap)
        while heap:
            d, i = heapq.heappop(heap)
            if d > dist[i]:
                continue
            for j, w in adj[i]:
                if d + w < dist[j]:
                    dist[j] = d + w; heapq.heappush(heap, (d + w, j))

        def ring(i, depth=6):
            seen, frontier = {i}, [i]
            for _ in range(depth):
                frontier = [j for k in frontier for j, _ in adj[k] if j not in seen]; seen.update(frontier)
            return seen
        peaks = sorted((i for i in range(len(p)) if np.isfinite(dist[i]) and all(dist[j] <= dist[i] for j in ring(i))), key=lambda i: -dist[i])
        kept = []
        for i in peaks:
            if all(np.linalg.norm(p[i] - p[k]) > 0.012 for k in kept):
                kept.append(i)
            if len(kept) == 5:
                break
        if len(kept) < 5:
            raise SystemExit(f'NATIVEHANDS FAIL {len(kept)} fingertips found on the {s} high hand')
        return [p[i] for i in kept]

    def own_section(points, centre, axis, link=0.003):
        """Centroid of this finger's own cross-section (single-linkage clusters in the slab plane, the one nearest the axis)."""
        if len(points) > 1500:
            points = points[np.random.default_rng(0).choice(len(points), 1500, replace=False)]
        flat = points - np.outer((points - centre) @ axis, axis)
        label = -np.ones(len(flat), int); k = 0
        for i in range(len(flat)):
            if label[i] >= 0:
                continue
            label[i] = k; stack = [i]
            while stack:
                j = stack.pop()
                near = np.flatnonzero((label < 0) & (np.linalg.norm(flat - flat[j], axis=1) < link))
                label[near] = k; stack.extend(near.tolist())
            k += 1
        best = min(range(k), key=lambda c: np.linalg.norm(flat[label == c].mean(0) - centre))
        return points[label == best].mean(0)

    def mh_chain(s, f):
        """Rest chain of a MetaHuman finger: its three joint heads (FBX-imported bone tails do not follow the bones)
        and its fingertip on the mesh, the distal-phalanx vertex farthest along the last joint segment."""
        c = [head(rest[f'{f}_0{i}_{s}']) for i in (1, 2, 3)]
        a_ = (c[2] - c[1]) / np.linalg.norm(c[2] - c[1])
        pts = v0w[np.array([owns(f'{f}_03', s, d) for d in dominant])]
        return c + [pts[np.argmax((pts - c[2]) @ a_)]]

    chains, high_joints, mh_joints = {}, {}, {}
    for s in 'lr':
        tips = fingertips(s)
        Ph = posed[f'hand_{s}'] @ np.linalg.inv(rest[f'hand_{s}'])
        mh = {f: mh_chain(s, f) for f in FINGERS}
        mhp = {f: [(Ph @ np.append(p, 1.0))[:3] for p in mh[f]] for f in FINGERS}

        def cost(f, t):
            d, e = t - mhp[f][0], mhp[f][3] - mhp[f][0]
            return 1 - (d @ e) / (np.linalg.norm(d) * np.linalg.norm(e))
        best = min(itertools.permutations(range(5), 5), key=lambda perm: sum(cost(f, tips[k]) for f, k in zip(FINGERS, perm)))
        hv = highs[s]['v']
        for f, k in zip(FINGERS, best):
            c, tip = mhp[f], tips[k]
            seg = [float(np.linalg.norm(c[i + 1] - c[i])) for i in range(3)]
            total = float(np.linalg.norm(tip - c[0])); axis = (tip - c[0]) / total
            joints, acc = [c[0]], 0.0
            for i in range(2):                                 # the PIP and DIP joints, at the MetaHuman proportions
                acc += seg[i]
                centre = c[0] + axis * (acc / sum(seg) * total)
                rel = hv - centre; a2 = rel @ axis
                slab = (np.abs(a2) < 0.002) & (np.linalg.norm(rel - np.outer(a2, axis), axis=1) < 0.016)
                joints.append(own_section(hv[slab], centre, axis) if slab.sum() > 4 else centre)
            joints.append(tip)
            chains[(s, f)] = [f'{f}_0{i}_{s}' for i in (1, 2, 3)]
            high_joints[(s, f)], mh_joints[(s, f)] = joints, mh[f]
    report['finger_length_mm_mh_high'] = {f'{f}_{s}': [round(float(sum(np.linalg.norm(mh_joints[(s, f)][i + 1] - mh_joints[(s, f)][i]) for i in range(3))) * 1000, 1),
                                                      round(float(sum(np.linalg.norm(high_joints[(s, f)][i + 1] - high_joints[(s, f)][i]) for i in range(3))) * 1000, 1)]
                                          for (s, f) in chains}
    I4 = np.eye(4)

    def build(joints, mcp_rest):
        """Per-bone maps for a target chain (posed MCP, PIP, DIP, tip per finger; rest MCP per finger), then every
        donor vertex by its own weights: rest-long position, posed position and blended posed rotation."""
        Lm, Pm, rest_long = {}, {}, {}
        for (s, f), chain in chains.items():
            c, J = mh_joints[(s, f)], joints[(s, f)]
            W = posed[f'hand_{s}'][:3, :3] @ np.linalg.inv(rest[f'hand_{s}'][:3, :3])
            j = mcp_rest[(s, f)].copy()
            for k, name in enumerate(chain):
                a_ = c[k + 1] - c[k]; l0 = float(np.linalg.norm(a_)); a_ = a_ / l0
                Lk = float(np.linalg.norm(J[k + 1] - J[k]))
                Q = rmin(W @ a_, J[k + 1] - J[k]) @ W
                P4 = np.eye(4); P4[:3, :3] = Q; P4[:3, 3] = J[k] - Q @ j
                Lm[name], Pm[name] = stretch(c[k], a_, Lk / l0, j.copy()), P4
                rest_long[name] = (j.copy(), j + a_ * Lk)
                j = j + a_ * Lk
        for s in 'lr':
            for b in [arm.data.bones[f'hand_{s}']] + list(arm.data.bones[f'hand_{s}'].children_recursive):
                if b.name not in Lm and re.match(rf'^(hand|(index|middle|ring|pinky)_metacarpal)_{s}$', b.name):
                    Lm[b.name] = None
                    Pm[b.name] = posed[b.name] @ np.linalg.inv(rest[b.name])
            for f in FINGERS[1:]:                              # a moved MCP bends and stretches its metacarpal from its base,
                m = f'{f}_metacarpal_{s}'                      # so the palm carries the move, not the finger web
                m0, c0, j0 = head(rest[m]), mh_joints[(s, f)][0], mcp_rest[(s, f)]
                u, u2 = c0 - m0, j0 - m0
                if np.linalg.norm(u2 - u) > 1e-6:
                    a_ = u / np.linalg.norm(u)
                    A = rmin(u, u2) @ (np.eye(3) + (np.linalg.norm(u2) / np.linalg.norm(u) - 1) * np.outer(a_, a_))
                    Lm[m] = (lambda A, m0: (lambda p: m0 + A @ (p - m0)))(A, m0)

        def owner(name):
            """The bone a vertex group follows: itself, or its nearest ancestor with a map (helpers)."""
            b = arm.data.bones.get(name)
            while b is not None and b.name not in Lm:
                b = b.parent
            return b.name if b is not None else None
        groups = {g.index: owner(g.name) for g in body.vertex_groups}
        vlong = v0w.copy(); vpos = v0w.copy(); M = np.tile(np.eye(3), (n, 1, 1)); handw = np.zeros(n)
        for v in body.data.vertices:
            ws = [(groups.get(g.group), g.weight) for g in v.groups if g.weight > 0]
            tot = sum(w for _, w in ws)
            if tot <= 0:
                continue
            hw = sum(w for b, w in ws if b) / tot
            if hw <= 0:
                continue
            handw[v.index] = hw
            p = v0w[v.index]
            lo, po, lin = np.zeros(3), np.zeros(3), np.zeros((3, 3))
            for b, w in ws:
                w /= tot
                Lb, Pb = (Lm[b], Pm[b]) if b else (None, I4)
                q = Lb(p) if Lb else p
                lo += w * q; po += w * (Pb[:3, :3] @ q + Pb[:3, 3]); lin += w * Pb[:3, :3]
            vlong[v.index], vpos[v.index], M[v.index] = lo, po, lin
        return Pm, rest_long, vlong, vpos, M, handw

    mesh = body.data
    faces = [list(p.vertices) for p in mesh.polygons]
    nbrs = [[] for _ in range(n)]
    for e in mesh.edges:
        i, j = e.vertices; nbrs[i].append(j); nbrs[j].append(i)

    def normals_of(points):
        m = bpy.data.meshes.new('nrm'); m.from_pydata([Vector(p) for p in points], [], faces); m.update()
        out = np.array([v.normal for v in m.vertices]); bpy.data.meshes.remove(m)
        return out

    def seg_dist(points, chain):
        """Distance of each point to a finger's posed polyline, and how far it projects past the MCP joint."""
        best = np.full(len(points), np.inf)
        for k in range(3):
            p0, p1 = chain[k], chain[k + 1]
            ab = p1 - p0; t = np.clip(((points - p0) @ ab) / (ab @ ab), 0, 1)
            best = np.minimum(best, np.linalg.norm(points - (p0 + np.outer(t, ab)), axis=1))
        past = ((points - chain[0]) @ (chain[1] - chain[0])) / np.linalg.norm(chain[1] - chain[0])
        return best, past

    trees = {s: BVHTree.FromPolygons([Vector(p) for p in highs[s]['v']], highs[s]['p']) for s in 'lr'}

    def grow_rings(mask, rings):
        for _ in range(rings):
            mask = mask | np.array([any(mask[j] for j in nbrs[i]) for i in range(n)])
        return mask

    def fit(joints, rest_long, vpos, handw, free=None, start=None, schedule=None):
        hit = np.zeros(n, bool); finger_of = np.full(n, -1); ftrees = {}
        fades, cands, stats = np.zeros(n), [], {}
        for s in 'lr':
            h = highs[s]; hv = h['v']; cent = np.array([hv[f].mean(0) for f in h['p']])
            dp = [seg_dist(cent, joints[(s, f)]) for f in FINGERS]
            dists, pasts = np.array([d[0] for d in dp]), np.array([d[1] for d in dp])
            own = np.argmin(dists, axis=0)
            side = (v0w[:, 0] > 0) if s == 'l' else (v0w[:, 0] < 0)
            for k, f in enumerate(FINGERS):
                sel = np.flatnonzero((own == k) & (dists[k] < 0.02) & (pasts[k] > -0.004))
                ftrees[(s, k)] = BVHTree.FromPolygons([Vector(p) for p in hv], [h['p'][i] for i in sel])
                idx = np.flatnonzero(np.array([any(owns(f'{f}_0{i}', s, d) for i in (1, 2, 3)) for d in dominant]) & side)
                finger_of[idx[seg_dist(vpos[idx], joints[(s, f)])[1] > 0.006]] = k
            wrist = head(posed[f'hand_{s}']); up = head(posed[f'lowerarm_{s}']) - wrist; up /= np.linalg.norm(up)
            H = float(np.linalg.norm(rest_long[f'middle_03_{s}'][1] - head(rest[f'hand_{s}'])))
            past = (vpos - wrist) @ up
            c = np.flatnonzero(side & (past < CUT * H) & ((handw > 0) | (past > -0.02)))
            fades[c] = np.clip((CUT * H - past[c]) / ((CUT - CUFF) * H), 0, 1)
            cands.append((s, c))
            stats[s] = {'region_vertices': int(len(c)), 'H_mm': round(H * 1000, 1)}
        grow = np.zeros(n, bool)
        for _, c in cands:
            grow[c] = True
        grow = grow_rings(grow, 3)
        ev = np.array([e.vertices[:] for e in mesh.edges]); ev = ev[grow[ev[:, 0]] | grow[ev[:, 1]]]
        local = -np.ones(n, int); R = np.flatnonzero(grow); local[R] = np.arange(len(R))
        ia, ib = local[ev[:, 0]], local[ev[:, 1]]
        delta = np.zeros((n, 3)) if start is None else start.copy()
        for big, lam in (schedule or list(zip(REACHES, STIFFNESS))):
            cur = vpos + delta
            nrm = normals_of(cur)
            target = np.zeros((len(R), 3)); weight = np.zeros(len(R)); hit[:] = False
            for s, c in cands:
                for i in c:
                    tree = ftrees[(s, finger_of[i])] if finger_of[i] >= 0 else trees[s]
                    loc, fn, _, d = tree.find_nearest(Vector(cur[i]), big)
                    if loc is None or float(np.array(fn) @ nrm[i]) < NORMAL_DOT:
                        continue
                    target[local[i]] = (np.array(loc) - vpos[i]) * fades[i]; weight[local[i]] = 1.0; hit[i] = True
            if free is not None:
                weight[free[R]] = 0.0
            delta[R] = membrane(target, weight, ia, ib, lam, delta[R], iters=400, tol=1e-14)
        for s, c in cands:
            stats[s]['hits_last_round'] = int(hit[c].sum())
        return delta, grow, stats

    def ring_joints(fitted, Pm):
        """Joints on the fitted surface: each keeps its rest offset from the centroid of its own cross-section ring
        (donor vertices of the finger within 2.5 mm of the joint plane and 12 mm of the joint), carried by the bone's
        posed rotation. The thumb's CMC keeps its posed position; the tip stays the high's."""
        out = {}
        for (s, f), chain in chains.items():
            c = mh_joints[(s, f)]
            J = [None, None, None, high_joints[(s, f)][3]]
            for k in range(3):
                if f == 'thumb' and k == 0:
                    J[0] = high_joints[(s, f)][0]
                    continue
                a_ = (c[k + 1] - c[k]) / np.linalg.norm(c[k + 1] - c[k])
                names = (f'{f}_metacarpal', f'{f}_01') if k == 0 else (f'{f}_0{k}', f'{f}_0{k + 1}')
                mine = np.array([any(owns(nm, s, d) for nm in names) for d in dominant])
                rel = v0w - c[k]; t = rel @ a_
                ring = np.flatnonzero(mine & (np.abs(t) < 0.0025) & (np.linalg.norm(rel - np.outer(t, a_), axis=1) < 0.012))
                J[k] = fitted[ring].mean(0) + Pm[chain[k]][:3, :3] @ (c[k] - v0w[ring].mean(0))
            out[(s, f)] = J
        return out

    def crossings(points, region):
        """Crossing triangle pairs among the region's faces (pairs sharing a vertex position touch, they do not cross)."""
        keys = [tuple(k) for k in np.round(points * 1e6).astype(np.int64)]
        sel = [f for f in faces if region[f].all()]
        tree = BVHTree.FromPolygons([Vector(p) for p in points], sel)
        sets = [{keys[i] for i in f} for f in sel]
        pairs = [(i, j) for i, j in tree.overlap(tree) if i < j and not sets[i] & sets[j]]
        return pairs, sorted({v for i, j in pairs for v in sel[i] + sel[j]})

    def fill(D, free, region, lam=0.3):
        """Rest displacement of the region: kept vertices hold theirs, freed ones take the harmonic fill."""
        local = -np.ones(n, int); Rg = np.flatnonzero(region); local[Rg] = np.arange(len(Rg))
        ev = np.array([e.vertices[:] for e in mesh.edges]); ev = ev[region[ev[:, 0]] & region[ev[:, 1]]]
        out = D.copy()
        out[Rg] = membrane(D[Rg], (~free[Rg]).astype(float), local[ev[:, 0]], local[ev[:, 1]], lam, D[Rg])
        return out

    # pass 1 with the MetaHuman MCP, pass 2 with the joints re-derived from the fitted surface
    mcp_rest = {key: mh_joints[key][0] for key in chains}
    Pm, rest_long, vlong, vpos, M, handw = build(high_joints, mcp_rest)
    delta, grow, stats = fit(high_joints, rest_long, vpos, handw)
    pass1 = ring_joints(vpos + delta, Pm)
    report['pass2_joint_shift_mm'] = {f'{f}_{s}': [round(float(np.linalg.norm(pass1[(s, f)][k] - high_joints[(s, f)][k])) * 1000, 1) for k in range(3)] for (s, f) in chains}
    for (s, f) in chains:
        Ph = posed[f'hand_{s}'] @ np.linalg.inv(rest[f'hand_{s}'])
        mcp_rest[(s, f)] = (np.linalg.inv(Ph) @ np.append(pass1[(s, f)][0], 1.0))[:3]
    high_joints = pass1
    Pm, rest_long, vlong, vpos, M, handw = build(high_joints, mcp_rest)
    delta, grow, stats = fit(high_joints, rest_long, vpos, handw)
    Minv = np.linalg.inv(M)
    report['crossings_posed'] = {'skinned': len(crossings(vpos, grow)[0]), 'fitted': len(crossings(vpos + delta, grow)[0])}

    # untangle, then one stiff reprojection kept only if it crosses nowhere
    D = vlong + np.einsum('nij,nj->ni', Minv, delta) - v0w
    free = np.zeros(n, bool)
    report['untangle'] = []
    for it in range(8):
        pairs, verts = crossings(v0w + D, grow)
        report['untangle'].append({'crossing_pairs': len(pairs), 'freed': int(free.sum())})
        if not pairs:
            break
        ring = np.zeros(n, bool); ring[verts] = True
        free |= grow_rings(ring, 2 + it) & grow
        D = fill(D, free, grow)
    if report['untangle'][-1]['crossing_pairs']:
        raise SystemExit(f'NATIVEHANDS FAIL the rest template still crosses itself after untangling: {report["untangle"]}')
    start = np.einsum('nij,nj->ni', M, v0w + D - vlong)
    delta_r, _, _ = fit(high_joints, rest_long, vpos, handw, start=start, schedule=[(0.010, 1.0), (0.008, 1.0)])
    D1 = vlong + np.einsum('nij,nj->ni', Minv, delta_r) - v0w
    pairs1, _ = crossings(v0w + D1, grow)
    report['reprojection'] = {'crossing_pairs': len(pairs1), 'kept': not pairs1}
    if not pairs1:
        D = D1
    final = v0w + D
    delta = np.einsum('nij,nj->ni', M, final - vlong)
    report['crossings_posed']['final'] = len(crossings(vpos + delta, grow)[0])       # the template as the bake pose sees it
    report['projection'] = stats
    check = {}
    for s in 'lr':
        side = (v0w[:, 0] > 0) if s == 'l' else (v0w[:, 0] < 0)
        idx = np.flatnonzero(side & (handw > 0.5))
        for label, pts in (('donor_rest', v0w), ('template_posed', vpos + delta)):
            d = np.array([trees[s].find_nearest(Vector(pts[i]))[3] for i in idx]) * 1000
            check.setdefault(s, {})[label] = [round(float(np.percentile(d, q)), 2) for q in (50, 95)] + [round(float(d.max()), 2)]
    report['hand_to_high_mm_p50_p95_max'] = check
    moved = np.linalg.norm(final - v0w, axis=1)
    report['moved_vertices'] = int((moved > 1e-6).sum())
    report['moved_outside_hand_tree'] = int(((moved > 1e-6) & (handw == 0)).sum())
    inv = np.linalg.inv(BW)
    for v, p in zip(mesh.vertices, final):
        v.co = Vector((inv @ np.append(p, 1.0))[:3])
    mesh.update()
    report['similarity_transform'] = {'scale': float(scale), 'rotation': rot.tolist(), 'translation': trans.tolist()}
    report['aim_rotation_donor'] = {k: P[:3, :3].tolist() for k, P in Pm.items()}
    report['high_joints_posed_donor'] = {f'{f}_{s}': [[float(x) for x in p] for p in js] for (s, f), js in high_joints.items()}
    for pb in arm.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=a.out_blend, compress=True)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    cp = body.copy(); cp.data = body.data.copy(); cp.modifiers.clear(); cp.parent = None
    cp.matrix_world = body.matrix_world.copy(); bpy.context.scene.collection.objects.link(cp)
    bpy.context.view_layer.objects.active = cp; cp.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.scene.unit_settings.scale_length = 0.01
    cp.scale = (100, 100, 100)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.export_scene.fbx(filepath=a.out_fbx, use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_UNITS',
                             mesh_smooth_type='FACE', use_tspace=False, use_mesh_modifiers=False, path_mode='STRIP',
                             embed_textures=False, bake_anim=False)
    Path(a.report).write_text(json.dumps(report, indent=1), encoding='utf8')
    print('HANDTEMPLATE', json.dumps({k: report[k] for k in ('similarity', 'untangle', 'reprojection', 'hand_to_high_mm_p50_p95_max', 'moved_outside_hand_tree')}))


def bake_pose(arm, bodies, template_report):
    """The bake pose of an adopted rig: the wrist takes the template's fitted rotation, then each phalanx of THIS rig is
    aimed from its own posed joint at the high's next joint (the template's posed joints, through the donor -> low
    similarity), parent first. The template's own finger rotations do not transfer: MetaHuman re-solves the joints
    (the thumb CMC 12.5 mm away on the robed humanoid), and turning the thumb about another pivot folded the thenar (pilot: 285 of
    357 crossing pairs in the posed low). Returns {bone: {'euler_xyz_deg'}} and leaves the rig in that pose."""
    st = template_report['similarity_transform']
    sc, Rs, ts_ = st['scale'], np.array(st['rotation']), np.array(st['translation'])
    W = {k: Rs @ np.array(v) @ Rs.T for k, v in template_report['aim_rotation_donor'].items() if re.match(r'^hand_[lr]$', k)}
    joints = {k: [sc * Rs @ np.array(p) + ts_ for p in v] for k, v in template_report['high_joints_posed_donor'].items()}
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    AW = np.array(arm.matrix_world)

    def rot(M):
        R = np.array(M)[:3, :3]
        return R / np.linalg.norm(R, axis=0)
    bones = {}

    def set_basis(pb, B):
        e = Matrix(B.tolist()).to_euler('XYZ')
        pb.rotation_euler = e
        bpy.context.view_layer.update()
        bones[pb.name] = {'euler_xyz_deg': [round(math.degrees(x), 4) for x in e]}
    for name, Wb in W.items():
        R = rot(AW @ np.array(arm.data.bones[name].matrix_local))
        set_basis(arm.pose.bones[name], R.T @ Wb @ R)
    pts, dom = [], []
    for ob in bodies:
        gname = {g.index: g.name for g in ob.vertex_groups}
        pts.append(world_points(ob))
        dom += [gname[max(v.groups, key=lambda g: g.weight).group] if len(v.groups) else '' for v in ob.data.vertices]
    pts = np.concatenate(pts)
    for key, J in joints.items():
        f, side = key.rsplit('_', 1)
        chain = [f'{f}_0{i}_{side}' for i in (1, 2, 3)]
        heads = [(AW @ np.append(np.array(arm.data.bones[c].head_local), 1.0))[:3] for c in chain]
        d3 = (heads[2] - heads[1]) / np.linalg.norm(heads[2] - heads[1])
        own = pts[np.array([owns(f'{f}_03', side, d) for d in dom])]
        ends = heads[1:] + [own[np.argmax((own - heads[2]) @ d3)]]          # rest: next joint, then the fingertip
        for k, c in enumerate(chain):
            pb = arm.pose.bones[c]
            Mw = AW @ np.array(pb.matrix)                                  # this bone posed with an identity basis
            Rw = rot(Mw)
            d_local = rot(AW @ np.array(arm.data.bones[c].matrix_local)).T @ (ends[k] - heads[k])
            set_basis(pb, Rw.T @ rmin(Rw @ d_local, J[k + 1] - Mw[:3, 3]) @ Rw)
    return bones


def bakepose(a):
    """bake_pose on an opened low with an adopted rig (the Body or its texture sets), written as the pose JSON."""
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    bodies = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('Body')]
    bones = bake_pose(arm, bodies, json.loads(Path(a.template_report).read_text(encoding='utf8')))
    Path(a.pose_out).write_text(json.dumps({'armature': arm.name, 'rotation_mode': 'XYZ euler degrees, local, relative to the rest pose',
                                            'source': 'mh_hand_native_blender.py bake_pose', 'bones': bones}, indent=1), encoding='utf8')
    print('BAKEPOSE', json.dumps({'bones': len(bones)}))


def adopt(a):
    report = {}
    base = bpy.data.objects['Body']
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    with bpy.data.libraries.load(a.donor) as (src, dst):
        dst.objects = ['Body']
    donor = dst.objects[0]
    cmap, rec = corner_map_uv(base, donor)
    if cmap is None:
        raise SystemExit(f'NATIVEHANDS FAIL the donor does not match the low Body by corner UVs: {rec}')
    bw, dw = world_points(base), world_points(donor)
    s, R, t = similarity(dw[cmap], bw)
    res = np.linalg.norm(s * dw[cmap] @ R.T + t - bw, axis=1) * 1000
    report['donor_to_low'] = {'scale': round(float(s), 6), 'residual_mm_max': round(float(res.max()), 4)}
    if res.max() > SIMILARITY_MAX_MM:
        raise SystemExit(f'NATIVEHANDS FAIL donor -> low similarity residual {res.max():.3f} mm > {SIMILARITY_MAX_MM}')
    S4 = np.eye(4); S4[:3, :3] = s * R; S4[:3, 3] = t
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=a.conformed_fbx, automatic_bone_orientation=False, use_custom_normals=True, use_image_search=False, use_anim=False)
    new = [o for o in bpy.data.objects if o not in before]
    out_arm = next(o for o in new if o.type == 'ARMATURE')
    out_body = next(o for o in new if o.type == 'MESH')
    omap, orec = corner_map_uv(base, out_body)
    if omap is None:
        raise SystemExit(f'NATIVEHANDS FAIL the conformed body does not match the low Body by corner UVs: {orec}')
    report['low_to_conformed_uv'] = orec
    bw0 = bw.copy()
    newpos = s * world_points(out_body)[omap] @ R.T + t
    moved = np.linalg.norm(newpos - bw0, axis=1) * 1000
    report['body_vertex_move_mm_p50_p95_max'] = [round(float(np.percentile(moved, q)), 2) for q in (50, 95)] + [round(float(moved.max()), 2)]
    on = {g.index: g.name for g in out_body.vertex_groups}
    for v in base.data.vertices:                                # the MetaHuman's own skinning for the conformed shape
        for g in list(v.groups):
            base.vertex_groups[g.group].remove([v.index])
        for g in out_body.data.vertices[omap[v.index]].groups:
            if g.weight > 1e-6:
                vg = base.vertex_groups.get(on[g.group]) or base.vertex_groups.new(name=on[g.group])
                vg.add([v.index], g.weight, 'REPLACE')
    inv = np.linalg.inv(np.array(base.matrix_world))
    for v, p in zip(base.data.vertices, newpos):
        v.co = Vector((inv @ np.append(p, 1.0))[:3])
    base.data.update()
    names = [b.name for side in 'lr' for b in [arm.data.bones[f'hand_{side}']] + list(arm.data.bones[f'hand_{side}'].children_recursive)]
    OA, BA = np.array(out_arm.matrix_world), np.array(arm.matrix_world)
    target = {}
    for name in names:
        ob = out_arm.data.bones.get(name)
        if ob is None:
            continue
        Mw = S4 @ OA @ np.array(ob.matrix_local)
        Mw[:3, :3] /= s
        target[name] = np.linalg.inv(BA) @ Mw
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    shift = {}
    for name, Mb in target.items():
        eb = arm.data.edit_bones[name]
        h0 = (BA @ np.append(np.array(eb.head), 1.0))[:3]
        length = eb.length
        eb.matrix = Matrix(Mb.tolist())
        eb.length = length
        shift[name] = round(float(np.linalg.norm((BA @ np.append(np.array(eb.head), 1.0))[:3] - h0)) * 1000, 1)
    bpy.ops.object.mode_set(mode='OBJECT')
    report['hand_joint_shift_mm'] = {k: v for k, v in shift.items() if re.match(r'^(hand|(thumb|index|middle|ring|pinky)_(0[123]|metacarpal))_[lr]$', k)}
    report['lowerarm_head_offset_mm'] = {side: round(float(np.linalg.norm((S4 @ OA @ np.array(out_arm.data.bones[f'lowerarm_{side}'].matrix_local))[:3, 3]
                                                                         - (BA @ np.array(arm.data.bones[f'lowerarm_{side}'].matrix_local))[:3, 3])) * 1000, 2)
                                         for side in 'lr'}
    for o in new:
        bpy.data.objects.remove(o)
    bpy.data.objects.remove(donor)
    bones = bake_pose(arm, [base], json.loads(Path(a.template_report).read_text(encoding='utf8')))
    Path(a.pose_out).write_text(json.dumps({'armature': arm.name, 'rotation_mode': 'XYZ euler degrees, local, relative to the rest pose',
                                            'source': 'mh_hand_native_blender.py bake_pose', 'bones': bones}, indent=1), encoding='utf8')
    report['bake_pose_bones'] = len(bones)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=a.output, compress=True)
    Path(a.report).write_text(json.dumps(report, indent=1), encoding='utf8')
    print('HANDADOPT', json.dumps({k: v for k, v in report.items() if k != 'hand_joint_shift_mm'}))


def closes(a):
    """Bilateral closes of the posed low (Body) over the high hands, and the low alone: dorsal, palmar and front."""
    import bmesh
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'OBJECT'
    scene.render.resolution_x = scene.render.resolution_y = 900
    with bpy.data.libraries.load(a.high) as (src, dst):
        dst.objects = ['High_hand_left', 'High_hand_right']
    out_dir = Path(a.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    sources = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('Body')]   # Body, or its texture sets
    cam = bpy.data.objects.new('HandCam', bpy.data.cameras.new('HandCam')); scene.collection.objects.link(cam); scene.camera = cam
    cam.data.type = 'ORTHO'
    written = []
    for side, high in zip(('left', 'right'), dst.objects):
        scene.collection.objects.link(high)
        hv = world_points(high)
        centre, size = hv.mean(0), float((hv.max(0) - hv.min(0)).max())
        bm = bmesh.new()
        for src in sources:
            part = src.data.copy(); part.transform(src.matrix_world); bm.from_mesh(part); bpy.data.meshes.remove(part)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x * np.sign(centre[0]) < abs(centre[0]) * 0.5], context='VERTS')
        low = bpy.data.objects.new('HandLow', bpy.data.meshes.new('HandLow')); scene.collection.objects.link(low)
        bm.to_mesh(low.data); bm.free()
        for ob in scene.objects:
            if ob.type == 'MESH':
                ob.hide_render = ob not in (low, high)
        low.color = (0.95, 0.6, 0.3, 1); high.color = (0.35, 0.55, 1.0, 1)
        cam.data.ortho_scale = size * 1.25
        outward = Vector((float(np.sign(centre[0])), 0, 0))
        for mode in ('over-high', 'low'):
            high.hide_render = mode == 'low'
            for view, d in (('dorsal', outward), ('palmar', -outward), ('front', Vector((0, -1, 0)))):
                cam.location = Vector(centre) + d * 2
                cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
                path = out_dir / f'hands-{side}-{mode}-{view}.png'
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                written.append(path.name)
        bpy.data.objects.remove(low); bpy.data.objects.remove(high)
    print('HANDCLOSES', json.dumps({'images': written}))


if __name__ == '__main__':
    a = args()
    {'template': template, 'adopt': adopt, 'bakepose': bakepose, 'closes': closes}[a.command](a)
