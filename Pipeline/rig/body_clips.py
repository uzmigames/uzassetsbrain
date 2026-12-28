"""The two ends of the making of clips, without Blender: the same arguments and the same files as chain_quadruped_anim_blender.py.

  python Pipeline/rig/body_clips.py dump  --rig RIG --out DIR
  python Pipeline/rig/body_clips.py apply --rig RIG --out DIR --clips DIR/clips.json --arrays DIR/clips.npz --name NAME [--no-fbx]

RIG: the rig.uzsource of body_rig.py. A .blend is taken too; UzToolbox reads it.
dump: DIR/rig.npz (points, triangles, weights, vertices of the rib cage) and DIR/bones.json (head, tail, parent, deform; parent first), world metres.
apply: per clip the arrays <clip>__turn (frames + 1, bones, 4), w first, turns in the axes of the world about the bone at rest, carried by the parent, and either <clip>__move (frames + 1, 3), the way
of the pelvis, or <clip>__shift (frames + 1, bones, 3), ways in the rest frame carried by the parent; bones in the order of bones.json. Writes DIR/animations.uzsource (the scene document with the clips),
DIR/animations.blend, DIR/fbx/A_<NAME>_<clip>.fbx (the armature alone, as the delivered mesh has it) and DIR/readback.npz and .json, the bone heads as the written document puts them.
--no-fbx: without DIR/fbx/, for clips that are looked at while the work goes on; a folder of FBX that is there already is refused, it would belong to other clips.
Whether a clip repeats is only in clips.json: the document has no place for it. No pictures. Limits and measures: Docs/analysis/blender-free/13-clips.md."""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scene'))
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

STANDS = 1e-6                  # a bone whose turn changes less than this in a clip stands: it keeps its first value
STAYS = 1e-9                   # metres


class Refused(Exception):
    pass


def open_rig(path, work):
    """The document of a rig with one skeleton and one skinned mesh; that mesh."""
    scene = fbx.load(path, work)
    scene.pop('not_carried', None)
    held = [m for m in scene['meshes'] if 'skin' in m]
    if not scene['bones'] or len(held) != 1:
        raise Refused(f"one skeleton and one skinned mesh are needed, found {len(scene['bones'])} bones and {len(held)} skinned meshes")
    if (held[0].get('face_sizes', np.array([3])) != 3).any():
        raise Refused('the mesh of a rig must be triangles')
    return scene, held[0]


def levels(scene):
    """The numbers of the bones, level by level: the order of bones.json and of the arrays."""
    below = {}
    for i, b in enumerate(scene['bones']):
        below.setdefault(b['parent'], []).append(i)
    queue, out = below.get(-1, []), []
    while queue:
        out += queue
        queue = [c for i in queue for c in below.get(i, [])]
    return out


def dump(rig, out):
    out = Path(out).resolve()
    with toolbox.working(out / 'rig') as work:
        scene, mesh = open_rig(rig, work)
    bones, rest = scene['bones'], scene['rest']
    told = {bones[i]['name']: {'head': rest[i, :3, 3].tolist(), 'tail': (rest[i, :3, 3] + rest[i, :3, 1] * bones[i]['length']).tolist(), 'deform': bones[i].get('deform', True),
                               'parent': bones[bones[i]['parent']]['name'] if bones[i]['parent'] >= 0 else None} for i in levels(scene)}
    (out / 'bones.json').write_text(json.dumps(told, indent=1), encoding='utf8')
    V, skin = np.asarray(mesh['positions'], np.float64), mesh['skin']
    rows = np.repeat(np.arange(len(V)), np.diff(skin['offsets'].astype(np.int64)))
    held = skin['weights'] > 0
    rows, cols, vals = rows[held], skin['bones'][held].astype(np.int64), skin['weights'][held].astype(np.float64)
    groups = np.array([i for i, b in enumerate(bones) if b.get('deform', True) or (cols == i).any()])
    cage = next((a['values'].astype(bool) for a in mesh.get('attributes', ()) if a['name'] == 'rib_cage' and a['domain'] == 'vertex'), np.zeros(len(V), bool))
    np.savez(out / 'rig.npz', V=V, T=np.asarray(mesh['corners'], np.int64).reshape(-1, 3), cage=cage, rows=rows, cols=np.searchsorted(groups, cols), vals=vals / np.bincount(rows, vals, len(V))[rows],
             groups=np.array([bones[i]['name'] for i in groups]))
    print('DUMP', json.dumps({'bones': len(bones), 'vertices': len(V), 'mesh': mesh.get('node', mesh['name'])}))


