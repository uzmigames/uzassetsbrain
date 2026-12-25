"""Inside Blender (headless): review frames of authored clips, the mesh skinned here from the clip arrays (no actions).

  blender -b --factory-startup --python Pipeline/rig/winged_biped_review_blender.py -- --rig RIG.blend --arrays clips.npz
          --out DIR --jobs jobs.json [--basecolor MAP.png] [--size 640x480]

arrays: <clip>__turn (samples, bones, 4) and <clip>__shift (samples, bones, 3), every bone in its rest frame carried by the
parent, bones parent first as chain_quadruped_anim_blender.py orders them; <clip>__place (samples, 4), where the game has the
actor: x, y, z in metres, heading in radians. jobs: [{clip, view, frames, span, middle}]: the frames to draw, metres across the
picture and the point the camera looks at, seen from the actor; without middle the camera takes in all of these frames. In
one job the camera stands still beside the actor and the chequered ground goes by under it, so a step, a slide and a bob are
seen as they are. Writes DIR/<clip>-<view>-<frame>.png. Several run side by side on parts of a set."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chain_quadruped_anim_blender import open_rig, ordered  # noqa: E402

VIEWS = {'side': (90.0, 6), 'three_quarter': (38.0, 16), 'front': (0.0, 8), 'back': (150.0, 18), 'top': (90.0, 70)}
MARGIN = 0.12                                              # metres around the body where the camera fits itself


def matrices(q):
    w, x, y, z = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def chequered(half=80, step=0.75):
    n = 2 * half
    at = lambda i: (i - half) * step
    ground = bpy.data.meshes.new('Ground')
    ground.from_pydata([(at(i), at(j), 0) for j in range(n + 1) for i in range(n + 1)], [],
                       [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)])
    for k, grey in enumerate((0.385, 0.425)):
        m = bpy.data.materials.new(f'Ground{k}')
        m.diffuse_color = (grey, grey, grey * 1.02, 1)
        ground.materials.append(m)
    for k, p in enumerate(ground.polygons):
        p.material_index = (k // n + k % n) % 2
    floor = bpy.data.objects.new('Ground', ground)
    bpy.context.scene.collection.objects.link(floor)
    return floor, 2 * step


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--rig', required=True)
    p.add_argument('--arrays', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--jobs', required=True)
    p.add_argument('--basecolor')
    p.add_argument('--size', default='640x480')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    arm, mesh = open_rig(a.rig)
    bones = ordered(arm)
    names = [b.name for b in bones]
    parent = [names.index(b.parent.name) if b.parent else -1 for b in bones]
    heads = np.array([b.head_local[:] for b in bones])
    me = mesh.data
    V = np.array([(mesh.matrix_world @ v.co)[:] for v in me.vertices])
    group = {g.index: names.index(g.name) for g in mesh.vertex_groups if g.name in names}
    rows, cols, vals = [], [], []
    for v in me.vertices:
        for g in v.groups:
            if g.group in group and g.weight > 0:
                rows.append(v.index), cols.append(group[g.group]), vals.append(g.weight)
    rows, cols, vals = np.array(rows), np.array(cols), np.array(vals)
    vals = vals / np.bincount(rows, vals, len(V))[rows]
    mesh.modifiers.clear()
    mesh.parent = None
    arm.hide_render = True
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.view_settings.exposure = 0.9                     # the painted colour is dark: lifted alike on every frame, for reading the pose
    shade = scene.display.shading
    shade.light, shade.show_cavity, shade.show_shadows, shade.color_type = 'STUDIO', True, True, 'MATERIAL'
    skin = bpy.data.materials.new('Review')
    skin.diffuse_color = (0.72, 0.68, 0.62, 1)
    if a.basecolor:
        skin.use_nodes = True
        node = skin.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(str(Path(a.basecolor).resolve()))
        skin.node_tree.nodes.active = node
        shade.color_type = 'TEXTURE'
    me.materials.clear()
    me.materials.append(skin)
    w, h = (int(x) for x in a.size.split('x'))
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.image_settings.file_format = 'PNG'
    floor, period = chequered()
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.clip_end = 'ORTHO', 200
    data = np.load(a.arrays)

    def posed(D, shift):
        G, H = np.zeros((len(names), 3, 3)), np.zeros((len(names), 3))
        for i, k in enumerate(parent):
            G[i] = D[i] if k < 0 else G[k] @ D[i]
            H[i] = heads[i] + shift[i] if k < 0 else H[k] + G[k] @ (heads[i] - heads[k] + shift[i])
        P = (np.einsum('nij,nj->ni', G[cols], V[rows] - heads[cols]) + H[cols]) * vals[:, None]
        return np.stack([np.bincount(rows, P[:, i], len(V)) for i in range(3)], 1)
    for job in json.loads(Path(a.jobs).read_text(encoding='utf8')):
        clip, frames = job['clip'], job['frames']
        turn, shift, place = (data[f'{clip}__{k}'] for k in ('turn', 'shift', 'place'))
        azimuth, pitch = VIEWS[job['view']]
        r, e = math.radians(azimuth), math.radians(pitch)
        toward = Vector((math.sin(r) * math.cos(e), -math.cos(r) * math.cos(e), math.sin(e)))
        turned = Euler((math.pi / 2 - e, 0, r))
        shown = {f: posed(matrices(turn[f]), shift[f]) for f in frames}
        if job.get('middle'):
            middle, span = Vector(job['middle']), job['span']
        else:
            across, up = np.array(turned.to_matrix())[:, 0], np.array(turned.to_matrix())[:, 1]
            seen = np.concatenate(list(shown.values()))
            lo, hi = seen.min(0), seen.max(0)
            u, v = seen @ across, seen @ up
            middle = (lo + hi) / 2
            middle = Vector(middle + across * ((u.min() + u.max()) / 2 - middle @ across) + up * ((v.min() + v.max()) / 2 - middle @ up))
            span = max(u.max() - u.min(), (v.max() - v.min()) * w / h) + 2 * MARGIN
        cam.location, cam.rotation_euler, cam.data.ortho_scale = middle + toward * 30, turned, span
        for f in frames:
            me.vertices.foreach_set('co', shown[f].ravel())
            me.update()
            x, y, z, yaw = (float(v) for v in place[f])
            back = Matrix.Rotation(-yaw, 4, 'Z') @ Matrix.Translation((-x, -y, -z))
            near = back.inverted() @ Vector((0, 0, 0))       # the chequers repeat: the ground never ends under the actor
            floor.matrix_world = back @ Matrix.Translation((round(near.x / period) * period, round(near.y / period) * period, 0))
            scene.render.filepath = str(out / f"{clip}-{job['view']}-{f:03d}.png")
            bpy.ops.render.render(write_still=True)
    print('REVIEW', a.jobs)


main()
