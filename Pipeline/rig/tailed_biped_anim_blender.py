"""Inside Blender (headless, --factory-startup): the Blender side of tailed_biped_anim_stage.py and the close looks at the
mouth of tailed_biped_rig_stage.py.

  blender -b --factory-startup --python Pipeline/rig/tailed_biped_anim_blender.py -- dump  --rig RIG.blend --out DIR
  ... -- keys  --rig RIG.blend --out DIR --clips DIR/clips.json --arrays DIR/work/clips.npz
  ... -- fbx   --rig DIR/animations.blend --out DIR --clips DIR/clips.json --name NAME --only a,b,c
  ... -- shots --rig RIG.blend --out DIR --job JOB.json [--basecolor MAP.png]

dump: DIR/rig.npz and DIR/bones.json (chain_quadruped_anim_blender.dump). keys: one action per clip, written as whole curves
(a rotation key per frame on the bones that move, one on the others, the same for the places), DIR/animations.blend. fbx:
DIR/fbx/A_<NAME>_<clip>.fbx of the named clips and DIR/readback-<first clip>.npz, the bone heads read back from the posed
armature. shots: pictures of posed vertices, no armature needed: JOB.json {"poses": NPZ, "colour": NPY or null, "size": [w, h],
"ground": bool, "shots": [{"key", "frame", "out", "at", "from", "scale", "ground": [x, y, degrees]}]}: the mesh takes the
vertices poses[key][frame], the camera looks at `at` out of the direction `from`, `scale` metres wide, over a checker
ground that lies where the way of the clip has it. Several of these run side by side. The rig file is only read."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chain_quadruped_anim_blender as base  # noqa: E402


def curves(bag, bone, path, values, group):
    """Whole fcurves of one channel: values (samples, axes)."""
    data = f'pose.bones["{bone}"].{path}'
    for axis in range(values.shape[1]):
        curve = bag.fcurves.new(data, index=axis, group_name=group)
        n = len(values)
        curve.keyframe_points.add(n)
        curve.keyframe_points.foreach_set('co', np.stack([np.arange(n), values[:, axis]], 1).ravel())
        curve.keyframe_points.foreach_set('interpolation', np.ones(n, np.int32))      # LINEAR
        curve.update()


def key(a):
    arm, mesh = base.open_rig(a.rig)
    out = Path(a.out).resolve()
    clips = json.loads(Path(a.clips).read_text(encoding='utf8'))['clips']
    names = [b.name for b in base.ordered(arm)]
    rest = [arm.data.bones[n].matrix_local for n in names]
    turn = np.array([np.array(m.to_quaternion()) for m in rest])
    local = np.array([np.array(m.to_3x3().inverted()) for m in rest])
    back = turn * [1, -1, -1, -1]

    def mul(p, q):
        w = p[..., :1] * q[..., :1] - (p[..., 1:] * q[..., 1:]).sum(-1, keepdims=True)
        return np.concatenate([w, p[..., :1] * q[..., 1:] + q[..., :1] * p[..., 1:] + np.cross(p[..., 1:], q[..., 1:])], -1)
    bpy.context.scene.render.fps, bpy.context.scene.render.fps_base = clips[0]['fps'], 1.0
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    arm.animation_data_create()
    with np.load(a.arrays) as arrays:
        for clip in clips:
            Q = mul(mul(back[None], arrays[clip['name'] + '__turn']), turn[None])
            flip = np.cumprod(np.where((Q[1:] * Q[:-1]).sum(-1) < 0, -1.0, 1.0), 0)
            Q[1:] *= flip[..., None]
            S = np.einsum('bij,fbj->fbi', local, arrays[clip['name'] + '__shift'])
            action = bpy.data.actions.new(clip['name'])
            action.use_fake_user = True
            slot = action.slots.new(id_type='OBJECT', name=arm.name)
            bag = action.layers.new('Layer').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
            for b, n in enumerate(names):
                moving = np.abs(Q[:, b] - Q[0, b]).max() > 1e-6
                curves(bag, n, 'rotation_quaternion', Q[:, b] if moving else Q[:1, b], n)
                if np.abs(S[:, b]).max() > 1e-9:
                    curves(bag, n, 'location', S[:, b], n)
            action.use_frame_range = True
            action.frame_start, action.frame_end = 0, clip['frames']
            action.use_cyclic = clip['loop']
            for m in clip['markers']:
                action.pose_markers.new(m['name']).frame = m['frame']
    base.clear_pose(arm)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'animations.blend'), compress=True)
    print('KEYS', len(clips))


def fbx(a):
    arm, mesh = base.open_rig(a.rig)
    out = Path(a.out).resolve()
    only = a.only.split(',')
    clips = [c for c in json.loads(Path(a.clips).read_text(encoding='utf8'))['clips'] if c['name'] in only]
    names = [b.name for b in base.ordered(arm)]
    mesh.hide_viewport = True
    arm.animation_data_create()
    actions, heads = {c['name']: bpy.data.actions[c['name']] for c in clips}, {}
    for clip in clips:
        base.clear_pose(arm)
        arm.animation_data.action = actions[clip['name']]
        arm.animation_data.action_slot = actions[clip['name']].slots[0]
        rows = []
        for f in range(clip['frames'] + 1):
            bpy.context.scene.frame_set(f)
            rows.append([arm.pose.bones[n].head[:] for n in names])
        heads[clip['name']] = np.array(rows)
    np.savez(out / f'readback-{only[0]}.npz', **heads)
    print('FBX', json.dumps(base.export_fbx(arm, clips, actions, out / 'fbx', a.name)))


def checker(size, half=14):
    """A ground of tiles as wide as a sixth of the creature."""
    step = size / 6
    v = [((i - half) * step, (j - half) * step, 0) for j in range(2 * half + 1) for i in range(2 * half + 1)]
    w = 2 * half + 1
    me = bpy.data.meshes.new('Ground')
    me.from_pydata(v, [], [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(2 * half) for i in range(2 * half)])
    ink = me.color_attributes.new('ink', 'BYTE_COLOR', 'CORNER')
    tone = np.repeat([[0.30, 0.36][(k // (2 * half) + k) % 2] for k in range((2 * half) ** 2)], 4)
    ink.data.foreach_set('color', np.stack([tone, tone, tone * 1.03, np.ones_like(tone)], 1).astype('f').ravel())
    ob = bpy.data.objects.new('Ground', me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def shots(a):
    arm, mesh = base.open_rig(a.rig)
    job = json.loads(Path(a.job).read_text(encoding='utf8'))
    for m in list(mesh.modifiers):
        mesh.modifiers.remove(m)
    arm.hide_render = True
    scene, me = bpy.context.scene, mesh.data
    scene.render.engine = 'BLENDER_WORKBENCH'
    shade = scene.display.shading
    shade.light, shade.show_cavity, shade.show_shadows, shade.color_type = 'STUDIO', True, True, 'VERTEX'
    if a.basecolor:
        paint = bpy.data.materials.new('Review')
        paint.use_nodes = True
        node = paint.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(str(Path(a.basecolor).resolve()))
        paint.node_tree.nodes.active = node
        me.materials.clear()
        me.materials.append(paint)
        shade.color_type = 'TEXTURE'
    elif job.get('colour'):
        c = np.load(job['colour'])
        ink = me.color_attributes.new('ink', 'BYTE_COLOR', 'POINT')
        ink.data.foreach_set('color', np.c_[c, np.ones(len(c))].astype('f').ravel())
        me.color_attributes.active_color = ink
    scene.render.resolution_x, scene.render.resolution_y = job['size']
    scene.render.image_settings.file_format = 'PNG'
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.color = (0.62, 0.62, 0.63)
    box = np.array(mesh.bound_box)
    ground = checker(float(np.ptp(box, 0).max())) if job.get('ground') else None
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.clip_end = 'ORTHO', 100
    with np.load(job['poses']) as poses:
        last, P = None, None
        for s in job['shots']:
            if s['key'] != last:
                last, P = s['key'], poses[s['key']]
            me.vertices.foreach_set('co', P[s['frame']].astype('f').ravel())
            me.update()
            way = Vector(s['from']).normalized()
            cam.location = Vector(s['at']) + way * 20
            cam.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler()
            cam.data.ortho_scale = s['scale']
            if ground:
                x, y, yaw = s.get('ground') or (0, 0, 0)
                ground.matrix_world = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z')
            scene.render.filepath = s['out']
            bpy.ops.render.render(write_still=True)
    print('SHOTS', len(job['shots']))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('dump', 'keys', 'fbx', 'shots'))
    p.add_argument('--rig', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--clips')
    p.add_argument('--arrays')
    p.add_argument('--name')
    p.add_argument('--only')
    p.add_argument('--job')
    p.add_argument('--basecolor')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    {'dump': base.dump, 'keys': key, 'fbx': fbx, 'shots': shots}[a.mode](a)


if __name__ == '__main__':
    main()
