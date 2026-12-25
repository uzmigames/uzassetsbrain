"""Garment UV by sewing-pattern panels (trousers, tunics, sleeves, boots, hats, capes). Blender background.

  blender -b LOW.blend --python uv_garment_pattern.py -- --object LOW --config PATTERN.json --output OUT.blend
      [--resolution 4096] [--margin-px 40] [--slim-iterations 120] [--max-panel-anisotropy 1.25] [--report r.json]

Automatic xatlas charts on generated cloth gave hundreds of islands. Game
clothing UVs follow the garment's construction (Reallusion CC clothing UV guidelines): cuts on the structural seam
lines, few large islands oriented vertically, flow parallel to hems and cuffs, no excessive fragmentation, 40 px
padding at 4096.

PATTERN.json: {"front": [0, -1, 0], "min_faces": 40,
  "parts": [{"name": "leg_l", "segment": [[x, y, z], [x, y, z]], "split": "frontback" | "none"}, ...]}
Each face goes to the part whose segment (bone-like axis, metres, world space; 3 or more points make a polyline that
follows a curved part such as a curled horn: inner/outer and front/back then use the nearest piece, and the UV up is
the first-to-last chord) is nearest to its centre; an optional
part "radius" (metres, default 0) is subtracted from that distance, so a wide part (a hat crown) does not lose its wall
to thin parts (horns, bells) whose axes run near it; "solid": true marks a closed tube or knob with no inner wall;
"max_anisotropy" overrides --max-panel-anisotropy for that part's split test (a small knob such as a bell);
"front" overrides the top-level front for that part's frontback split (a horizontal foot split medial/lateral uses
[1, 0, 0]); "uv_up" (a world direction) replaces the part axis as the island's +V (a foot's sides with the sole down);
"layers": true (two-point segment only) moves the outer faces covered by another sheet of the same part (an
underskirt behind the front flap, the chest under a cowl) to their own part "<name>_under" (split_under_layers).
Optional top-level keys: "smooth_labels": N majority votes of the face labels over edge neighbours before the
fragment merge (default 0, straighter panel borders on a noisy low); "fold_split_px" (default 20): self-overlap pixels
(at 512) above which a panel is split, smaller folds go to the fold repair; "sides": "paired" decides inner/outer
from the shell's opposite walls (paired_sides) instead of the normal alone (pleated capes, layered mantles). A part with "frontback" is cut by the
plane through its axis and the side direction (axis x front), so its seams run down both
sides (outseam / inseam, side seams, sleeve top and underside). Connected fragments under min_faces join the
neighbouring panel that shares the longest border. Panel borders and the disk cuts of uv_construction_panels.py are
the seams; ANGLE_BASED then SLIM (no flips). A panel whose area-weighted anisotropy p90 stays over the limit, or that
folds onto itself, is split once across its axis (upper/lower) and unwrapped again. Each island is then rotated so its
part axis points up in UV (vertical shells), scaled to one texel density, packed without rotation with the pixel
margin, and validated with validate_uv_mesh.py. Geometry is never edited; the face attribute UV_panel keeps the panel.
"""
import argparse
import json
import math
from pathlib import Path
import runpy
import sys

