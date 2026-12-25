"""Flat-colour overlap audit of an assembled scene.

  blender -b --factory-startup --python Pipeline/qa/assembly_overlap_audit.py -- --blend SCENE.blend --out DIR
      [--closes 2] [--min-pairs 20] [--save-coloured]

For every pair of render-visible mesh objects whose world bounding boxes touch, counts exact triangle intersections
(BVH overlap), clusters them on a 6 cm grid into hotspots and renders each top hotspot from outside, front and back
with one flat solid colour per object (Workbench). Writes DIR/overlaps.json and DIR/<a>--<b>-<i>-<view>.png; with
--save-coloured also DIR/coloured.blend. Read-only on the input blend. Counts are evidence for review, not a verdict:
inserted ends (wrists in cuffs, pins in cloth) intersect by design and are judged in the closes.
"""
import argparse
import colorsys
import json
import sys
from itertools import combinations
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = argparse.ArgumentParser()
args.add_argument('--blend', required=True)
args.add_argument('--out', required=True)
args.add_argument('--closes', type=int, default=2)
args.add_argument('--min-pairs', type=int, default=20)
args.add_argument('--save-coloured', action='store_true')
a = args.parse_args(sys.argv[sys.argv.index('--') + 1:])
out = Path(a.out).resolve()        # Blender resolves a relative render path against the drive root, not the cwd
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=a.blend, load_ui=False)
scene = bpy.context.scene


def visible(ob):
    return ob.type == 'MESH' and not ob.hide_render and ob.name in bpy.context.view_layer.objects


objects = sorted((ob for ob in scene.objects if visible(ob)), key=lambda o: o.name)
trees, centres, boxes = {}, {}, {}
for i, ob in enumerate(objects):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    trees[ob.name] = BVHTree.FromBMesh(bm)
    centres[ob.name] = np.array([f.calc_center_median() for f in bm.faces])
    co = np.array([v.co for v in bm.verts])
    boxes[ob.name] = (co.min(0), co.max(0))
    bm.free()
    colour = colorsys.hsv_to_rgb(i / max(1, len(objects)), 0.65, 0.9)
    mat = bpy.data.materials.new(f'ID_{ob.name}')
    mat.diffuse_color = (*colour, 1.0)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
report = {'blend': a.blend, 'objects': [o.name for o in objects], 'pairs': {}}
for x, y in combinations(trees, 2):
    (lo1, hi1), (lo2, hi2) = boxes[x], boxes[y]
    if (lo1 > hi2).any() or (lo2 > hi1).any():
        continue
    hits = trees[x].overlap(trees[y])
    if not hits:
        continue
    pts = centres[x][np.array([h[0] for h in hits])]
    keys = np.floor(pts / 0.06).astype(int)
    _, inv, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    spots = sorted(({'centre': pts[inv.ravel() == i].mean(0).round(3).tolist(), 'pairs': int(c)}
                    for i, c in enumerate(counts)), key=lambda d: -d['pairs'])
    report['pairs'][f'{x}--{y}'] = {'pairs': len(hits), 'hotspots': spots[:6]}
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.render.resolution_x = scene.render.resolution_y = 900
cam = scene.camera
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 0.35
for pair, data in report['pairs'].items():
    for i, spot in enumerate(data['hotspots'][:a.closes]):
        if spot['pairs'] < a.min_pairs:
            continue
        c = Vector(spot['centre'])
        radial = Vector((c.x, c.y, 0))
        outward = radial.normalized() if radial.length > 0.02 else Vector((0, -1, 0))
        for view, d in (('out', outward), ('front', Vector((0, -1, 0))), ('back', Vector((0, 1, 0)))):
            cam.location = c + d * 2.0
            cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
            scene.render.filepath = str(out / f'{pair}-{i}-{view}.png')
            bpy.ops.render.render(write_still=True)
(out / 'overlaps.json').write_text(json.dumps(report, indent=1))
if a.save_coloured:
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'coloured.blend'), compress=True)
print(json.dumps({k: v['pairs'] for k, v in report['pairs'].items()}))
