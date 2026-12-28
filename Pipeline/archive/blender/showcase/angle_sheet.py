"""Inside Blender (headless): Workbench thumbnails of the posed low from many camera directions, to pick showcase angles.
  blender -b --factory-startup --python angle_sheet.py -- --low LOW.blend --pose POSE.npy --out DIR"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument('--low', required=True); p.add_argument('--pose', required=True); p.add_argument('--out', required=True)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
a.low, a.pose, a.out = (str(Path(f).resolve()) for f in (a.low, a.pose, a.out))
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=a.low)
low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
W = np.array([low.matrix_world @ x.co for x in low.data.vertices])
R = np.load(Path(a.pose).with_name('rest.npy')); P = np.load(a.pose) + (W - R).mean(0)
P = (np.c_[P, np.ones(len(P))] @ np.array(low.matrix_world.inverted()).T)[:, :3]
low.data.vertices.foreach_set('co', P.astype(np.float32).ravel()); low.data.update()
v = np.array([low.matrix_world @ x.co for x in low.data.vertices]); lo, hi = v.min(0), v.max(0)
c = Vector((lo + hi) / 2); size = float((hi - lo).max())
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'; scene.render.resolution_x, scene.render.resolution_y = 640, 360
scene.display.shading.light = 'MATCAP'
cd = bpy.data.cameras.new('Cam'); cd.lens = 35
cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
aim = Vector((c[0], c[1], lo[2] + 0.45 * (hi[2] - lo[2])))
for az in (200, 225, 250, 290, 315, 340):   # azimuth in degrees around Z, 270 = straight in front (-Y)
    for el in (8, 30):
        d = Vector((math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        cam.location = aim + d * size * 1.9
        cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out / f'az{az:03d}_el{el:02d}.png'); bpy.ops.render.render(write_still=True)
print('SHEET done')
