"""The clips of a scene document in a GLB, without Blender.

  python Pipeline/scene/glb_clips.py ANIMATIONS.uzsource OUT.glb [--onto BODY.glb]

ANIMATIONS.uzsource: as rig/body_clips.py writes it. Without --onto the meshes of the document go into the file too (scene/glb.py, all bones kept): body and clips in one GLB, as the cloth solver of UzCatalog
reads it. With --onto the clips are put into a copy of BODY.glb, whose nodes carry the names of the bones; bones that it lacks are left out when no other bone of it hangs on them.
From Python: add(doc, blob, scene) on a GLB that is open (creature/eyes.py load and save).

A bone that stands in a clip gets two keys, one that moves gets one for every frame, linear. Refused: a skeleton that stands otherwise at rest, a bone under another parent, a clip that is there already.
Limits and measures: Docs/analysis/blender-free/16-animated-glb.md."""
import argparse
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'creature')]
import eyes  # noqa: E402
import uzsource  # noqa: E402

HALF = np.sqrt(.5)
UP = np.array([-HALF, 0, 0, HALF])                         # Z up to Y up as a turn x, y, z, w
STANDS = 1e-7                                              # a value that changes less in a clip stands
PLACE, TURN = 1e-5, 2e-5                                   # metres and share of a matrix by which the two skeletons may differ at rest


class Refused(Exception):
    pass


def times(a, b):
    """The turn b, then a; x, y, z, w."""
    av, aw, bv, bw = a[..., :3], a[..., 3:], b[..., :3], b[..., 3:]
    return np.concatenate([aw * bv + bw * av + np.cross(av, bv), aw * bw - (av * bv).sum(-1, keepdims=True)], -1)


def at_rest(node):
    m = np.eye(4)
    if 'matrix' in node:
        return np.array(node['matrix'], float).reshape(4, 4).T
    m[:3, :3] = eyes.turned(node.get('rotation', [0, 0, 0, 1])) * node.get('scale', [1, 1, 1])
    m[:3, 3] = node.get('translation', [0, 0, 0])
    return m


def joints(doc, scene):
    """[(number of the bone, its node)] of the bones that the GLB has, after a look at how they stand."""
    skins = doc.get('skins', [])
    if len(skins) != 1:
        raise Refused(f'one skeleton is needed, the GLB has {len(skins)}')
    nodes, bones = doc['nodes'], scene['bones']
    named = {nodes[i].get('name'): i for i in skins[0]['joints']}
    lost = sorted(set(named) - {b['name'] for b in bones})
    if lost:
        raise Refused(f'joints of the GLB that the document does not have: {lost[:5]}')
    above, world = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}, {}

    def placed(i):
        if i not in world:
            world[i] = (placed(above[i]) if i in above else np.eye(4)) @ at_rest(nodes[i])
        return world[i]
    turn = np.eye(4)
    turn[:3, :3] = eyes.TO_GLB
    out = []
    for k, b in enumerate(bones):
        if b['name'] not in named:
            continue
        i, parent = named[b['name']], bones[b['parent']]['name'] if b['parent'] >= 0 else None
        if parent is not None and above.get(i) != named.get(parent):
            raise Refused(f"{b['name']}: does not hang on {parent} in the GLB")
        if parent is None and i in above and np.abs(placed(above[i]) - np.eye(4)).max() > STANDS:
            raise Refused(f"{b['name']}: what carries the skeleton is moved or turned")
        off = np.abs(placed(i) - turn @ scene['rest'][k])
        if off[:3, 3].max() > PLACE or off[:3, :3].max() > TURN:
            raise Refused(f"{b['name']}: stands otherwise at rest, {off[:3, 3].max() * 1000:.3f} mm and {off[:3, :3].max():.6f} of a turn")
        out.append((k, i))
    return out


def put(doc, blob, a, kind, **more):
    """One more array of real numbers that no vertex reads."""
    a = np.ascontiguousarray(a, '<f4')
    blob.extend(bytes(-len(blob) % 4))
    doc['bufferViews'].append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': a.nbytes})
    blob.extend(a.tobytes())
    doc['accessors'].append({'bufferView': len(doc['bufferViews']) - 1, 'componentType': 5126, 'count': len(a), 'type': kind, **more})
    return len(doc['accessors']) - 1


def add(doc, blob, scene):
    """The clips of the document into the open GLB; how many."""
    held = joints(doc, scene)
    there = {a.get('name') for a in doc.get('animations', [])}
    twice = [c['name'] for c in scene['clips'] if c['name'] in there]
    if twice or not scene['clips']:
        raise Refused(f'clips that the GLB has already: {twice[:5]}' if twice else 'the document has no clip')
    clocks = {}
    for clip in scene['clips']:
        frames, fps = clip['frames'], float(clip['fps'])
        for keys in ((0, frames), tuple(range(frames + 1))):
            if (keys, fps) not in clocks:
                t = np.array(keys, float) / fps
                clocks[keys, fps] = put(doc, blob, t, 'SCALAR', min=[float(np.float32(t[0]))], max=[float(np.float32(t[-1]))])
        channels, samplers = [], []
        for k, node in held:
            root = scene['bones'][k]['parent'] < 0
            for path in ('translation', 'rotation', 'scale'):
                if path not in clip:
                    continue
                v = np.asarray(clip[path][:, k], float)
                if path == 'scale' and np.abs(v - 1).max() < STANDS:
                    continue
                if root:
                    v = {'translation': lambda: v @ eyes.TO_GLB.T, 'rotation': lambda: times(np.broadcast_to(UP, v.shape), v), 'scale': lambda: v}[path]()
                still = np.abs(v - v[0]).max() < STANDS
                keys = (0, frames) if still else tuple(range(frames + 1))
                samplers.append({'input': clocks[keys, fps], 'interpolation': 'LINEAR', 'output': put(doc, blob, v[[0, -1]] if still else v, 'VEC4' if path == 'rotation' else 'VEC3')})
                channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': path}})
        doc.setdefault('animations', []).append({'name': clip['name'], 'channels': channels, 'samplers': samplers})
    return len(scene['clips'])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('document')
    p.add_argument('out')
    p.add_argument('--onto')
    a = p.parse_args(argv)
    scene, out = uzsource.read(Path(a.document)), Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    half = out.with_name(out.name + '.half')
    try:
        if a.onto:
            doc, blob = eyes.load(a.onto)
        else:
            import glb
            glb.write(scene, half, all_bones=True)
            doc, blob = eyes.load(half)
        count = add(doc, blob, scene)
        eyes.save(half, doc, blob)
        os.replace(half, out)
    except Refused as why:
        raise SystemExit(f'GLB refused: {why}')
    finally:
        half.unlink(missing_ok=True)
    print('GLB', out, count, 'clips')


if __name__ == '__main__':
    main()