import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from uv_construction_panels import measure, unwrap_panels, panel_p90, self_overlap  # noqa: E402


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--object', required=True)
    p.add_argument('--config', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--margin-px', type=float, default=40.0)
    p.add_argument('--slim-iterations', type=int, default=120)
    p.add_argument('--max-panel-anisotropy', type=float, default=1.25)
    p.add_argument('--inner-scale', type=float, default=0.4, help='texel density of inner walls relative to the outer shell')
    p.add_argument('--report')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def face_centres(obj):
    me = obj.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    m = np.array(obj.matrix_world)
    co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    centres = np.array([co[list(f.vertices)].mean(0) for f in me.polygons])
    return co, centres


def chain_nearest(points, centres):
    """Distance of each centre to a polyline axis (2 or more points), with the start and unit axis of its nearest piece."""
    best = None
    for a, b in zip(points[:-1], points[1:]):
        ab = b - a
        t = np.clip(((centres - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        d = np.linalg.norm(centres - (a + t[:, None] * ab), axis=1)
        if best is None:
            best = [d, np.tile(a, (len(centres), 1)), np.tile(ab / np.linalg.norm(ab), (len(centres), 1))]
        else:
            closer = d < best[0]
            best[0][closer], best[1][closer], best[2][closer] = d[closer], a, ab / np.linalg.norm(ab)
    return best


def nearest_part(centres, parts):
    dist = [chain_nearest(np.array(part['segment'], float), centres)[0] - float(part.get('radius', 0.0))
            for part in parts]
    return np.argmin(np.array(dist), axis=0)


def label_faces(centres, normals, parts, front, neighbours):
    """label = part*4 + back(1) + inner(2). A generated garment is a thin closed volume: its inner wall (normal toward
    the body axis, or against the part's "outward" vector for sheets) is its own panel, so outer shells stay clean."""
    part = nearest_part(centres, parts)
    label = part * 4
    for i, p in enumerate(parts):
        sel = np.where(part == i)[0]
        _, a, axis = chain_nearest(np.array(p['segment'], float), centres[sel])   # per face: its piece of the axis
        rel = centres[sel] - a
        rel -= np.einsum('ij,ij->i', rel, axis)[:, None] * axis
        if p.get('split', 'none') == 'frontback':
            fr = np.array(p.get('front', front), float)   # per-part split direction (a horizontal foot: [1, 0, 0])
            f = fr - np.einsum('j,ij->i', fr, axis)[:, None] * axis
            f /= np.linalg.norm(f, axis=1, keepdims=True)
            label[sel] += (np.einsum('ij,ij->i', rel, f) < 0).astype(int)   # +0 front, +1 back
        out = rel if 'outward' not in p else np.tile(np.array(p['outward'], float), (len(sel), 1))
        inner = np.einsum('ij,ij->i', normals[sel], out) < 0
        label[sel] += 2 * inner
    # majority smoothing of the inner/outer bit over face neighbours (noisy normals at folds)
    for _ in range(3):
        bit = (label // 2) % 2
        vote = np.array([np.mean(bit[nb]) if len(nb) else bit[k] for k, nb in enumerate(neighbours)])
        flip = ((vote > 0.5) & (bit == 0)) | ((vote < 0.5) & (bit == 1))
        label[flip] += np.where(bit[flip] == 0, 2, -2)
    # a "solid" part (a closed knob or rod: a bell) has no inner wall
    solid = np.array([bool(p.get('solid')) for p in parts])[part] & ((label // 2) % 2 == 1)
    label[solid] -= 2
    return part, label


def paired_sides(obj, centres, normals, parts, part, neighbours, max_gap=0.04, pair_weight=4.0, prior_weight=0.05,
                 iterations=400):
    """Inner bit of every face of a thin closed shell from its walls, not from its normal alone ("sides": "paired"):
    a pleat wall's normal is sideways, so the normal test labels it at random and the outer panel becomes strips
    with holes. Each face is paired with the face its inward ray (-normal) meets on the opposite wall within max_gap
    (paired faces lie on opposite sides); edge neighbours share a side; the normal . outward test of label_faces is
    a weak prior that fixes the sign. Jacobi iterations of argmin sum_adj (s_f - s_h)^2
    + pair_weight sum_pairs (s_f + s_g)^2 + prior_weight sum (s_f - prior_f)^2; inner where s < 0."""
    from mathutils.bvhtree import BVHTree
    me = obj.data
    co = [obj.matrix_world @ v.co for v in me.vertices]
    tree = BVHTree.FromPolygons(co, [list(p.vertices) for p in me.polygons])
    prior = np.zeros(len(centres))
    for i, p in enumerate(parts):
        sel = np.where(part == i)[0]
        _, a, axis = chain_nearest(np.array(p['segment'], float), centres[sel])
        rel = centres[sel] - a
        rel -= np.einsum('ij,ij->i', rel, axis)[:, None] * axis
        out = rel if 'outward' not in p else np.tile(np.array(p['outward'], float), (len(sel), 1))
        out = out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        prior[sel] = np.einsum('ij,ij->i', normals[sel], out)
    pair = -np.ones(len(centres), int)
    for k in range(len(centres)):
        n = normals[k]
        hit, hn, j, _ = tree.ray_cast(tuple(centres[k] - n * 1e-5), tuple(-n), max_gap)
        if j is not None and j != k and float(np.dot(hn, n)) < -0.3:
            pair[k] = j
    has = pair >= 0
    deg = np.array([len(nb) for nb in neighbours], float)
    s = prior.copy()
    for _ in range(iterations):
        acc = np.array([s[nb].sum() for nb in neighbours]) + prior_weight * prior
        acc[has] -= pair_weight * s[pair[has]]
        s = acc / (deg + prior_weight + pair_weight * has)
    return s < 0


def split_under_layers(bm, matrix, centres, normals, parts, part, label, gap=0.012, reach=0.15):
    """A part with "layers": true (a skirt with an underskirt, a cowl over the chest) keeps its covered layer apart:
    an outer face whose outward radial ray first meets, beyond `gap`, the back of another sheet of the same part moves
    to a new part "<name>_under" on the same axis, so the two layers are not flattened into one folding panel."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    world = bm.copy()
    world.transform(matrix)
    tree = BVHTree.FromBMesh(world)
    world.free()
    for i, p in list(enumerate(parts)):
        if not p.get('layers'):
            continue
        a, b = (np.array(x, float) for x in p['segment'])
        axis = (b - a) / np.linalg.norm(b - a)
        sel = np.where((part == i) & ((label // 2) % 2 == 0))[0]
        under = []
        for k in sel:
            r = centres[k] - a
            r -= (r @ axis) * axis
            n = np.linalg.norm(r)
            if n < 1e-6:
                continue
            ray = Vector(r / n)
            hit, hn, j, d = tree.ray_cast(Vector(centres[k] + normals[k] * 0.002), ray, reach)
            if hit is not None and d > gap and part[j] == i and Vector(hn).dot(ray) < -0.3:
                under.append(k)
        if under:
            parts.append(dict(p, name=p.get('name', str(i)) + '_under', layers=False))
            label[under] += (len(parts) - 1 - i) * 4
            part[under] = len(parts) - 1
    return part, label


def merge_fragments(bm, label, min_faces):
    """Connected pieces of a label under min_faces join the neighbour label with the longest shared border."""
    for _ in range(4):
        seen = np.zeros(len(bm.faces), bool)
        changed = False
        for f in bm.faces:
            if seen[f.index]:
                continue
            comp, stack = [], [f]
            seen[f.index] = True
            while stack:
                g = stack.pop()
                comp.append(g.index)
                for e in g.edges:
                    for h in e.link_faces:
                        if not seen[h.index] and label[h.index] == label[f.index]:
                            seen[h.index] = True
                            stack.append(h)
            if len(comp) >= min_faces:
                continue
            border = {}
            cs = set(comp)
            for i in comp:
                for e in bm.faces[i].edges:
                    for h in e.link_faces:
                        if h.index not in cs:
                            border[label[h.index]] = border.get(label[h.index], 0) + e.calc_length()
            if border:
                label[comp] = max(border, key=border.get)
                changed = True
        if not changed:
            break
    return label


def uv_islands(obj):
    """Face groups connected through edges whose two corners share UV coordinates on both faces."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    layer = bm.loops.layers.uv.active
    island = -np.ones(len(bm.faces), int)
    count = 0
    for f in bm.faces:
        if island[f.index] >= 0:
            continue
        island[f.index] = count
        stack = [f]
        while stack:
            g = stack.pop()
            for loop in g.loops:
                other = loop.link_loop_radial_next
                h = other.face
                if h is g or island[h.index] >= 0:
                    continue
                # the edge is shared in UV when both endpoints map to the same coordinates on both faces
                a0, a1 = loop[layer].uv, loop.link_loop_next[layer].uv
                b0, b1 = other.link_loop_next[layer].uv, other[layer].uv
                if (a0 - b0).length < 1e-7 and (a1 - b1).length < 1e-7:
                    island[h.index] = count
                    stack.append(h)
        count += 1
    bm.free()
    return island


def island_rotate_vertical(obj, panel, axes, part_of_panel, ups=None):
    """Rotate each UV island so the 3D axis of its panel's part (or its "uv_up") maps to +V (least-squares UV gradient)."""
    me = obj.data
    uv = me.uv_layers.active.data
    co, _ = face_centres(obj)
    island = uv_islands(obj)
    loops_by_island, panel_of_island = {}, {}
    for f in me.polygons:
        loops_by_island.setdefault(int(island[f.index]), []).extend(f.loop_indices)
        panel_of_island.setdefault(int(island[f.index]), []).append(int(panel[f.index]))
    for iid, loops in loops_by_island.items():
        if len(loops) < 9:
            continue                                      # single folded triangles keep their planar projection
        pid = max(set(panel_of_island[iid]), key=panel_of_island[iid].count)
        axis = axes[part_of_panel[pid]]
        if ups is not None and ups[part_of_panel[pid]] is not None:
            axis = ups[part_of_panel[pid]]                # per-part "uv_up": 3D direction shown as +V
        elif axis[2] < 0 or (abs(axis[2]) < 1e-6 and axis[1] > 0):
            axis = -axis                                  # the shell's up is the garment's world up
        u = np.array([uv[i].uv[:] for i in loops])
        x = np.array([co[me.loops[i].vertex_index] for i in loops])
        X = np.c_[x - x.mean(0), np.ones(len(x))]
        coef, *_ = np.linalg.lstsq(X, u, rcond=None)      # uv ~ A x + c
        d = coef[:3].T @ axis                             # UV direction of the 3D axis
        if np.linalg.norm(d) < 1e-9:
            continue
        ang = math.atan2(d[0], d[1])                      # rotate so d points to +V
        c, s = math.cos(ang), math.sin(ang)
        R = np.array([[c, -s], [s, c]])
        centre = u.mean(0)
        new = (u - centre) @ R.T + centre
        for i, val in zip(loops, new):
            uv[i].uv = val


def main():
    a = arguments()
    cfg = json.loads(Path(a.config).read_text())
    obj = bpy.data.objects[a.object]
    parts = cfg['parts']
    front = np.array(cfg.get('front', [0, -1, 0]), float)
    _, centres = face_centres(obj)
    rot = np.array(obj.matrix_world)[:3, :3]
    normals = np.array([f.normal[:] for f in obj.data.polygons]) @ np.linalg.inv(rot)   # normals: inverse transpose
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    neighbours = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces]
    part, label = label_faces(centres, normals, parts, front, neighbours)
    if cfg.get('sides') == 'paired':
        inner = paired_sides(obj, centres, normals, parts, part, neighbours)
        inner &= ~np.array([bool(p.get('solid')) for p in parts])[part]
        label += 2 * (inner.astype(int) - (label // 2) % 2)
    part, label = split_under_layers(bm, obj.matrix_world, centres, normals, parts, part, label)
    for _ in range(int(cfg.get('smooth_labels', 0))):   # optional majority vote over edge neighbours: straight seams
        votes = [np.bincount(label[nb + [k]]) for k, nb in enumerate(neighbours)]
        label = np.array([label[k] if v[label[k]] == v.max() else v.argmax() for k, v in enumerate(votes)])
    label = merge_fragments(bm, label, cfg.get('min_faces', 40))
    bm.free()
    # compact panel ids; remember each panel's part axis
    ids = {v: i for i, v in enumerate(sorted(set(label.tolist())))}
    panel = np.array([ids[v] for v in label])
    part_of_panel = {ids[v]: v // 4 for v in ids}
    ids_of = {ids[v]: v for v in ids}
    axes = [(np.array(p['segment'][-1], float) - np.array(p['segment'][0], float)) for p in parts]   # chord
    axes = [ax / np.linalg.norm(ax) for ax in axes]
    m = unwrap_panels(obj, panel, a.slim_iterations)
    split = []
    for pid in range(panel.max() + 1):
        p = parts[part_of_panel[pid]]
        if (panel_p90(m, pid) > p.get('max_anisotropy', a.max_panel_anisotropy)
                or self_overlap(obj, panel, pid) > cfg.get('fold_split_px', 20)):
            s = np.array(p['segment'][0], float)
            sel = panel == pid
            t = (centres[sel] - s) @ axes[part_of_panel[pid]]
            new = panel.max() + 1
            panel[np.where(sel)[0][t > np.median(t)]] = new
            part_of_panel[new] = part_of_panel[pid]
            ids_of[new] = ids_of[pid]
            split.append(pid)
    if split:
        m = unwrap_panels(obj, panel, a.slim_iterations)
    # residual self-overlaps (folds of the cloth): uv_fold_repair_pack's planar repair of only the folded faces;
    # it packs with quarter-turns, so the vertical orientation is set after it, island by island
    from uv_fold_repair_pack import repair
    repair_log = repair(obj, 10)
    ups = [np.array(p['uv_up'], float) / np.linalg.norm(p['uv_up']) if 'uv_up' in p else None for p in parts]
    island_rotate_vertical(obj, panel, axes, part_of_panel, ups)
    attr = obj.data.attributes.get('UV_panel') or obj.data.attributes.new('UV_panel', 'INT', 'FACE')
    attr.data.foreach_set('value', panel.astype(np.int32))
    view_layer = bpy.context.view_layer
    view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    # inner walls (inside of sleeves, legs, hems): mostly hidden, so a fraction of the outer density
    inner_panels = {pid for pid, v in ids_of.items() if (v // 2) % 2}
    island = uv_islands(obj)
    uv = obj.data.uv_layers.active.data
    groups = {}
    for f in obj.data.polygons:
        if panel[f.index] in inner_panels:
            groups.setdefault(int(island[f.index]), []).extend(f.loop_indices)
    for loops in groups.values():
        u = np.array([uv[i].uv[:] for i in loops])
        c = u.mean(0)
        for i, val in zip(loops, (u - c) * a.inner_scale + c):
            uv[i].uv = val
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=False, margin_method='ADD', margin=a.margin_px / a.resolution, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    m = measure(obj, panel)
    report = {'object': obj.name, 'panels': int(panel.max() + 1), 'split_panels': [int(x) for x in split],
              'panel_p90': {int(p): round(panel_p90(m, p), 4) for p in range(panel.max() + 1)},
              'flipped_triangles': int(m['flipped'].sum()), 'fold_repair': repair_log}
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.output).resolve()), copy=True)
    if a.report:
        Path(a.report).write_text(json.dumps(report, indent=1))
    print('PATTERN', json.dumps({k: v for k, v in report.items() if k != 'panel_p90'}))


if __name__ == '__main__':
    main()
