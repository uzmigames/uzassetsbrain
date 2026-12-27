"""Inside Blender (headless, --factory-startup): add the hair cards of a quadruped to its low, as material Hair.
  blender -b --factory-startup --python Pipeline/generation/hair_cards_blender.py -- --low DIR/low/low.blend
          [--side 1] [--density 0.35]
The cards (Pipeline/generation/quadruped_hair.py: guide strands from the landmarks of the low, ribbons tapering root to
tip, UV columns of the strand atlas) are joined into the low object (<name>_Low) with their own material Hair and the
low's UV map name, so UzPainter makes Hair its own texture set. Saves the low file in place (a stage output, never a
source), writes hair-report.json beside it and clay renders of the low with its hair from four views
(<review>/hair-<view>.png)."""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import quadruped_hair  # noqa: E402

def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--side', type=float, default=1.0)
    p.add_argument('--density', type=float, default=0.35)
    p.add_argument('--material', default='Hair', help="the hair texture set's name (the contract's, e.g. Mane)")
    a = p.parse_args(argv)
    low_path = Path(a.low).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(low_path))
    bpy.context.preferences.filepaths.save_version = 0
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    if a.material in [m.name for m in low.data.materials if m]:
        raise SystemExit('the low already has its Hair material')
    v = np.array([(low.matrix_world @ x.co)[:] for x in low.data.vertices])
    lm = quadruped_hair.landmarks(v)
    cards = quadruped_hair.cards(lm, side=a.side, density=a.density)
    # cards never inside the bone: a card vertex closer than 12 mm to the low (along the nearest vertex normal, so
    # points inside come out too) moves out to 12 mm
    from mathutils.kdtree import KDTree
    tree = KDTree(len(low.data.vertices))
    normals = [low.matrix_world.to_3x3() @ x.normal for x in low.data.vertices]
    for i, co in enumerate(v):
        tree.insert(co, i)
    tree.balance()
    pushed = 0
    for cv, _, _, _ in cards:
        for j in range(len(cv)):
            for _ in range(3):
                co, i, _ = tree.find(cv[j])
                n = np.array(normals[i][:]); n /= max(np.linalg.norm(n), 1e-9)
                s = float((cv[j] - np.array(co[:])) @ n)
                if s >= 0.012:
                    break
                cv[j] = cv[j] + n * (0.012 - s)
                pushed += 1
    # then no card may cross the bone between its vertices: rays along the two edges and the middle of every card
    # segment against the bone; a card is cut before its first crossing (dropped when it crosses at the root)
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    bvh = BVHTree.FromObject(low, bpy.context.evaluated_depsgraph_get())

    def first_crossing(cv):
        n = len(cv) // 2
        lines = (cv[:n], cv[n:], (cv[:n] + cv[n:]) / 2)
        for i in range(n - 1):
            for line in lines:
                a_, b_ = Vector(line[i]), Vector(line[i + 1])
                d = b_ - a_
                if d.length > 1e-9 and bvh.ray_cast(a_, d.normalized(), d.length)[0] is not None:
                    return i
        return None
    kept, trimmed, dropped = [], 0, 0
    for cv, quads, cu, group in cards:
        k = first_crossing(cv)
        if k is None:
            kept.append((cv, quads, cu, group))
            continue
        n = len(cv) // 2
        if k < 2:                                       # the root segment crosses: no usable card
            dropped += 1
            continue
        idx = list(range(k)) + list(range(n, n + k))      # points 0..k-1 of both edges
        kept.append((cv[idx], [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], quadruped_hair.tip_uv(cu[idx]), group))
        trimmed += 1
    cards = kept
    def tri_overlaps(cards):
        """Triangle-level contact of the cards with the bone (BVH overlap): {card index: first quad that touches}."""
        tv, tf, owner = [], [], []
        for c, (cv, quads, _, _) in enumerate(cards):
            b = len(tv)
            tv.extend(Vector(x) for x in cv)
            for k, q_ in enumerate(quads):
                tf.append((b + q_[0], b + q_[1], b + q_[2])); owner.append((c, k))
                tf.append((b + q_[0], b + q_[2], b + q_[3])); owner.append((c, k))
        hits = {}
        for i, _ in (BVHTree.FromPolygons(tv, tf).overlap(bvh) if tf else []):
            c, k = owner[i]
            hits[c] = min(hits.get(c, k), k)
        return hits
    for _ in range(2):                                    # cut every card before the first quad that touches the bone
        hits = tri_overlaps(cards)
        if not hits:
            break
        kept = []
        for c, (cv, quads, cu, group) in enumerate(cards):
            if c not in hits:
                kept.append((cv, quads, cu, group))
                continue
            k, n = hits[c] + 1, len(cv) // 2             # keep points 0..k-1 (the quads before the touching one)
            if k < 3:
                dropped += 1
                continue
            idx = list(range(k)) + list(range(n, n + k))
            kept.append((cv[idx], [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], quadruped_hair.tip_uv(cu[idx]), group))
            trimmed += 1
        cards = kept
    crossings_after = len(tri_overlaps(cards))
    roots = {}                                            # where the roots sit after every card operation
    for cv, _, _, group in cards:
        n = len(cv) // 2
        root = Vector(((cv[0] + cv[n]) / 2).tolist())
        roots.setdefault(group, []).append(bvh.find_nearest(root)[3])
    root_distance = {g: {'p50_m': round(float(np.percentile(d, 50)), 4), 'p95_m': round(float(np.percentile(d, 95)), 4),
                         'max_m': round(float(np.max(d)), 4)} for g, d in roots.items()}
    verts, faces, uvs, counts = [], [], [], {}
    for cv, quads, cu, group in cards:
        base = len(verts)
        verts.extend(map(tuple, cv)); uvs.extend(map(tuple, cu))
        faces.extend(tuple(base + i for i in q) for q in quads)
        counts[group] = counts.get(group, 0) + 1
    mesh = bpy.data.meshes.new('Hair_Cards')
    mesh.from_pydata(verts, [], faces)
    uv = mesh.uv_layers.new(name=low.data.uv_layers.active.name)
    for loop in mesh.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]
    hair_mat = bpy.data.materials.new(a.material)
    mesh.materials.append(hair_mat)
    cards_ob = bpy.data.objects.new('Hair_Cards', mesh)
    bpy.context.scene.collection.objects.link(cards_ob)
    for o in bpy.context.view_layer.objects:
        o.select_set(o in (low, cards_ob))
    bpy.context.view_layer.objects.active = low
    with bpy.context.temp_override(active_object=low, selected_editable_objects=[low, cards_ob]):
        bpy.ops.object.join()
    hair_faces = sum(1 for f in low.data.polygons if low.data.materials[f.material_index].name == a.material)
    bpy.ops.wm.save_as_mainfile(filepath=str(low_path), compress=True)
    lm.pop('profile')
    report = {'low': str(low_path), 'side': a.side, 'density': a.density, 'landmarks': lm, 'cards': counts, 'pushed_out': pushed, 'trimmed': trimmed, 'dropped': dropped, 'crossings_after': crossings_after, 'root_distance_to_bone': root_distance,
              'hair_faces': hair_faces}
    (low_path.parent / 'hair-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('HAIR_CARDS', json.dumps({'cards': counts, 'hair_faces': hair_faces}))


main()
