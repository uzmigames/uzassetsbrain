"""Inside Blender (headless): the UV cuts of a quadruped low's skull drawn over the surface, for seam review.

  blender -b --factory-startup LOW.blend --python Pipeline/retopology/uv_seam_overlay_blender.py -- --out DIR
          [--material Bone]

A UV cut is a mesh edge shared by two faces of the material whose corner UVs differ on that edge (open mesh borders,
the ends of separate bones, are not cuts). The cut edges in front of the poll (Pipeline/generation/quadruped_hair.py
landmarks) become thin red tubes over the plain bone surface; renders front, front three-quarter and side closes of the
skull (DIR/seams-<view>.png) and prints SEAMS {json}: cut edges and their length on the skull, per region (muzzle, cheek,
orbit rim as in Pipeline/uv/uv_region_metrics_blender.py) and the length of cut per square metre of skull surface. The
low is only read."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'generation'))
import quadruped_hair  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    out = Path(argv[argv.index('--out') + 1]).resolve()
    material = argv[argv.index('--material') + 1] if '--material' in argv else 'Bone'
    out.mkdir(parents=True, exist_ok=True)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o)
    me = low.data
    mat = next(i for i, m in enumerate(me.materials) if m and m.name == material)
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    V = np.array([(low.matrix_world @ v.co)[:] for v in me.vertices])
    bone_v = sorted({v for f in me.polygons if f.material_index == mat for v in f.vertices})
    poll_y = quadruped_hair.landmarks(V[bone_v])['poll'][1]
    skull_faces = [f for f in bm.faces if f.material_index == mat and f.calc_center_median().y < poll_y + 0.05]
    area = sum(f.calc_area() for f in skull_faces)
    ys = [f.calc_center_median().y for f in skull_faces]
    zs = [f.calc_center_median().z for f in skull_faces]
    front, length, mid = min(ys), (poll_y + 0.05) - min(ys), (min(zs) + max(zs)) / 2

    def region(c):
        u = (c.y - front) / length
        side = abs(c.x) > 0.04
        if u < 0.3:
            return 'muzzle'
        if 0.55 <= u < 0.85 and c.z >= mid and side:
            return 'orbit_rim'
        if 0.3 <= u < 0.7 and c.z < mid and side:
            return 'cheek'
        return 'other'
    cuts, per = [], {}
    for e in bm.edges:
        fs = [f for f in e.link_faces if f.material_index == mat]
        if len(fs) != 2:
            continue
        c = (e.verts[0].co + e.verts[1].co) / 2
        if c.y >= poll_y + 0.05:
            continue
        same = True
        for v in e.verts:
            uvs = [next(l[uvl].uv.copy() for l in f.loops if l.vert == v) for f in fs]
            if (uvs[0] - uvs[1]).length > 1e-6:
                same = False
        if not same:
            cuts.append(e)
            r = region(c)
            per[r] = per.get(r, 0.0) + e.calc_length()
    total = sum(e.calc_length() for e in cuts)
    # red tubes along the cut edges
    curve = bpy.data.curves.new('Seams', 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = 0.0015
    for e in cuts:
        sp = curve.splines.new('POLY')
        sp.points.add(1)
        for p, v in zip(sp.points, e.verts):
            w = low.matrix_world @ v.co
            p.co = (w.x, w.y, w.z, 1)
    seams = bpy.data.objects.new('Seams', curve)
    bpy.context.scene.collection.objects.link(seams)
    red = bpy.data.materials.new('Red')
    red.use_nodes = True
    next(n for n in red.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.9, 0.05, 0.03, 1)
    curve.materials.append(red)
    bone = bpy.data.materials.new('Plain')
    bone.use_nodes = True
    next(n for n in bone.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.75, 0.72, 0.66, 1)
    me.materials.clear()
    me.materials.append(bone)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items] else 'CYCLES'
    if scene.render.engine == 'CYCLES':
        scene.cycles.samples = 16
    scene.render.resolution_x, scene.render.resolution_y = 1400, 1100
    scene.world = bpy.data.worlds.new('W')
    scene.world.use_nodes = True
    next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (0.6, 0.6, 0.62, 1)
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    scene.collection.objects.link(sun)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = length * 1.25
    centre = Vector((0.0, front + length / 2, mid))
    q = (math.sin(math.radians(45)), -math.cos(math.radians(45)), 0)
    for name, (d, rot) in {'front': ((0, -1, 0), (math.pi / 2, 0, 0)),
                           'three_quarter': (q, (math.pi / 2, 0, math.radians(45))),
                           'side': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2))}.items():
        cam.location = centre + Vector(d) * 5
        cam.rotation_euler = rot
        scene.render.filepath = str(out / f'seams-{name}.png')
        bpy.ops.render.render(write_still=True)
    print('SEAMS ' + json.dumps({'skull_cut_edges': len(cuts), 'skull_cut_length_m': round(total, 3),
                                 'skull_area_m2': round(area, 4), 'cut_m_per_m2': round(total / area, 2),
                                 'per_region_m': {k: round(v, 3) for k, v in per.items()}}))


main()
