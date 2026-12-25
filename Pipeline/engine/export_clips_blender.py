"""Read-only Blender export of the sampled bones of an animation stage's clips (animations.blend, the armature that was
keyed), the source the engine check compares the imported clip FBX with.

  blender -b --factory-startup --python-exit-code 2 --python export_clips_blender.py -- --clips SET.json --out PAYLOAD.json

SET.json is clip_contract.load_clips' record. Each clip's action runs on the cleared armature and its bones are read at
clip_contract.sample_frames, with the bounds of the deformed mesh at those frames and at the contact picture's frames."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main():
    import bpy
    import numpy as np
    from Pipeline.engine.clip_contract import PAYLOAD, contact_clips, sample_frames, sha, tile_frames
    from Pipeline.engine.rom_contract import rigid
    ap = argparse.ArgumentParser()
    ap.add_argument('--clips', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    clip_set, out = json.loads(Path(a.clips).read_text(encoding='utf8')), Path(a.out).resolve()
    if out.exists():
        raise ValueError('clip payload already exists')
    blend = clip_set['blend']
    if sha(blend) != clip_set['blend_sha256']:
        raise ValueError('animations.blend changed')
    bpy.ops.wm.open_mainfile(filepath=blend, load_ui=False)
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if len(arms) != 1:
        raise ValueError('the clips need exactly one armature')
    arm = arms[0]
    if any(abs(arm.matrix_world[i][j] - (i == j)) > 1e-6 for i in range(4) for j in range(4)):
        raise ValueError('the animated armature must sit at the world origin')
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.get('hand_item')      # a weapon shown in the hand is a piece of its own
              and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers)]
    if len(meshes) != 1:
        raise ValueError('the clips need one skinned mesh')
    arm.data.pose_position = 'POSE'
    scene = bpy.context.scene
    rows = lambda m: [[float(v) for v in r] for r in m]
    payload = {'schema': PAYLOAD, 'blend': blend, 'blend_sha256': clip_set['blend_sha256'],
               'rig_sha256': clip_set['rig_sha256'],
               'bones': {b.name: {'parent': b.parent.name if b.parent else None, 'rest_world_m': rigid(rows(b.matrix_local))}
                         for b in arm.data.bones}, 'clips': {}}
    contact = {c['name'] for c in contact_clips(clip_set['clips'])}
    for clip in clip_set['clips']:
        action = bpy.data.actions.get(clip['name'])
        if action is None or round(action.frame_range[1]) != clip['frames'] or round(action.frame_range[0]) != 0:
            raise ValueError(f'{clip["name"]}: no action of {clip["frames"]} frames in animations.blend')
        for pose_bone in arm.pose.bones:
            pose_bone.matrix_basis.identity()
        arm.animation_data_create()
        arm.animation_data.action = action
        arm.animation_data.action_slot = action.slots[0]
        samples = sample_frames(clip['frames'])
        frames, low, high = {}, [], []
        for frame in sorted(set(samples) | set(tile_frames(clip) if clip['name'] in contact else ())):
            scene.frame_set(frame)
            if frame in samples:
                frames[str(frame)] = {b.name: rigid(rows(b.matrix)) for b in arm.pose.bones}
            evaluated = meshes[0].evaluated_get(bpy.context.evaluated_depsgraph_get())
            points = np.array([(evaluated.matrix_world @ v.co)[:] for v in evaluated.data.vertices])
            low.append(points.min(0))
            high.append(points.max(0))
        payload['clips'][clip['name']] = {'frames': frames, 'bbox_m': {'min': np.min(low, 0).tolist(),
                                                                      'max': np.max(high, 0).tolist()}}
    if sha(blend) != clip_set['blend_sha256']:
        raise ValueError('animations.blend changed during the export')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