def matrices(q):
    """Turns (..., 4), w first, as matrices."""
    w, x, y, z = np.moveaxis(q, -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(*q.shape[:-1], 3, 3)


def quaternion(m):
    """One matrix as a turn, w first: the axis that every turn keeps, read from the largest of the four."""
    k = np.array([[m[0, 0] + m[1, 1] + m[2, 2], 0, 0, 0], [m[2, 1] - m[1, 2], m[0, 0] - m[1, 1] - m[2, 2], 0, 0],
                  [m[0, 2] - m[2, 0], m[1, 0] + m[0, 1], m[1, 1] - m[0, 0] - m[2, 2], 0], [m[1, 0] - m[0, 1], m[2, 0] + m[0, 2], m[2, 1] + m[1, 2], m[2, 2] - m[0, 0] - m[1, 1]]])
    return np.linalg.eigh(k)[1][:, -1]                   # eigh reads the lower half


def times(a, b):
    """The turn b, then a; w first."""
    aw, av, bw, bv = a[..., :1], a[..., 1:], b[..., :1], b[..., 1:]
    return np.concatenate([aw * bw - (av * bv).sum(-1, keepdims=True), aw * bv + bw * av + np.cross(av, bv)], -1)


def keyed(scene, order, clip, arrays):
    """The clip of the document: place and turn of every bone against its parent, frame by frame; how many bones turn."""
    name, frames, bones, rest = clip['name'], clip['frames'], scene['bones'], scene['rest']
    turn, shift, move = (arrays.get(f'{name}__{k}') for k in ('turn', 'shift', 'move'))
    if turn is None or shift is None and move is None:
        raise Refused(f'{name}: no arrays for this clip')
    if shift is None:                                    # the way of the pelvis alone
        pelvis = next((k for k, i in enumerate(order) if bones[i]['name'] == 'pelvis'), None)
        if pelvis is None or move.shape != (frames + 1, 3):
            raise Refused(f'{name}: the way of the pelvis needs a bone of that name and {frames + 1} frames, found {move.shape}')
        shift = np.zeros((frames + 1, len(order), 3))
        shift[:, pelvis] = move
    turn, shift = np.asarray(turn, np.float64), np.asarray(shift, np.float64)
    if turn.shape != (frames + 1, len(order), 4) or shift.shape != (frames + 1, len(order), 3):
        raise Refused(f'{name}: {frames + 1} frames of {len(order)} bones are needed, found {turn.shape} and {shift.shape}')
    size = np.linalg.norm(turn, axis=-1, keepdims=True)
    if not np.isfinite(turn).all() or not np.isfinite(shift).all() or size.min() < .5:
        raise Refused(f'{name}: a value that is no number, or a turn of length 0')
    turn = turn / size
    place, spin, turning = np.zeros_like(shift), np.zeros_like(turn), 0
    for k, i in enumerate(order):
        parent = bones[i]['parent']
        link = rest[i] if parent < 0 else np.linalg.inv(rest[parent]) @ rest[i]
        axes, own = quaternion(rest[i][:3, :3]), quaternion(link[:3, :3])
        q = times(times(axes * (1, -1, -1, -1), turn[:, k]), axes)                        # the turn in the axes of the bone at rest
        q *= np.where(np.cumsum(np.r_[False, (q[1:] * q[:-1]).sum(-1) < 0]) % 2, -1, 1)[:, None]
        if np.abs(q - q[0]).max() > STANDS:
            turning += 1
        else:
            q = np.repeat(q[:1], frames + 1, 0)
        way = shift[:, k] @ rest[i][:3, :3] if np.abs(shift[:, k]).max() > STAYS else np.zeros((frames + 1, 3))
        place[:, i], spin[:, i] = link[:3, 3] + way @ link[:3, :3].T, times(own, q)
    return {'name': name, 'fps': clip['fps'], 'frames': frames, 'translation': place, 'rotation': spin[..., [1, 2, 3, 0]],
            'markers': [{'name': m['name'], 'frame': m['frame']} for m in clip['markers']]}, turning


def heads(scene, order, clip):
    """Where the document puts the heads of the bones, (frames + 1, bones, 3): one after the other from the root on."""
    turned, at = matrices(clip['rotation'][..., [3, 0, 1, 2]]), np.array(clip['translation'], np.float64)
    for i in order:
        parent = scene['bones'][i]['parent']
        if parent >= 0:
            at[:, i] = at[:, parent] + (turned[:, parent] @ at[:, i, :, None])[..., 0]
            turned[:, i] = turned[:, parent] @ turned[:, i]
    return at[:, order]


def apply(rig, out, clips, arrays, name, with_fbx=True):
    out = Path(out).resolve()
    if not with_fbx and (out / 'fbx').exists():
        raise Refused(f"{out / 'fbx'} holds the files of an older set")
    out.mkdir(parents=True, exist_ok=True)
    clips = json.loads(Path(clips).read_text(encoding='utf8'))['clips']
    if len({c['name'] for c in clips}) != len(clips) or not clips:
        raise Refused('no clip, or two clips of one name')
    with toolbox.working(out / 'animations') as work, np.load(arrays) as held:
        scene, _ = open_rig(rig, work)
        order = levels(scene)
        made = [keyed(scene, order, clip, held) for clip in clips]
        scene.update(name=name, clips=[clip for clip, _ in made])
        written = work / 'animations.uzsource'
        uzsource.write(written, scene)
        blend, _ = toolbox.call('export.blend', work, f'{name}.blend', '--armature', input=scene)
        files = set(fbx.write({**scene, 'meshes': [], 'materials': []}, out / 'fbx')['files']) if with_fbx else set()
        scene = uzsource.read(written)
        np.savez(out / 'readback.npz', **{clip['name']: heads(scene, order, clip) for clip in scene['clips']})
        told = {clip['name']: {'dense_rotation_bones': turning, 'constant_rotation_bones': len(order) - turning, 'scale_animated': False,
                               'markers': [[m['name'], m['frame']] for m in clip['markers']], 'fbx': f"A_{name}_{clip['name']}.fbx" if with_fbx else None} for clip, turning in made}
        lost = {row['fbx'] for row in told.values() if row['fbx']} ^ files
        if lost:
            raise Refused(f'files of clips that are missing or have another name: {sorted(lost)}')
        os.replace(written, out / 'animations.uzsource')
        os.replace(blend, out / 'animations.blend')
        os.utime(out / 'animations.uzsource')               # a reader takes the document for the .blend only when it is not older (glb_preview.document)
    (out / 'readback.json').write_text(json.dumps(told, indent=1), encoding='utf8')
    print('APPLY', json.dumps({'clips': len(clips), 'fbx': len(files)}))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mode', choices=('dump', 'apply'))
    p.add_argument('--rig', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--clips')
    p.add_argument('--arrays')
    p.add_argument('--name')
    p.add_argument('--no-fbx', action='store_true')
    a = p.parse_args(argv)
    if a.mode == 'apply' and not (a.clips and a.arrays and a.name):
        p.error('apply needs --clips, --arrays and --name')
    try:
        dump(a.rig, a.out) if a.mode == 'dump' else apply(a.rig, a.out, a.clips, a.arrays, a.name, not a.no_fbx)
    except Refused as why:
        raise SystemExit(f'CLIPS refused: {why}')


if __name__ == '__main__':
    main()
