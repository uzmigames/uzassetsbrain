"""The vertices of the skinned low (world, metres) at chosen frames of its clips, with a small picture of each to pick the pose of a showcase; read and drawn by UzToolbox, without a window.
  python pose_export.py ANIM OUTDIR clip:frame [clip:frame ...]
ANIM: the document or .blend with one skeleton, one skinned mesh of triangles and the clips; a frame is counted from the first one of its clip.
Writes rest.npy, <clip>_<frame>.npy in the vertex order of the mesh, and thumb_<clip>_<frame>.png."""
import sys
from pathlib import Path

import numpy as np

PIPELINE = Path(__file__).resolve().parents[4] / 'Pipeline'
sys.path[:0] = [str(PIPELINE / part) for part in ('scene', 'rig', 'engine')]
import body_clips  # noqa: E402
import body_rom  # noqa: E402
import toolbox  # noqa: E402
from engine_samples import standing  # noqa: E402

FROM = np.array([-.75, -1, .45]) / np.linalg.norm([-.75, -1, .45])


def run(anim, out, *specs):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with toolbox.working(out / 'poses') as work:
        scene, mesh = body_clips.open_rig(anim, work)
        body, made, wanted = body_rom.Body(scene, mesh), {c['name']: c for c in scene['clips']}, []
        for spec in specs:
            name, _, frame = spec.rpartition(':')
            if name not in made or not 0 <= int(frame) < len(made[name]['rotation']):
                raise SystemExit(f'POSE refused: {spec} is not there; clips and their last frames: ' + ', '.join(f"{k}:{len(c['rotation']) - 1}" for k, c in made.items()))
            wanted.append((name, int(frame)))
        np.save(out / 'rest.npy', body.V.astype(np.float32))
        back, cameras = np.linalg.inv(body.rest), {}
        for name, frame in wanted:
            points = body.skin(standing(body, made[name], [frame])[0] @ back)
            np.save(out / f'{name}_{frame}.npy', points.astype(np.float32))
            low, high = points.min(0), points.max(0)
            middle = (low + high) / 2
            cameras[f'thumb_{name}_{frame}'] = {'eye': (middle + FROM * (high - low).max() * 2.4).tolist(), 'target': middle.tolist(), 'lens': 50, 'size': [420, 420], 'clip': name, 'frame': frame}
        scene['meshes'] = [mesh]
        folder, _ = toolbox.call('geometry.picture', work, '', input=scene, cameras={'cameras': cameras})
        for name in cameras:
            (folder / f'{name}.png').replace(out / f'{name}.png')
    for name, frame in wanted:
        print('POSE', name, frame)


if __name__ == '__main__':
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    run(*sys.argv[1:])
