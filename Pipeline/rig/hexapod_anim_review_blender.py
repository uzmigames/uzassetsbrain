"""Inside Blender (headless): review frames of clips keyed by chain_quadruped_anim_blender.py, in the painted colour.

  blender -b --factory-startup --python Pipeline/rig/hexapod_anim_review_blender.py -- --blend animations.blend --out DIR
          --clips a,b,c [--tiles 8 | --every 1] [--views side,three_quarter] [--basecolor MAP.png] [--size 640x480] [--zoom 1.75] [--level 0.38] [--travel | --fixed]

Writes DIR/<clip>-<view>-<frame>.png. --travel moves the actor along the clip's own travel, speed and turn rate (clips.json
beside the blend), so the feet can be judged against the ground grid. --fixed: the camera takes in the whole movement and stands still. The camera goes after a body that leaves the middle
of the picture (a fall, a pounce); under a body that hangs from its root the ground goes down. Several of these run side by side on parts of a set."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

VIEWS = {'side': (90.0, 8), 'three_quarter': (40.0, 14), 'front': (0.0, 10), 'back': (150.0, 16), 'top': (90.0, 60)}


def ground(size):
    n, half = 24, size * 6
    step = 2 * half / n
    v = [(-half + i * step, -half + j * step, 0) for j in range(n + 1) for i in range(n + 1)]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    me = bpy.data.meshes.new('Ground')
    me.from_pydata(v, [], f)
    for k, c in enumerate(((0.30, 0.30, 0.31, 1), (0.36, 0.36, 0.37, 1))):
        m = bpy.data.materials.new(f'Ground{k}')
        m.diffuse_color = c
        me.materials.append(m)
    for k, p in enumerate(me.polygons):
        p.material_index = (k // n + k % n) % 2
    ob = bpy.data.objects.new('Ground', me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(mesh, path):
    m = bpy.data.materials.new('Review')
    m.use_nodes = True
    node = m.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(str(Path(path).resolve()))
    m.node_tree.nodes.active = node
    mesh.data.materials.clear()
    mesh.data.materials.append(m)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--blend', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--clips', required=True)
    p.add_argument('--tiles', type=int, default=8)
    p.add_argument('--every', type=int, default=0)
    p.add_argument('--views', default='side,three_quarter')
    p.add_argument('--basecolor')
    p.add_argument('--size', default='640x480')
    p.add_argument('--zoom', type=float, default=1.75)
    p.add_argument('--level', type=float, default=0.38, help='height of the middle of the picture, in lengths of the creature')
    p.add_argument('--travel', action='store_true')
    p.add_argument('--fixed', action='store_true')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    blend, out = Path(a.blend).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    records = {c['name']: c for c in json.loads((blend.parent / 'clips.json').read_text(encoding='utf8'))['clips']}
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers))
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    shade = scene.display.shading
    shade.light, shade.show_cavity, shade.show_shadows = 'STUDIO', True, True
    shade.color_type = 'TEXTURE' if a.basecolor else 'MATERIAL'
    if a.basecolor:
        paint(mesh, a.basecolor)
    scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in a.size.split('x'))
    scene.render.image_settings.file_format = 'PNG'
    arm.hide_render = True
    box = np.array([(mesh.matrix_world @ Vector(c))[:] for c in mesh.bound_box])
    size = float((box.max(0) - box.min(0)).max())
    floor = ground(size)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = 'ORTHO', size * a.zoom, 100
    for name in a.clips.split(','):
        clip, action = records[name], bpy.data.actions[name]
        for b in arm.pose.bones:                                                  # a clip without location keys would keep the place of the one before
            b.matrix_basis.identity()
        arm.animation_data_create()
        arm.animation_data.action = action
        arm.animation_data.action_slot = action.slots[0]
        last = clip['frames'] - (1 if clip['loop'] else 0)
        middle = lambda: np.mean([(arm.matrix_world @ b.head)[:2] for b in arm.pose.bones if b.bone.use_deform], axis=0)
        arm.matrix_world = Matrix()
        scene.frame_set(0)
        start = middle()
        frames = range(0, last + 1, a.every) if a.every else sorted({int(round(v)) for v in np.linspace(0, last, a.tiles)})
        low = []
        for f in frames:
            scene.frame_set(f)
            low.append(min((arm.matrix_world @ b.head)[2] for b in arm.pose.bones if b.bone.use_deform))
        deep = -0.02 if clip.get('gait') == 'swim' else -0.2                     # share of its height below the root from which a clip hangs or swims:
        down = min(low) - 0.15 * size if min(low) < deep * size else 0.0         # the ground goes under it
        buried = bool((clip.get('solve') or {}).get('through_the_ground'))        # it comes out of the ground or goes into it: the ground stays, and hides it
        if buried:
            down = 0.0
        floor.location.z = down
        still = a.fixed or min(low) < -0.2 * size and not a.travel                # a body that hangs is seen whole only from a camera that stands still
        cam.data.ortho_scale = size * a.zoom
        if still:
            seen, done = [], 0
            for f in frames:
                scene.frame_set(f)
                seen += [(arm.matrix_world @ v)[:] for b in arm.pose.bones if b.bone.use_deform for v in (b.head, b.tail)]
                if buried:                                                        # only what is over the ground, where the actor then is
                    here = [(sx, sy - clip['travel_cm'][f] / 100, sz) for sx, sy, sz in seen[done:] if sz > 0]
                    seen[done:] = here
                    done = len(seen)
            lo, hi = np.min(seen, 0) - 0.13 * size, np.max(seen, 0) + 0.13 * size
            centre = Vector((lo + hi) / 2)
            cam.data.ortho_scale = max(hi[1] - lo[1], hi[0] - lo[0], (hi[2] - lo[2]) * scene.render.resolution_x / scene.render.resolution_y)
        for f in frames:
            scene.frame_set(f)
            t, w, v = f / clip['fps'], math.radians(clip['turn_rate_deg_s'] or 0), clip['speed_cm_s'] / 100
            x, y, yaw = 0.0, 0.0, 0.0
            if a.travel or buried:
                yaw = w * t
                x, y = (v / w * (1 - math.cos(yaw)), -v / w * math.sin(yaw)) if w else (0.0, -v * t)
                y -= (clip['travel_cm'][f] if clip['travel_cm'] else 0) / 100
            arm.matrix_world = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(yaw, 4, 'Z')
            bpy.context.view_layer.update()
            off = middle() - start - (x, y)
            off = off * max(0.0, 1 - 0.1 * size / max(float(np.linalg.norm(off)), 1e-9))
            for view in a.views.split(','):
                azimuth, tilt = VIEWS[view]
                r, pitch = math.radians(azimuth), math.radians(tilt)
                direction = Vector((math.sin(r) * math.cos(pitch), -math.cos(r) * math.cos(pitch), math.sin(pitch)))
                cam.location = Vector((x + off[0], y + off[1] + float(box[:, 1].mean()), size * a.level + down * 0.6)) + direction * 20
                if still:
                    cam.location = centre + direction * 20
                cam.rotation_euler = Euler((math.pi / 2 - pitch, 0, r))
                scene.render.filepath = str(out / f'{name}-{view}-{f:03d}.png')
                bpy.ops.render.render(write_still=True)
    print('REVIEW', a.clips)


main()
