"""Inside Blender (headless): evaluate the skinned low at chosen action frames and save the posed vertex
positions (world, metres) as .npy, plus a quick Workbench thumbnail per frame to pick the showcase pose.
  blender -b --factory-startup --python pose_export.py -- ANIM.blend OUTDIR action:frame [action:frame ...]"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
args[:2] = [str(Path(f).resolve()) for f in args[:2]]
bpy.ops.wm.open_mainfile(filepath=args[0])
out = Path(args[1]); out.mkdir(parents=True, exist_ok=True)
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
scene = bpy.context.scene
np.save(out / 'rest.npy', np.array([mesh.matrix_world @ v.co for v in mesh.data.vertices], np.float32))
scene.render.engine = 'BLENDER_WORKBENCH'; scene.render.resolution_x = scene.render.resolution_y = 420
scene.display.shading.light = 'MATCAP'
cd = bpy.data.cameras.new('Cam'); cd.lens = 50
cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
arm.animation_data_create()
for spec in args[2:]:
    name, frame = spec.split(':')
    arm.animation_data.action = bpy.data.actions[name]
    scene.frame_set(int(frame))
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg)
    p = np.array([mesh.matrix_world @ v.co for v in ev.data.vertices], np.float32)
    np.save(out / f'{name}_{frame}.npy', p)
    lo, hi = p.min(0), p.max(0); c = Vector((lo + hi) / 2); size = float((hi - lo).max())
    cam.location = c + Vector((-0.75, -1.0, 0.45)).normalized() * size * 2.4
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(out / f'thumb_{name}_{frame}.png'); bpy.ops.render.render(write_still=True)
    print('POSE', name, frame)
